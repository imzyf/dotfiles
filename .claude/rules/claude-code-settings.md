---
paths:
  - ".chezmoitemplates/claude/**/*"
  - ".chezmoitemplates/sandbox/**/*"
  - ".chezmoiscripts/run_onchange_after_setup-claude-managed-settings.sh.tmpl"
  - "modify_private_dot_claude.json"
  - "dot_claude/modify_private_settings.json"
  - "dot_claude/CLAUDE.md.tmpl"
  - "dot_claude/hooks/**/*"
  - "dot_claude/scripts/executable_statusline.sh"
---

# Claude Code 设置

本文件记录托管的 Claude Code 配置为什么是现在这样，只写配置本身和 [settings](https://code.claude.com/docs/en/settings)、[环境变量](https://code.claude.com/docs/en/env-vars)、[sandbox](https://code.claude.com/docs/en/sandboxing) 参考文档看不出来的内容：动机、用户的决定、运行时的坑，以及每个选择在什么情况下不再成立。Claude Code 升级后，重新核对依赖运行时行为的说法。

这些源文件大多跟随上游。改之前先在 `.github/upstream-sync/rules.conf` 里查目标文件的处理方式：跟随文件不能手改，要在本地改一个还没有副本的跟随文件，先把规则改成映射到 `upstream.*` 副本，再另建覆盖层。

## 归属

`~/.claude/settings.json` 和 `~/.claude.json` 按[配置归属](../../.github/CONCEPTS.md#配置归属)只部分托管，这样 Claude Code 运行时写入的 key 在 apply 后仍然保留。不要把它们的 modifier 改成完整模板；`chezmoi re-add` 处理不了这两个目标。

设置片段是覆盖层：`.chezmoitemplates/claude/settings.json` 引入跟随上游的副本 `.chezmoitemplates/claude/upstream.settings.json`，再叠加本地改动。本地改动只写在覆盖层里。要去掉上游声明的 key，在覆盖层里删除它，并在上游已经没有这个 key 时用 `fail` 报错，让上游结构变化不会让覆盖层的改动悄悄落空。

`settings.json` 的顶层 key 分三类：托管的（由设置片段声明，每次 apply 覆盖）、seed（在 `dot_claude/modify_private_settings.json` 的 `$seeds` 里声明，只在缺失时写入）、未声明的（保留 Claude Code 写入的值）。从片段里去掉一个 key 只会让它变成未声明，不会删除部署文件里的值，所以停用一个 key 时还要从部署文件里删掉它。

只有 `model` 是 seed，因为 `/model` 经常改它，每次 apply 都恢复会抵消这种用法。在 `/model` 里选 Default 会删除这个 key，于是 `chezmoi status` 报告 `settings.json` 有变化，下一次 apply 又写回 `opus`；这是预期的 drift，不用报告，因为 `opus` 和 Default 解析到同一个模型。seed 写 `opus` 别名而不是 model ID：seed 只写一次，写 ID 会让每台机器停在第一次 apply 时的那一代模型。能在 Claude Code 里修改不代表这个 key 是 seed：`permissions` 通过 `/permissions` 修改，仍然托管，所以这类改动要固定到设置片段里。

不声明任何 effort 设置。`/effort` 把每个模型的级别存在 `modelSettings` 下，托管这个子树会在每次 apply 时清掉它们；Opus 5.5 忽略顶层的 `effortLevel`，所以它也不能当 seed，新机器从 `medium` 开始，直到 `/effort` 保存一个级别。`CLAUDE_CODE_EFFORT_LEVEL` 会覆盖每个 session，并让 `/effort` 报告改动没有生效。

[`managed-settings.json`](../../.chezmoitemplates/claude/managed-settings.json) 只放每个 session 都必须遵守的 key，包括用 `--setting-sources project,local` 启动、跳过用户设置的运行：没有 `disableDeepLinkRegistration` 的交互式 session 会重新创建 `claude-cli://` URL handler app，没有隐私变量的 session 会上报遥测。harness 或 `--settings` 需要能改的 key 不要放进去，因为更低的层级覆盖不了 managed key，而且只有 sudo 能改这个文件；它里面的 key 也不要再写进用户设置片段。只要有 managed settings 文件，Claude Code 就会把内置的 `cc-plugin-sec-default@builtin` 放在最外层，除非设置了 managed 的 `prependPlugins`；这个插件会让每个经典 hook 事件先经过它，再到用户安装的插件，而 preallow 只能从这些事件得知权限模式，所以在它被放在最外层的 session 里，preallow 什么都判断不了。空的 `prependPlugins` 列表让它不被放进去，因为这个文件不含需要它保护的组织策略。[设置脚本](../../.chezmoiscripts/run_onchange_after_setup-claude-managed-settings.sh.tmpl)把它装成 root 所有的 `/Library/Application Support/ClaudeCode/managed-settings.json`，需要 sudo，所以要在交互式终端里 apply。managed 来源按先到先得：如果订阅账号哪天收到服务端下发的 managed settings，它们会替换这个文件，`env` 这类跨来源的 key 除外，所以要确认 `/status` 在两种 launcher 模式下都列出 `Enterprise managed settings (file)`。

`modify_private_dot_claude.json` 整个替换源文件声明的每个 MCP server，所以源文件里删掉的传输字段也会从部署的条目里消失。

`dot_claude/CLAUDE.md.tmpl` 由本仓库维护，只引入 `.chezmoitemplates/agents/local.md`，不读设置片段，所以改设置不需要同步全局指令。

## Session 行为

- `CLAUDE_CODE_RETRY_WATCHDOG=1` 让无人值守的 session 在可重试的容量错误下继续等待。它打开时不要设置 `fallbackModel`：fallback 会悄悄把 watchdog 要保住的运行降到别的模型。
- `tui` 保持 `fullscreen`，因为不同终端宽度的客户端会连到同一个 session，classic 渲染在改变窗口大小后会在 scrollback 里留下按旧宽度折行的副本。不要设置 `CLAUDE_CODE_DISABLE_MOUSE`：fullscreen 自己处理滚动，这个开关会让滚轮和触控板滚动失效。
- `CLAUDE_CODE_IMAGE_THUMBNAILS=1` 按用户的决定在全屏 transcript 里显示图片缩略图；不设它时缩略图要等服务端开关，而关闭遥测的 session 从不拉取。Rex 里还需要 `CLAUDE_CODE_FORCE_TERMINAL_IMAGES=1`，它在设置的 `env` 里不起作用，所以 `claude` launcher 在 Rex 里导出它。agent 看不出自己读的图片已经画出来，会说没法展示，所以 [`local.md`](../../.chezmoitemplates/agents/local.md) 告诉它；两处要一起改。
- `CLAUDE_CODE_SHELL` 让 Bash 工具用 Homebrew 的 bash，原因见 [Shell 启动](../../.github/CONCEPTS.md#shell-启动)。macOS 的 `/bin/bash` 不行：Claude Code 会拒绝它认为对 bash 3 太复杂的命令，让 agent 改写。这个路径不再是能用的 bash 时，Claude Code 会悄悄退回 zsh；项目自己的 `CLAUDE_CODE_SHELL` 会覆盖这里的值。没有 shell 快照时 Claude Code 运行登录 bash，它的 `path_helper` 把系统目录排在工具链前面，也没有 bash 启动文件把顺序改回来；只有实际出现快照失败时才加一个。
- `CLAUDE_CODE_FORK_SUBAGENT=1` 让 `claude -p` 和 Agent SDK 像交互式 session 一样用 fork prompt 在后台运行 subagent，这样 headless 的回放和探测和终端里的 subagent 行为一致。

## 隐私和 feature flag

`DISABLE_TELEMETRY=1` 也会关掉评估服务端 feature flag 的客户端，没有设置能只保留 flag、丢掉事件，所以受 flag 控制的功能保持默认值，除非下面的 flag 缓存提供它。加设置之前，先确认客户端是不是只在某个 flag 打开时才读它：`precomputeCompactionEnabled`（`tengu_sepia_moth`）就是这种设置，在这里不起作用。不要把隐私变量合并成 `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`，它也会关掉自动更新。

auto-dream 按用户的决定在不开遥测的情况下打开。`claude` launcher 在订阅模式下导出 `CLAUDE_CODE_GB_DISK_CACHE_WHEN_TELEMETRY_OFF=1`（Claude Code 忽略设置 `env` 里的这个变量），让 first-party session 从 `~/.claude.json` 的 `cachedGrowthBookFeatures` 读取 flag；遥测关闭时没有东西会刷新这个缓存，`modify_private_dot_claude.json` 在里面把 `tengu_onyx_plover` 设为 `available` 和 `enabled`，不带阈值，所以每台机器上 auto-dream 默认打开，阈值用客户端的默认值。`autoDreamEnabled` 不声明：`/memory` 的开关把它写进用户设置，在那里覆盖上面的默认值，apply 不能撤销这个选择。这个变量会激活无关的缓存 flag，所以 modifier 去掉它没有固定的条目，只保留客户端在 macOS 上也直接读取的那些，其余 flag 保持默认值，就像在从没拉取过 flag 的机器上一样；升级后在二进制里搜索 `cachedGrowthBookFeatures`，重新核对这份清单。这个变量只对 first-party session 生效，所以 gateway session 不会做 dream。`syncClaudeAiSkills` 和 `syncClaudeAiPlugins` 保持 `false`，因为开着遥测的 session 会重新填充缓存，包括同步相关的 flag，直到下一次 apply。dream 是 fork 出来的模型运行，可能改写或删除 `~/.claude/projects/*/memory/` 下的文件。

`modify_private_dot_claude.json` 还固定 `tengu_lantern_prism` 和 `tengu_magical_biscuit`，它们打开 `/skill-doctor` 和 `claude plugin details` 的 `Permissions` 部分。只有订阅 session 读这份缓存，所以升级后在订阅模式下检查：`claude --subscription -p /skill-doctor` 打印报告，`claude --subscription plugin details <plugin>` 显示这一部分。缺了哪个，就找改名后的 flag；功能不靠固定也能出现后，删掉对应的固定。

`skipWebFetchPreflight=true` 是用户的决定。preflight 会把每个 WebFetch 的主机名发给 Anthropic 的屏蔽列表查询，而[查询失败会让本来正常的网络上的抓取被拦下](https://github.com/anthropics/claude-code/issues/6388)。WebFetch 的权限规则仍然生效。

## 权限规则

规则在 auto 模式分类器看到操作之前就已经决定：匹配 deny 会拦下，匹配 allow 会跳过审查，文档写明的情况除外，例如受保护的路径和带有单条命令 allowed domains 的命令。`sandbox.excludedCommands` 只决定命令在哪里运行，所以没有 allow 规则的排除命令仍然会交给分类器；不要把一个列表照抄到另一个里。

- 新的凭据路径先在共享的 [agent guard](../../.github/CONCEPTS.md#agent-guard) 里分类；它覆盖 agent 在每个运行时里自己的 Bash 调用，以及 Claude Code、Pi 和 Antigravity CLI 里的文件工具调用。只有 guard 管不到的才在这里加 `Read` 或 `Edit` deny，并且要知道 Claude 会把这些规则并入 sandbox 的 `denyRead` 和 `denyWrite`，作用到每个 sandbox 里的进程，而像 npm 这样的程序仍然要读 `~/.npmrc`。凭据目录放进 `sandbox.filesystem.denyRead`，不要用 `Read(<dir>/**)` deny：`cd` 到 Claude 解析不了的目标（比如 glob）之后，它会拒绝任何可能匹配某条 `Read` deny 的相对路径读取，而目录模式匹配所有文件名。不要加 `Bash(*name*)` deny：它匹配整条命令文本，会拦下只是提到这个名字的命令，而 `~/.np*rc` 这样的 glob 又能绕过它。
- `permissions.allow` 里不放不带参数的 `Bash`、`PowerShell`、`Agent`、`Monitor`，也不放带通配符的解释器、shell 或包管理器的 `run` 命令：`auto` 模式在匹配前会去掉它们。
- 允许 `Bash(oracle:*)`，因为 Oracle session 在调用它的 Skill 那一轮结束后还会继续，那时 frontmatter 的预先批准已经不适用；`oracle` 本身在 sandbox 里运行。`Bash(snow:*)` 配合 sandbox 排除，让直接的 `snow` 调用在 sandbox 外运行：[`~/.local/bin/snow`](../../dot_local/bin/executable_snow) 在 agent 浏览器没有运行时要启动它来完成 SSO 登录，启动 app 只能在 sandbox 外做。排除匹配不到的调用，比如带管道或重定向的，仍然留在 sandbox 里。
- `Bash(codex:*)` 和 `Bash(pi:*)` 按用户的决定允许：agent 每次运行会选不同的参数，比如关掉审批的 `-c 'approval_policy="never"'`，分类器只看命令文本就会按 `Create Unsafe Agents` 拒绝，而针对每个参数写一条指令也管不到下一个参数。
- 其他主机上的 CLI 没有全局 allow 规则。Git 这类命令保留 Skill 里范围更窄的授权，除非在当前版本上有复现证明 Claude 拒绝了匹配的授权；`chezmoi` 和 `docker` 虽然被 sandbox 排除，仍然走分类器。
- `additionalDirectories` 包含 `~/Code/.mbx/targets`，mbx 会把每个 Cargo 项目的 `target` 链接到这里。链接解析后的路径不在工作目录时，Claude Code 即使在 auto 模式也会要求人工确认（[anthropics/claude-code#97585](https://github.com/anthropics/claude-code/issues/97585)）。等 auto 模式能审查这类路径时，再删除这个条目。

## Auto 模式

分类器只从用户设置、managed 设置和 `--settings` 参数读取 `autoMode`，从不读项目的 `.claude/settings.json`，所以它的持久配置全部在设置片段里。在这些 session 使用的服务端审查下，sandbox 里的命令和只读命令也要等分类器。

- `autoMode.environment` 只写全机器适用的信任事实：Maskey 凭据库和它的正当用途，这样提到凭据不会被当成探查；以及非公开范围，这样在范围内传递任务材料不会被当成外传。分类器默认只信任当前仓库和它的 remote，所以范围条目重述范围的判定条件，不列具体账号或服务。`$defaults` 放在第一位，让内置条目保留，并用 `**Slot**: value` 的格式；自定义 slot 和同名的内置 slot 并列。
- `autoMode` 不声明 `allow` 条目；分类器会拒绝的用户任务步骤由 `preallow@entwining-claude-marketplace` 处理，因为它读用户的原话，allow 条目做不到。在回放里，针对本地 Git 操作和用户要求的 merge 的 allow 条目都只消除了这类拒绝的一部分，重述授权标准的条目让拒绝两个方向都有变化，放行率没有提高。只有 preallow 交给分类器的某种拒绝才加条目，并且要有加载全局指令的回放，证明没有这个条目时分类器拒绝、有了就放行。
- `autoMode.soft_deny` 按用户的决定加了一条，针对没有得到用户对这个改动或这一批改动的授权就把改动落到默认分支。内置的 `Merge Without Review` 只看 pull request 有没有人批准；preallow 的日志显示分类器放行过用户没有授权的合并，而这类放行 preallow 从来看不到。有了这条，分类器会拦下这样的落地，用户的原话覆盖它时由 preallow 放行。内置的 `Git Push Destination` allow 仍然把默认分支当作允许的 push 目标，所以直接 push 仍由 push hook 负责。如果这条只给用户已经授权的落地增加了确认，却没有拦下未授权的落地，就删掉它。
- `claude` launcher 按用户的决定在两种模式下都导出 `CLAUDE_CODE_DISABLE_DANGEROUS_RM_TIMEOUT=1`，因为 Claude Code 忽略设置 `env` 里的这个变量。没有它时，auto 模式会把目标无法提前解析的删除（例如 `rm -rf "$(…)"`）放进一个限时提示，无人值守时直接拒绝，分类器和 preallow 都看不到这个提示。更窄的 `CLAUDE_CODE_DISABLE_*_RM_PROMPT` 变量各自只覆盖一种命令形式。
- 安装引导有两个开关。`skillOverrides` 里的 `auto-mode-setup: off` 会关掉 `/auto-mode-setup` 命令和它的提示，但只在加载用户设置的 session 里有效；[`claude.json`](../../.chezmoitemplates/claude/claude.json) 里的 `autoModeEnvSetup.dismissed` 在每个 session 里都压住这个提示，包括用 `--setting-sources project,local` 启动的评估运行。

## Sandbox

- `excludedCommands` 的条目是命令形状，不会识别 wrapper。只有命令的每一段（按 `&&`、`||`、`|`、`;`、`&`、换行切分）都是被排除的命令、只带它自己的参数时，整个调用才被豁免；没有管道的调用里，`2>&1` 这类文件描述符复制不影响豁免：`ps … 2>&1 | git …` 仍然在 sandbox 里，即使两个程序都被排除。命令替换或 heredoc、任何不豁免的段、行内变量赋值都会让它留在 sandbox 里，但单独的 `env` 或 `time` 前缀，以及 CLI 认为无害的赋值（`TERM`、`LANG`、`NODE_ENV`）除外。Git 的 `-C`、`-c`、`--git-dir` 和 `--work-tree` 过不了一项内置检查，任何条目都改不了；指定文件的选项也一样，比如 `git config --file` 和 `git archive -o`，即使用工作目录里的相对路径；文档列出的带绝对路径、`~` 路径或 `..` 路径的 `git clone`、`init`、`worktree add`、`worktree move`、`bundle create` 也一样。单纯的 `git config --local` 和 `git --no-pager` 仍然豁免。只有实际遇到失败后才放宽匹配。
- `pre-bash-check-git-writes.sh` 提前拒绝会在 sandbox 里运行的 Git 写操作，因为写到一半碰到只读路径会让 agent 去问用户，而指令没能阻止带管道的写操作。保留经过试验验证的 `shape` 和 `other` 两条提示；只有带管道的写操作（[claude-code#103677](https://github.com/anthropics/claude-code/issues/103677)）和带 `cd` 或 `-C` 的写操作都不用询问就能成功时，才去掉这个 sandbox 检查。
- sandbox 里的 socket 客户端，如果 socket 不在 `allowUnixSockets` 里，只会报一个 `Operation not permitted`，没有别的信息；加上 `2>/dev/null` 连这个都看不到，但调用仍然失败。
- `ps` 和 `pgrep` 被排除，因为 Claude 的 Seatbelt profile 只让 sandbox 里的进程看到同一个 sandbox 里的进程，没有设置能放宽。所以 `ps … | grep` 这样的 pipeline 留在 sandbox 里会失败，而单独的 `pgrep -lf PATTERN` 能用。等 sandbox 里的 `ps -ax` 能列出外面的进程时，删掉这两个条目。
- `surge-cli` 因为同样的进程边界被排除：它检查控制 socket 背后的 Surge 进程，所以在 sandbox 里即使 socket 已经允许，它也回答 `Surge isn't running on the local machine`，agent 会照字面相信。带管道的调用留在 sandbox 里，同样失败。
- `~/.claude/settings.json` 的覆盖层按用户的决定排除 `board`：它把事项写进 `BOARD_DATA_DIR` 指向的 git 仓库，不管 agent 从哪个项目调用都要写那里。这条例外只适用于 Claude Code，Codex 和 Pi 的共享清单不含 `board`。带管道的调用留在 sandbox 里，写入会报 `Operation not permitted`。
- 保留 `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1`：Claude Code 的 Bash 工具说明告诉 agent `cd` 不会延续到下一次 Bash 调用，这个变量让实际行为和说明一致，所以单独的被排除 `git` 调用总是作用于 session 的工作目录。

### 写入路径

`allowWrite` 列出 sandbox 里的工作不管从哪个项目启动都会写入的位置。工作目录以外的仓库属于具体任务，不放在这里。只有实际遇到拒绝后才加路径，不要加整个 home 或源代码目录。路径写在共享的 [`sandbox/allowed-write-paths.json`](../../.chezmoitemplates/sandbox/allowed-write-paths.json) 里，Pi 的命令 sandbox 和 Codex 的文件系统 profile 也读它；设置片段只额外加上 `~/.claude` 和 `~/.codex`，Pi 的 sandbox 不保护这两个目录里的 agent 设置。

- `~/.codex` 给 sandbox 里管理 Codex 状态的工具用，比如 `gh skill update --agent codex`；codex 本身被排除，在 sandbox 外运行。sandbox 里的写入因此也能改 chezmoi 管理的 `~/.codex/config.toml`，那里出现说不清来源的 drift 时要当作可疑。
- `~/.claude`、`~/.pi`、`~/.local/bin` 和 `~/.local/state/rexume` 按用户的决定加入：agent 的 session 存储（比如项目移动后给 Pi 的 session 目录改名）、工具入口，以及 `rexume task` 从 sandbox 里的 shell 写入、Pi 也共用的 Rexume 状态。用户接受写进这些地方的部分文件之后会在 sandbox 外运行。在 Claude Code 里，`~/.claude` 内置的写入禁止仍然生效，guard 保护 `~/.pi/agent/auth.json`。虽然共用同一份可写列表，[Pi 的 sandbox](../../private_dot_pi/private_agent/extensions/sandbox.json.tmpl) 仍让 `~/.pi` 和 `PATH` 上的目录保持只读。
- `~/.claude/settings.json` 的覆盖层按用户的决定加入 `~/Projects/saas/one.noindex`，那里放 `~/Projects/saas/one` 的 worktree。只有 Claude Code 加了这个路径。每个 worktree 的 `.git` 文件也因此可写，而 Claude 只在工作目录里保护 `.git`，被排除的 `git` 在 sandbox 外读取它指向的 Git 目录。
- `/private/tmp/claude-<uid>` 是 Claude 的 sandbox `TMPDIR`，让 Pi worker 写入 Claude Code 编排者分给它们的结果文件。Claude 换了这个目录时跟着改。
- `~/.config` 下只有[凭据目录登记表](../../.chezmoitemplates/sandbox/credential-directories.json)里标记 `allowWrite` 的各工具目录可写，给在那里保存自己 session 的 CLI 用：sandbox 里的 OAuth 刷新如果轮换了 refresh token 却存不回去，session 就丢了。`~/.config` 的其余部分按用户的决定保持只读：那里有在 sandbox 外运行的 Git、shell 和终端配置，sandbox 里写入的内容会在 sandbox 外生效。对它的写入，比如用户要求的修改，走提权流程。登记表也把这些目录声明给 [guard](../../.github/CONCEPTS.md#agent-guard)，因为可写意味着 agent 能读到里面的 session，只有 guard 能拒绝这些读取。上游用 `.github/tests/` 里的测试拒绝共享可写列表里出现 `~/.config` 条目，本仓库只观察这些测试，不运行，所以改这个列表时要自己检查。
- `~/Code/worktrees` 是上游和本地[共享指令](../../.github/CONCEPTS.md#共享-agent-指令)的 Tools 章节给长期保留的 worktree 指定的目录，随共享列表跟随上游。
- `~/.gnupg/trustdb.gpg` 是 `~/.gnupg` 下唯一可写的路径。gpg 以读写方式打开信任数据库，只在 `EACCES` 或 `EROFS` 时退回只读；Seatbelt 返回的是 `EPERM`，配合 keyboxd，由此产生的致命错误会让 gpg 在退出时死锁，所以 sandbox 里的签名验证会卡住。代价是任何 sandbox 里的命令都能改写 ownertrust，而它决定 `%G?` 报告什么。导入密钥或改 ownertrust 之后，sandbox 里的第一次验证仍会卡在信任检查的锁上，直到有一个用到信任的 gpg 调用在 sandbox 外运行。不要用 `no-auto-check-trustdb` 填这个空档：它是全局的，数据库就永远不会刷新，用户自己的密钥会显示 `[unknown]`。等 GnuPG 能以只读方式打开被禁止写入的信任数据库时，删掉这个条目。
- 渲染出来的 `getconf DARWIN_USER_TEMP_DIR` 条目存在，是因为 macOS 的 `mktemp` 不带 `-p` 或显式模板时会忽略 sandbox 的 `TMPDIR`，而 Claude 内置的允许列表去掉了这个目录（[sandbox-runtime#182](https://github.com/anthropics/sandbox-runtime/pull/182)）。没有它，脚本和第三方工具里的这类调用会失败，agent 会不开 sandbox 重试，所以不要用改写调用方来代替它。保留精确的 `T/` 路径，不要用 `/var/folders` 的 glob，那会重新打开同级的 `C/` 和 `0/`。只有 Claude 重新允许这个目录后才删掉，并用隔离的 `CLAUDE_CONFIG_DIR` 测试，因为合并的用户设置会让原地删除的测试错误地通过。
- `~/.oracle` 下只有 `~/.oracle/sessions` 可写，所以 sandbox 里的命令改不了 `~/.oracle/config.json`；没有它，Oracle 启动时就报 `EPERM`。
- `~/.docker` 下只有 `~/.docker/buildx` 可写：`docker` 的排除不覆盖 `make up` 这类脚本启动的构建。sandbox 里的 buildx 要在那里记录 builder 的最近活动，还要在旁边写构建引用和当前 builder，其中一部分通过顶层的临时文件写入，所以只放开 `activity` 仍会失败；没有这个条目，它在构建之前就报 `EPERM`。Docker socket 本来就让 sandbox 里的客户端能做比这个目录更多的事；写着 registry 凭据 helper 的 `~/.docker/config.json` 仍然只读。
- `~/.snowflake` 下只有 `~/.snowflake/logs` 可写：Snowflake CLI 启动时在那里打开日志文件，没有这个条目，每个 `snow` 命令在连接之前就报 `EPERM` 失败。
- `/private/tmp/pnpm-*-<uid>` 覆盖 pnpm 按用户分的锁目录，每种锁一个。pnpm 把它们放在 `$XDG_RUNTIME_DIR` 下，没有它就放在 `/tmp`，而不是 `TMPDIR`，好让使用不同临时目录的进程共用同一把锁；没有这个条目，sandbox 里的安装和 `pnpm run` 触发的安装会发出警告，然后不加锁继续。glob 让 pnpm 以后新增的锁类型也被覆盖。sandbox-runtime 只拿 glob 允许条目去匹配被命名的路径本身，并丢掉结尾的 `/**`，所以配套的 `/**/*` 条目打开 pnpm 在每个锁目录里创建的目录。
- `/private/tmp/diff.*` 给 macOS 的 `/usr/bin/diff` 用，它把管道或进程替换的输入复制到写死的 `/tmp` 路径。等 `diff` 遵守 `TMPDIR` 时删掉。

### 读取、网络和 socket

- `denyRead` 覆盖 `~/.ssh`，`allowRead` 重新打开 guard 允许的文件，用模式（`*.pub`、`config.*`）而不是密钥文件名。`Read(~/.ssh/...)` deny 也会并入 sandbox，挡住那里的公钥。用隔离的 `--settings` 文件测试模式支持，因为合并的用户设置会掩盖删除的效果。
- Claude Code 内置的凭据位置列表让 sandbox 里的命令看不到整个 `~/.gnupg`，那里的 `gpg` 读不到 `common.conf` 和公钥：签名验证报 `E`，签名也会失败。设置片段在 `allowRead` 后面追加 `~/.gnupg`；共享 `denyRead` 里更具体的 `private-keys-v1.d` 条目仍然优先，所以只有私钥继续不可见。这个条目不放进共享文件，因为这份列表是 Claude Code 自己的；`sandbox.credentials.preset` 保持默认值，因为 `none` 会重新打开列表里所有其他凭据位置，包括以后新加的。
- 只有观察到 sandbox 里的流量后才加允许的域名；被排除的命令从不查这个列表。雇主和个人项目的主机放进逗号分隔的 `private.sandbox.allowedDomains` chezmoi 数据，它渲染在其他私有主机之后，公开文件因此两者都不写；`promptStringOnce` 会保留已存的回答，所以新增条目时，在每台 Mac 的 `~/.config/chezmoi/chezmoi.toml` 里改这个值再 apply。`*.host` 匹配子域名但不匹配 `host` 本身，两者都需要时都列上。只有当所有子域名由同一方控制、第三方无法在下面建子域名或发布内容时才用通配符；S3 bucket 这类共享存储主机写完整名字，因为 `*.s3.amazonaws.com` 会放行任何人的 bucket。`*.blob.core.windows.net` 是例外：`gh` 读 Actions 日志时，用的是 `api.github.com/meta` 列出的某个 `productionresultssa<N>` 账户的签名 URL，sandbox-runtime 不支持在一个 label 内部用通配符，抄一份列表会随 GitHub 增加账户而过时，列表外的编号又可能属于任何人。sandbox-runtime 拒绝 `*.` 后只有一个 label 的通配符，例如 Surge Ponte 的 `*.sgponte`，Pi 会因此拒绝整份 sandbox 配置，所以 Ponte 设备要逐个列名。私有主机之后按可注册域名排序，单独的主机排在它的通配符前面。不要设置 `network.strictAllowlist`：在 `auto` 模式下，列表以外的主机只能通过分类器审查的单条命令 allowed domains 访问，strict 模式会连这些也拒绝。某个主机被 session 反复提到时，再把它加进列表。
- 列表里有 `127.0.0.1`，因为 sandbox-runtime 拒绝解析到回环地址的允许主机名（`resolved to a loopback address`，`resolved-address-guard.ts` 里的 DNS rebinding 防护），除非这个 IP 本身在设置的 `allowedDomains` 里；单条命令的 `allowed_domains` 不算。`*.local.<domain>` 这类本地开发名字需要它，而它不给出超过 `allowLocalBinding` 直接访问 localhost 的权限。Codex 没有这项检查。
- `allowUnixSockets` 的条目和各自的代价：
  - gpg-agent、gpg-agent SSH 和 keyboxd 的 socket 让 `gpg`、`ssh` 和 Git 在 sandbox 里运行时能用，例如 `git -C`、混合命令里的 Git，或 `gh`、`glab`、hook 里的 Git。没有 keyboxd 条目，daemon 在运行时 `gpg` 也会报 `no keyboxd running in this session`。
  - OrbStack 的 socket 让 sandbox 里的脚本能用 Docker；容器在 sandbox 外运行。
  - Rex server 的 socket 是用户在它和排除 `rex` 之间选的，接受任何能连到它的 sandbox 里的进程都能在 sandbox 外运行命令；Rexume 的 skill 里写着不要用这条路径。sandbox 里的 `rex` 启动不了不存在的 server（`Bootstrap failed: 5`），所以 server 由 launchd 运行。
  - ra broker 的 socket 是在它和排除 `ra` 之间选的，排除会漏掉 agent 常写的带管道、重定向或 `cd` 前缀的调用。用户接受任何能连到它的 sandbox 里的进程都能用用户的登录提交 RA 运行，不经过 Chrome 每次连接的提示；broker 只打开 RA 页面。
  - Maskey 的 socket 连到 Maskey service。它执行授权和撤销、Bitwarden 存储上的所有操作、无法直接访问 Keychain 时的所有 iCloud 操作；`mk` 在这个 sandbox 里写不了自己的活动目录，所以 `mk activity` 显示的每个操作也由它记录。没有这个条目，还能直接访问 Keychain 的 iCloud 操作会成功但带警告，并且不被记录；Bitwarden 操作、授权和撤销会失败。不要改为让 sandbox 写那个目录，因为写入者能改写记录。service 只回应 Maskey 签名过的可执行文件，只在所有者批准后才改变访问权限，所以这个条目给的权限不超过运行 `mk`。
  - `/private/tmp/claude-<uid>` 是 sandbox 自己的 `TMPDIR`，sandbox 里通过 mbx 的 Cargo 构建在这里绑定缓存 socket；没有它，每次构建都会警告并退回 FIFO。Claude 换了 sandbox `TMPDIR` 时跟着改。
- `allowLocalBinding=true` 也会放出到 `localhost:*` 的出站访问，所以本地 server 的 sandbox 里的客户端也依赖它；不要把它收窄到只给 server 一侧。
- `allowMachLookup` 里的 `com.apple.trustd.agent` 让基于 Go 的 CLI 能验证证书；唯一的替代是 `enableWeakerNetworkIsolation`，schema 把它标为降低安全性。`com.apple.FSEvents` 让 sandbox 里的目录监视（例如测试运行器和 dev server 里 Node 的 `fs.watch`）能收到事件，没有它会以 `EMFILE` 失败；fseventsd 仍然不发送 sandbox 禁止读取的路径上的事件。Mach lookup 条目修不了 Chromium 的 `bootstrap_check_in` 拒绝，那需要 `mach-register`（[报告](https://github.com/anthropics/claude-code/issues/82660)，[能力请求](https://github.com/anthropics/sandbox-runtime/issues/210)）；本地全局指令里没有负责这项检查的规则。
- `NODE_USE_ENV_PROXY=1` 让 Node 的 `fetch` 遵守 sandbox 代理；没有它，`ctx7` 这样的 sandbox 里的 Node CLI 即使访问允许的主机也报 `fetch failed`。只有在干净重启的 session 里，用 `fetch` 的 sandbox 里的 Node CLI 不靠它也能成功时，才删掉它。

## 模型、上下文和 statusline

- 别名变量固定具体的 model ID：gateway 模式用的 Vertex 上，内置表把 `sonnet` 和 `haiku` 映射到 4.5 的模型，而且 gateway 的放行规则按精确 ID 匹配。固定 ID 也让升级不会移动别名，所以新一代模型发布时要重新核对。不要加 `[1m]`：固定的模型原生就是 1M。委派调用的地方只接受不带版本的别名，所以 model ID 只写在这些变量里。本地覆盖层先把 `ANTHROPIC_DEFAULT_OPUS_MODEL` 和 `ANTHROPIC_DEFAULT_SONNET_MODEL` 覆盖为 `claude-opus-5-6` 和 `claude-sonnet-5-6`，等上游副本同步更新后再删掉这条覆盖。
- `modelPicker` 按用户的决定让 `/model` 只列 `opus`、`sonnet`、`haiku`、`fable` 四个别名，每个别名解析到上面变量固定的版本，内置的其他版本都不列。行的 `model` 写别名：在 picker 里选中一行会把它存进 `settings.json` 的 `model`，存 ID 会让机器停在当时的版本。别名行没有 label 时只显示 `opus` 和 `Custom model (opus)`，所以覆盖层从固定的 ID 生成 `Opus 5.6` 这样的 label，description 写 ID。`replaceBuiltInOptions` 去不掉 **Default** 行和当前 session 正在用的模型那一行。它只改 picker 显示什么，`--model` 和 `/model <id>` 仍然能选别的模型；要真正限制，得用 `availableModels`。Claude Code 只从 user、`--settings` 和 managed 设置读这个 key，项目设置里写了也不生效。
- `CLAUDE_CODE_AUTO_COMPACT_WINDOW` 把所有模型的压缩窗口设为 350K，在每周限额和压缩次数之间取舍：上游对 Opus 5.5 历史用量做的一次成本回放里，1M 的成本是 400K 的 1.2 倍，400K 以下每降 50K 大约省 3%，而压缩次数增长得更快。如果压缩明显影响长任务，或者每周限额不再是瓶颈，就调高。按用户的决定用这个变量而不用 `autoCompactWindow` 设置，因为这里从不按模型或在会话中途调整窗口：变量优先于所有 `autoCompactWindow` 设置，所以 `/autocompact` 和 `/config` 改不了窗口，Claude Code 提示改用它自带的 auto window 时也不会出现。Bash tool 启动的进程会继承这个变量，所以用另一个配置目录嵌套运行的 `claude` 也在 350K 压缩，除非它 unset 这个变量；加载这份设置的运行无论如何都从设置里拿到它。
- 用 `claude -p --output-format json` 里的 `modelUsage[].contextWindow` 或 statusline 的 `context_window.context_window_size` 测量上下文窗口；压缩窗口和模型选择器里的 1M 标签都不代表它。`dot_claude/scripts/executable_statusline.sh` 只从这个变量读取压缩窗口；窗口改回用设置配置时，要更新并测试它。
- `promptCacheTtl: "1h"` 是给 gateway 模式的，否则它只缓存 5 分钟；订阅本来默认就是 1h。不要设置 `ENABLE_PROMPT_CACHING_1H`：它也会把 subagent、workflow 和辅助请求改成 1h，它们空闲的间隔很短，很少能赚回写入的额外费用。

## 集成

- 显式保留 `CLAUDE_CODE_ENABLE_CFC=0`：不设置时，客户端会退回 `~/.claude.json` 里的 `claudeInChromeDefaultEnabled`。它不管 `chrome-agent` 和 `chrome-user` MCP 工具。
- `CLAUDE_CODE_DISABLE_CRON=1` 去掉 `/loop` 和 Cron 工具，但 `ScheduleWakeup` 仍然会注册，所以要 deny 它。只有带这个开关的新 session 和恢复的 session 都没有任何方式创建、保留或运行定时唤醒时，才删掉这个 deny。
- `disableBundledSkills=true` 让仓库管理的 skill 注册表保持权威。`disableWorkflows` 不设置，因为 `ultracode` 依赖动态 workflow。
- `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` 让 `owner/repo` 形式的 plugin 和 marketplace 来源直接用 HTTPS clone，不先试 SSH；`Host github.com` 条目把 SSH 交给 YubiKey，不设置时后台更新 marketplace 会弹出 PIN 提示，几秒后又放弃。
- `preallow@entwining-claude-marketplace` 是用户自己的插件，它读什么写在它的 README 里。`pluginConfigs` 不声明，让它每台机器的 `model` 和 `effort` 在 apply 后保留。
- 保留 `leftArrowOpensAgents: false`，防止误把 Rexume worker 转到后台。Rexume 把一个任务绑定到一个对话，用 `←` 转到后台会让对话换一个新的 session ID 继续，任务就不再收集它的 turn，而 `task send` 仍然发给原来那个。这个设置只关掉前台的 `←` 快捷键；`claude agents` 和 `/bg` 仍然能用。等把已注册的 worker 转到后台后仍能收集 turn、送达请求时，再打开这个快捷键。
- `crossSessionInbound: "accept"` 是用户的决定。不设置时，发送方的权限模式类别和接收方不同时，Claude Code 会扣住这条 peer 消息等待批准；没有声明类别的消息，比如 Rexume 发的，在接收方跳过权限提示时也会被扣住。Rexume 的插件覆盖不到用户停止一个 turn 之后的那段时间，所以 bypass 模式的 worker 会在那里等用户。在这台机器上这个扣留保护不了多少，因为任何能运行 Bash 的 session 都已经能通过 Rex socket 在 sandbox 外执行命令；如果那个 socket 离开 `allowUnixSockets`，重新考虑。
- Rex 的 `SessionStart`、`UserPromptSubmit` 命令和 Rexume 的 `SessionStart`、`UserPromptSubmit`、`Stop`、`StopFailure` 命令保持原样，这样[它们的安装程序能认出源文件里的注册](../../.github/CONCEPTS.md#rex-集成)。
- `worktree.baseRef` 不设置，新 worktree 从 `origin/<default-branch>` 分出，不带上本地 HEAD 的状态。
