# 仓库概念

## 与上游的关系

本仓库以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础。[`upstream-sync/rules.conf`](upstream-sync/rules.conf) 按上游路径给每个文件定一种处理方式。跟随的文件整份接受上游改动，按本地怎么用分三种：`follow` 原样使用，`inherit` 由本地覆盖层引入 `upstream.*` 副本再修改，`reference` 只用来对照、由本仓库另写本地文件。`watch` 的文件不进入本仓库、上游改动只用来学习，`skip` 的文件本仓库不需要。上游没有这个路径的本地文件用 `local` 按本地路径登记；代替上游文件的本地文件由带 `>` 的规则隐含登记：`inherit` 的覆盖层一般是模板，用上游文件的路径，上游文件不是模板时再加 `.tmpl` 后缀；不能用模板的覆盖层和 `reference` 的本地文件由规则末尾的 `=` 写明。上游以后用到这些路径时，改动不会写进来。上游改动由 [`upstream-sync`](upstream-sync/) 整理成工单，逐个 commit 决定后才合并进 `main`，所以跟随的文件停在最后一次处理到的上游 commit。本仓库不运行 Renovate，`.github/dev-tools` 里的版本和 `.chezmoiexternal.toml` 里固定的 commit 也随工单从上游进来。

跟随的文件需要本地改动时，规则改为 `inherit`，用覆盖层：上游文件复制成 `.chezmoitemplates/` 下的 `upstream.*` 副本，本地模板用 `includeTemplate` 引入副本，只叠加差异。叠加的改动依赖副本里的某段内容，例如一行 `zoxide init` 或结尾的一组 include；上游改掉这段内容时，本地模板用 `fail` 让渲染报错，不让改动静默失效。哪些上游文件有 `upstream.*` 副本，以 [rules.conf](upstream-sync/rules.conf) 里带 `>` 的规则为准；`reference` 的本地文件不引入副本，`upstream-sync check` 要求 `inherit` 的覆盖层写出副本的文件名。

## 初始化

[`.chezmoiscripts/`](../.chezmoiscripts/) 里的脚本文件名不带排序前缀。一个脚本依赖同一阶段的另一个脚本时，先检查对方的结果再写入。指定 target 的 apply 只运行指定的脚本，按 target 路径的顺序运行。输入文件要在前一次调用里单独先 apply，因为即使是 `after` 脚本，也会在同一次调用里指定的文件写入之前运行。

只在计划重跑时才改安装脚本。`run_once` 和 `run_onchange` 按[渲染后的内容](https://www.chezmoi.io/user-guide/use-scripts-to-perform-actions/#understand-how-scripts-work)触发，内容包括注释和安装脚本里嵌入的 `Brewfile` hash。手动删掉一个工具不会改变触发条件，所以要[重新调度它的安装脚本](SETUP.md#重跑安装脚本)。

会打印进度或无事可做提示的外部命令，用 [`step`](../.chezmoiscripts/.lib/step.zsh) 包装。不打印内容的命令和需要交互的命令不包装，包括 `brew bundle`、`sudo`、浏览器登录、启动 GUI 和 YubiKey 操作。修改这个被 source 的库不会改变脚本的触发条件。给需要交互的安装脚本加 `step`，要等另一个改动本来就会让它重跑时一起加。

agent 和开发工具的安装脚本在同步文件之后的 `after` 阶段运行，因为 proto 从部署后的 [`.prototools`](../dot_proto/dot_prototools) 解析版本。agent 安装脚本先运行，先通过 proto 装好 Node.js 再安装 Pi。

GPG 设置在同步文件之前的 `before` 阶段、Homebrew 装好 GnuPG 之后运行，因为 chezmoi 解密文件需要 YubiKey。sandbox 里的客户端启动的 daemon 会继承它的 sandbox，访问不到卡，所以 `~/.gnupg/common.conf` 里的 `no-autostart` 把 gpg-agent 和 keyboxd 交给 launchd。这也让 dirmngr 不会为了查询 keyserver 而启动。设置脚本通过 HTTPS 从卡上存的 URL 导入公钥。

LaunchAgent 在登录时和之后定期启动缺失的 daemon，并替换还在用旧 GnuPG keg 运行的 daemon。只升级了库时 GnuPG 的 keg 可能不变，所以 GPG 脚本也跟踪已链接的 keg，在下一次 apply 时重启 daemon。

上游还会创建一个区分大小写的 `Code` APFS 卷，本仓库跳过了这个脚本，`~/Code` 是 home 所在卷上的普通目录。

## 软件包和工具的归属

按一个工具能等多久新版本，选择它的安装和更新方式。

- Coding agent 跟随最新版本。Claude Code 和 Pi 由厂商安装程序安装。Claude Code 自己更新。unattended job 分别更新 Pi 和它的扩展，并升级 [`Brewfile`](../Brewfile) 里的 `antigravity-cli` 和官方的 `codex` cask。`antigravity-cli` cask 关掉了 `agy` 的自动更新。
- `Brewfile` 安装 `ctx7` 和 `ops` skill 用到的服务 CLI，`twg` 除外。`twg` 由 agent 安装程序安装，由 unattended job 升级。Claude Code 的 sandbox 写不了 gh 的 extension 目录，所以 [setup 脚本](../.chezmoiscripts/run_onchange_after_install-gh-extensions.sh)在 apply 时安装 gh extension。安装可以早于[后台升级需要的 gh 登录](SETUP.md#装完之后)。
- 后台开发工具的版本固定在 `.github/dev-tools`，随上游工单更新。
- proto 管理 Node.js、Bun、pnpm 和 Go，rustup 管理 Rust。本仓库不给这些运行时固定版本，也不设等待期。proto 的 shim 要排在 Homebrew 前面，这样 CLI 依赖拉入的 Homebrew Node.js 和本地 `Brewfile` 装的 Homebrew `go` 不会覆盖项目选定的版本。
- GUI 和日常 app 是 `Brewfile` 里的 cask。本机不用 mas 安装软件，本地覆盖层去掉上游的 `mas` formula 和所有 `mas` 条目。

上游的 `Brewfile` 映射到 [`upstream.Brewfile`](../.chezmoitemplates/homebrew/upstream.Brewfile) 副本。`brew bundle` 直接读取源目录里的 [`Brewfile`](../Brewfile)，不经过 chezmoi 渲染，所以本地覆盖层用 Brewfile 本身的 Ruby 写：先执行副本，去掉本机不用的 app 和服务 CLI，例如 Resend 和 Inngest 的 CLI，再加上自己的 app 和 PHP、Composer 等开发工具。副本里没有要去掉的条目时，`brew bundle` 报错。这个覆盖层只能叫 `Brewfile`，规则用 `= Brewfile` 写明它。上游的安装脚本只嵌入本地 `Brewfile` 的 hash，副本更新时不会重跑，所以它也映射到[副本](../.chezmoitemplates/chezmoi/upstream.run_onchange_before_install-brew-packages.sh.tmpl)，本地的[安装脚本](../.chezmoiscripts/run_onchange_before_install-brew-packages.sh.tmpl)引入这个副本，再嵌入 `upstream.Brewfile` 的 hash。本机不用 mas，覆盖层也去掉了用于切换 App Store 区域的代码，保留安装失败后的重试。

Brewfile 安装脚本运行 [`brew bundle --no-upgrade`](https://docs.brew.sh/Manpage#bundle-subcommand)。升级交给 [unattended job](../private_Library/private_LaunchAgents/com.liby.unattended-upgrades.plist.tmpl)，它也会在登录或重新加载时运行。[注册脚本](../.chezmoiscripts/run_onchange_after_setup-unattended-upgrades.sh.tmpl)嵌入 LaunchAgent 和它的 [helper](../private_Library/private_Application%20Support/com.liby.unattended-upgrades/executable_unattended-upgrades) 的 hash，改其中任何一个都会重新加载 job；只改 `Brewfile` 不会。helper 有自己的可执行路径，这样登录项能用它的名字称呼这个 job。App Store 的更新偏好留在本机。helper 还运行其他工具的更新、定期清理包缓存和升级后的维护，所以这个 job 做的不只是 Homebrew 升级。

安装和升级都会清除 Codex cask 可执行文件的 quarantine 属性。批准 CLI 本身覆盖不到它的辅助程序和替换后的文件。

有自己更新器的 cask 通过 Homebrew 的 [`HOMEBREW_NO_UPGRADE_AUTO_UPDATES_CASKS`](https://docs.brew.sh/Manpage#environment) 排除在 job 之外，这个变量设在 [`dot_homebrew/brew.env`](../dot_homebrew/brew.env) 里，Homebrew 因此使用 cask 自己的 `auto_updates` 声明，本仓库不另外维护一份列表。这个文件放在 `~/.homebrew/brew.env` 时，不要设置 `XDG_CONFIG_HOME`；job 里也不要加 `--greedy`。

一个 `run_onchange` 安装脚本先安装 proto 声明的工具，再逐个协调 [`.github/dev-tools`](dev-tools/) 里的声明，不删除机器上的其他工具；不要拆分它。Claude Code 的 Rust 插件运行 [`~/.local/bin/rust-analyzer`](../dot_local/bin/executable_rust-analyzer)，它在每个项目里都用 stable 工具链的 rust-analyzer。

后台工具都不急着更新，所以可以共用一个发布时间等待期。等待期给维护者时间撤回被攻破的版本。npm 和 PyPI 的版本由上游的 Renovate 固定，它等待的时间不能短于安装脚本，否则会固定一个安装脚本拒绝的版本。mbx 和 gopls 的等待期只有 Renovate 执行，因为 mbx 从指定的 GitHub release 安装，Go module proxy 也不能按发布时间过滤。

安装脚本把 [`uv.toml`](../dot_config/uv/uv.toml) 里的等待期直接传给 `uv tool install`，uv 找不到部署的文件时也有效。有些 npm 进程不继承 `.zshenv`，所以安装脚本用 `npm config set` 把这条策略写进 `~/.npmrc`。这个文件可能存有 registry token，所以不放进源文件。

npm、uv、pnpm（[`config.yaml`](../private_Library/private_Preferences/pnpm/config.yaml)）、Bun（[`.bunfig.toml`](../dot_bunfig.toml)）和 Cargo（[`config.toml`](../dot_cargo/config.toml)）对项目依赖保持同样的等待期。项目需要更新的版本时，用单条命令的覆盖方式。npm 的 `allow-git=none` 防止没有发布时间的 git 依赖绕过等待期。

`Brewfile` 拥有 `proto` 可执行文件。proto 的[自升级命令](https://moonrepo.dev/docs/proto/commands/upgrade)会在 `$PROTO_HOME/bin` 装一份副本，在这个 PATH 上遮住 Homebrew 的版本；proto 的独立安装程序也不是后备路径。

mbx 是本机的 Cargo 构建缓存：[`dot_zshenv`](../dot_zshenv) 把它的 Cargo shim 放在 `~/.cargo/bin` 前面，项目和 agent 不需要另外的 mbx 步骤。rustup 默认保持 stable，需要 nightly 的项目固定一个带日期的 nightly，因为后台 job 每天都会推进不带日期的 nightly，让它缓存的输出失效。缓存放在 `~/Code/.mbx`，和代码 checkout 在同一个卷上，移动和 clone 都便宜；保持 Cargo 默认的 target 位置，让输出进入 [mbx 管理的 target 生命周期](https://mr-boxington.jdx.dev/managed-targets)。在已有机器上移动[缓存目录](https://mr-boxington.jdx.dev/configuration)要显式迁移，否则旧缓存会落在回收范围之外。怀疑构建输出有问题时，在新的 target 目录里用 `MBX_VERIFY=1` 运行 [mbx 校验](https://mr-boxington.jdx.dev/troubleshooting)，让 Cargo 真的编译要检查的单元。

上游的 `.chezmoiexternal.toml` 把 zsh 插件和 rime-ice 的压缩包固定在指定 commit，[Rex 插件](#rex-集成)的 Git 仓库则跟踪 `main`，不固定版本。上游用 Squirrel 运行 rime-ice，本机用微信输入法，所以 Rime 的配置和部署脚本按 `skip` 处理。`.chezmoiexternal.toml` 映射到 [`upstream.chezmoiexternal.toml`](../.chezmoitemplates/chezmoi/upstream.chezmoiexternal.toml) 副本，本地 [`.chezmoiexternal.toml.tmpl`](../.chezmoiexternal.toml.tmpl) 解析副本，删掉 `Library/Rime` 及其下单独声明的语法文件和模型后输出其余的 external，副本里没有这个条目时用 `fail` 报错。

## 仓库校验

本仓库不运行 CI，也不带测试，上游的测试和 workflow 都不进入本仓库。本地改动在提交前用限定目标的 `chezmoi diff` 检查渲染结果。上游改动在工单里由 `upstream-sync affected` 渲染新旧两个版本，列出部署结果有变化的文件和脚本，任一版本渲染失败就报错。

## 配置归属

Codex、Claude Code 和其他应用会把运行时状态写进自己的配置，所以 [`modify_` 源文件](https://www.chezmoi.io/reference/target-types/#modify-file)只管理选定的字段，保留其余内容。归属根据应用里谁写这些字段来定，不看文件的形状。源文件完全拥有的子树整个替换，这样删掉的字段会消失；共享子树里应用自己的字段，通过覆盖或显式例外保留。覆盖会保留没声明的字段，所以删掉一个声明，不会清除它已经生效的值。

[在每台 Mac 上清理废弃的路径和字段](SETUP.md#更新已有的-mac)，这样仓库不用在 [`.chezmoiremove`](https://www.chezmoi.io/reference/special-files/chezmoiremove/) 里记录删除的历史。

JSON 和 TOML modifier 在解析后的值已经一致时原样输出输入，所以应用自己的格式和片段的 key 顺序都不算漂移。嵌在脚本里的片段，例如 [`codex/requirements.toml`](../.chezmoitemplates/codex/requirements.toml)，是脚本触发 hash 的一部分，改顺序会让脚本重跑。

源文件管理可移植、长期的偏好，包括操作习惯，前提是它们应该在多台机器间保持一致。和默认值相同的便利设置不写出来，除非显式值用来守住仓库边界，或者抵消观察到的回写漂移。生成的运行时状态、机器特定的路径和在别处同步的设置，留给它们自己的系统。

[macOS 设置脚本](../.chezmoiscripts/run_onchange_after_setup-macos-defaults.sh.tmpl)管理 Apple 自带的界面和电源偏好。它是覆盖层：去掉上游的一周从周一开始、输入法标记、第三方输入法列表、三指手势、Dock 的自动隐藏、app 列表和左下触发角、部分系统快捷键，再写入本机的区域、文件扩展名、功能键、触控板轻点、Dock 的最小化效果、图标跳动和图标大小、右上触发角、`.DS_Store`、Finder 的路径栏和状态栏、模拟表盘的菜单栏时钟；继承和去掉了哪些设置，列在脚本开头的注释里。首选语言用整个数组写入，手动添加的语言在重跑后不会保留；语言、区域和外观在下次登录时生效，不在当前会话生效。

[app 设置脚本](../.chezmoiscripts/run_onchange_after_setup-apps.sh.tmpl)只为 Itsycal 写入偏好，保留本机的日程天数、时钟格式、图标月份、尺寸和主题，不设置每周的第一天。

[登录项脚本](../.chezmoiscripts/run_onchange_after_setup-login-items.sh.tmpl)排除 Bob、Input Source Pro 和 Xnip。它先确认 Itsycal、Raycast、Surge 和 Rex 都已安装，再通过 System Events 补上缺少的登录项。单独改登录项不会重启 Itsycal。[默认应用检查](../.chezmoiscripts/run_after_check-default-apps.sh)只提示哪些文件类型需要在 Finder 里调整，不修改关联。

[Finder 工具栏脚本](../.chezmoiscripts/run_onchange_after_setup-finder-toolbar.sh.tmpl)在 `~/Applications` 里构建 `Open in VS Code.app` 和 `Open in Rex.app`，并管理 Finder 工具栏的按钮列表。Finder 工具栏只能放 app，所以每个按钮都是一个 AppleScript 小程序，向 Finder 取要打开的路径，再交给 `open`：`Open in VS Code` 用 VS Code 打开选中的文件和文件夹，没有选中时打开最前面窗口的目录；`Open in Rex` 取第一个选中的文件夹，或者第一个选中的文件所在的目录，没有选中时取最前面窗口的目录，Rex 在 app 当前显示的 session 里以这个目录新开一个 tab。第一次点击某个按钮时，macOS 会询问是否允许它控制 Finder。脚本整个替换 `com.apple.finder` 里 `NSToolbar Configuration Browser` 的 `TB Item Identifiers` 和 `TB Item Plists`，工具栏的其他设置留给 Finder，所以在 Finder 里手动调整的按钮，下次脚本运行时会被覆盖。VS Code 和 Rex 都由 `Brewfile` 在 `before` 阶段安装，所以第一次 apply 就能构建两个按钮。

[通知脚本](../.chezmoiscripts/run_after_setup-macos-notifications.py)修改 usernoted 的 group container，这需要[终端的宿主 app 有完全磁盘访问权限](SETUP.md#配置新-mac)。之后才注册的 app 在下一次 apply 时套用策略。存储里的值一致不能说明 usernoted 已经用上了它们，所以脚本在两次 apply 之间记住还没完成的重新加载。重新加载可能清掉正在显示的横幅。

把新的 macOS 大版本加进支持列表之前，先对照系统设置核对私有的 flags 位布局。更新一个 app 会改写整个 `apps` 数组。同时发生的注册或偏好修改可能因此被覆盖，即使那个 app 不在策略里，这个风险是接受的。

### Shell 启动

[zsh 在不同时机加载不同的启动文件](https://zsh.sourceforge.io/Doc/Release/Files.html#Startup_002fShutdown-Files)。agent 和 chezmoi 脚本需要的环境变量，以及必须排在 Homebrew 前面的工具链目录，放在 [`~/.zshenv`](../dot_zshenv)，不依赖交互式启动和 agent 的 shell 快照。[`~/.zprofile`](../dot_zprofile) 为登录 shell 设置 Homebrew 和 OrbStack，并在 macOS 的 `path_helper` 之后恢复工具链的优先级；[`~/.zshrc`](../dot_zshrc.tmpl) 放交互式设置。

Claude Code 的 Bash 工具和 Pi 运行 Homebrew 的 bash，分别由 [`CLAUDE_CODE_SHELL`](../.chezmoitemplates/claude/settings.json) 和 [`shellPath`](../.chezmoitemplates/pi/settings.json) 选定，因为模型写的是 bash，而在 zsh 下，不匹配的 glob、`=` 展开和不拆分的变量曾让其中一些命令悄悄出错。Codex 在这里用登录 zsh。这些 bash 进程从启动 agent 的 zsh 继承 PATH 和环境变量，不读任何 zsh 启动文件；launchd helper 两者都不继承，自己设置环境。proto 的 shim 目录要留在 `~/.zshenv` 设置的 PATH 里：`proto activate` 只在 zsh 的提示符和切换目录的 hook 里更新 PATH，agent 继承激活后的 PATH 以后，换了目录仍沿用启动它的那个项目的工具版本。

`~/.zshenv` 原样跟随上游，不设置 XDG 目录变量。Homebrew 在设置了 `XDG_CONFIG_HOME` 时从 `~/.config/homebrew` 读 `brew.env` 和 `trust.json`，没设置时从 `~/.homebrew` 读；launchd job 不读 zsh 文件，所以在 `~/.zshenv` 设置它，会让终端和后台 job 各用一份配置和信任名单。按 XDG 规范处理的工具在变量没设置时本来就用 `~/.config`、`~/.local/share`、`~/.local/state` 和 `~/.cache`。`~/.zshrc` 是覆盖层，它让 zoxide 用 `cd` 代替上游默认的 `z`，在上游内容之后定义本地 alias，覆盖或删除同名的上游 alias。最后它 source `~/.zsh/lib/*.zsh`，这些本地函数、alias 和补全只在本仓库里。

### Codex 配置

[Codex modifier](../dot_codex/modify_private_config.toml) 把[源文件管理的设置](../.chezmoitemplates/codex/config.toml)覆盖到 [Codex 用户配置](https://developers.openai.com/codex/config-reference/)上。它整个替换 `plugins`、`permissions.development` 和源文件声明的每个 `mcp_servers` 表。未声明的插件只保留 `enabled = false`，避免 Desktop 启动时重新启用它们。模板已指定 `default_permissions`，所以每次都删除 `sandbox_mode` 和 `sandbox_workspace_write`，因为这两个旧选项可能覆盖 profile。

过时的传输字段可能让整份配置失效。替换已声明的 server 时，只保留 Desktop 生成的 `node_repl.env` 和 `node_repl.env_vars`。Desktop 在 apply 之后还可能再写入它的运行时表。从源文件删掉整个 server 时，仍要[在本机清理](SETUP.md#更新已有的-mac)。

设置 `apps._default.enabled = false` 后，只列出启用的 app。上游只启用 Linear，本地覆盖层去掉了它，所以本机所有 app 都关闭。apply 时清掉未列出 app 的 `enabled` 覆盖，保留它们的权限和工具设置。`model` 和 `model_reasoning_effort` 留给每台机器自己决定。

内置的 `computer-use` 和 `unified-computer-use` 插件保持启用，后者提供 Desktop 的 `cua_repl`。不要写旧的 `mcp_servers.computer-use` 条目，因为它可能覆盖插件，并[和 Desktop 冲突](https://github.com/openai/codex/issues/24387#issuecomment-4531286877)。`code-review` 插件保持禁用，让 `gh` 和 `review` skill 一直是在 GitHub 上写 review 评论和合并 PR 的指定途径。

Desktop 把已注册的偏好存在 `[desktop]` 下，迁移后删除它们的旧副本，所以已注册的偏好在 `config.toml` 里管理。上游还用 modifier 把一个片段里没有注册设置的 persisted atom 覆盖到 `~/.codex/.codex-global-state.json` 上；本仓库跳过这个片段和 modifier，整份文件归 Desktop。Desktop 会把一部分 persisted atom 移到按账号区分的 `electron-owner-atoms:<hash>` 下，key 里的 hash 由账号 ID 算出，模板写不到那里。片段声明了被移走的 atom 时，每次 apply 都会把它们写回旧位置，`chezmoi diff` 一直显示这个文件有差异，Desktop 迁移时还会用写回的值覆盖保存的选择（[liby/dotfiles#67](https://github.com/liby/dotfiles/issues/67)）。本机关闭 Dot 通知，以免网页会话在 Mac 上重复提醒。推理强度选项由登录账号管理。

`approval_policy = "on-request"`、`approvals_reviewer = "auto_review"` 和唯一的自定义 profile `default_permissions = "development"` 要一起保留。[`.chezmoitemplates/codex/requirements.toml`](../.chezmoitemplates/codex/requirements.toml) 约束这组值，因为 [Desktop 保存的 agent 模式会覆盖 `config.toml` 里的审批设置](https://github.com/openai/codex/issues/33552)。这个约束去掉了内置模式，包括 Full Access。修改这个文件后重启 Desktop，因为目前只验证过它在启动时生效。这个文件还注册 `~/.codex/managed-hooks` 里的 hook，其中 [`guard-bash`](../dot_codex/managed-hooks/executable_guard-bash) 是唯一的 `PreToolUse` Bash hook，把每个事件交给 [agent guard](#agent-guard)。[Codex requirements 脚本](../.chezmoiscripts/run_onchange_after_setup-codex-requirements.sh.tmpl)把它装成 root 所有的 `/etc/codex/requirements.toml`，需要 sudo，所以在交互式终端里 apply。

`development` 文件系统 profile 独立存在，它的注释说明了写入列表的理由，以及为什么不拒绝任何读取：共享的禁读路径交给 [agent guard](#agent-guard)。其他写入，例如另一个 checkout 里 linked worktree 的共享 Git 目录，要经过批准的提权，在 sandbox 外运行命令。每个 workspace 根目录下精确列出的只读 `.git/config` 和 `.git/hooks`，和 Claude Code、Pi 拒绝写入的一致，但静态条目跟不到 linked worktree 的共享 Git 目录，所以在 profile 让它可写的地方，这个目录不受保护。profile 不复制各工具的缓存列表，也不放行宽泛的命令。文件系统权限不等于授权：凭据和环境文件什么时候可以改，由 [`local.md`](../.chezmoitemplates/agents/local.md) 的 Protected Inputs 决定，文件系统权限也不授权远程 Git 操作或涉及密钥的 chezmoi 操作。

[`sandbox/excluded-commands.json`](../.chezmoitemplates/sandbox/excluded-commands.json) 为 Codex 渲染 `prefix_rule` 的 `allow` 条目，为 Pi 渲染 `excludedCommands`。匹配的命令在 sandbox 外执行，不经过提权审核或 auto review；只有 sandbox 会破坏这个命令的日常操作，例如列出进程或查询镜像仓库，且这个前缀覆盖的所有操作都适合不经审核运行时，才加入这份清单。`ps`、`pgrep` 和指定的 Surge 诊断需要看到 sandbox 外的进程。agent-guard 拒绝会打印进程环境变量的 `ps` 调用。Surge 的状态修改、配置档导出和 HTTP 探测也不加入。`docker` 作为整个程序也符合这个标准，因为共享 socket 列表里的 Docker socket 本来就让 sandbox 里的客户端能指挥 daemon 挂载并写入任意路径。Claude Code 的 `sandbox.excludedCommands` 仍受它自己的权限规则和分类器约束，由同一模板按运行时单独生成。

[Browser modifier](../dot_codex/browser/modify_config.toml) 把[它的模板](../.chezmoitemplates/codex/browser/config.toml)覆盖到 Desktop 在那里写入的 full-CDP 和上传允许列表上，有意给予无需确认的 full-CDP 控制，让 agent 的运行不需要有人在键盘前。保留 `~/.codex/plugins/cache/openai-bundled/browser` 作为唯一额外的只读路径，让可信 worker 能加载 Desktop 的 Browser 服务：没有它，Chrome 无法通过可信 RPC 的路径校验（[openai/codex#40254](https://github.com/openai/codex/issues/40254)），而 chezmoi 的 `private_`、`readonly_` 源文件和 `chmod` 都不能建立可信的权限根。只有在删除源文件规则、apply、完全重启 Desktop、确认实际权限表里已经没有这条规则，并且新任务第一次初始化 Chrome 就成功、之前没有尝试或重试之后，才删除这个例外。

`features.network_proxy = true` 对 sandbox 里的命令执行 profile 的域名和 Unix socket 规则。Claude Code、Codex 和 [Pi 的命令 sandbox](#pi-配置) 从 [`sandbox/allowed-domains.json`](../.chezmoitemplates/sandbox/allowed-domains.json) 和 [`sandbox/allowed-unix-sockets.json`](../.chezmoitemplates/sandbox/allowed-unix-sockets.json) 渲染共享的域名和 socket；Claude Code 和 Pi 还渲染那里的其他列表。共享域名列表里由 `tailnet.dnsName` 渲染的条目在本机是 `*.tailnet.invalid`，`invalid` 是保留的顶级域名，永远解析不到。开发服务器和浏览器 SSO 回调需要 `allow_local_binding`，所以保留它。它也关掉了代理的私有地址检查，允许列表里的主机名因此可以访问私有地址。代理转发的请求仍受允许列表约束。直接连局域网的连接可能在 OS sandbox 里失败，而不显示代理的拒绝。Web search、MCP、Browser 和 Computer Use 有各自的网络控制。修改代理功能后重启 Desktop。

Claude Code 报告为 sandbox violation 的附带网络请求，在 Codex 里可能让整条命令停下。工具自己的遥测、更新检查或平台探测，用它的开关在 [`dot_zshenv`](../dot_zshenv) 里关掉，从终端启动的每个 agent 都继承这个文件的设置。只有没有这种开关的请求，才按[准入规则](../.claude/rules/claude-code-settings.md#sandbox)考虑加进共享允许列表；一个主机因为别的请求被允许后，它的开关仍然保持设置。

`cli_auth_credentials_store` 和 `mcp_oauth_credentials_store` 都明确设为 `keyring`，因为 `auto` 可能退回到明文文件。CLI 和指令试验启动器都启用 `secret_auth_storage`，使用 Keychain 保护的加密文件。切换存储不会迁移凭据，用户可能需要重新登录并单独检查 MCP OAuth。agent 不迁移、不改写、不删除真实的凭据存储。

`features.daemon_auto_start = false` 让每个 TUI 运行自己内嵌的 app server：共享 daemon 用启动它的那个终端的环境，运行所有连接上的 session 的 hook 和工具命令，所以 [Rex hook](#rex-集成) 会报告错误的 pane 或者不报告，工具命令里的 `REX_*` 指向别的 pane（[openai/codex#48500](https://github.com/openai/codex/issues/48500)）。已经在运行的 daemon，TUI 仍会连上它，停掉它会让连着的 TUI 离线。要停掉它，等它的 session 都不在工作，退出每个连着的 TUI 并记下它打印的 `codex resume <id>`，运行 `codex app-server daemon stop`，再在原来的 pane 里 resume 每个 session。

`features.omit_skill_descriptions = false` 把每个 skill 的 description 放回模型看到的 skill 列表。Codex 默认只列名字和路径，模型就看不出什么时候该用哪个 skill，比如 Rexume 要和 Rex 的 skill 一起加载。列表超出预算时，Codex 会缩短所有描述，不给提示。

### GitLab CLI 配置

[`GLAB_CONFIG_DIR`](../dot_zshenv) 把 `config.yml` 放在 `~/.config/glab-cli`，Claude Code 和 Pi 不需要 macOS 默认目录 `~/Library/Application Support` 的写权限，就能保存刷新后的 token。这个目录登记在[凭据目录列表](../.chezmoitemplates/sandbox/credential-directories.json)里并标记 `allowWrite`，agent guard 拒绝 agent 读取它。[modifier](../dot_config/private_glab-cli/modify_private_config.yml) 只管理[顶层偏好](../.chezmoitemplates/glab/config.yml)，登录状态留给 glab。

[设置脚本](../.chezmoiscripts/run_onchange_after_setup-glab.sh.tmpl)只在 glab 从没登录过那个 host 时打开网页登录。在 Maskey 里改了 OAuth application ID 或 registry 域名后，要[重跑它](SETUP.md#重跑安装脚本)。从列表里删掉的域名，Docker 仍把 glab 当作它的 credential helper。

glab 保存不了的 token 就拒绝刷新。Codex 的 sandbox 挡住更新 Keychain 需要的共享内存写入，所以 glab 把 token 明文存在 `config.yml` 里，刷新时不需要提权。Keychain 能保护备份，但限制不了 agent 通过 glab 能做的事。每次刷新都会让旧 token 失效，但拿到当前副本的人可以抢先刷新，保住这个 session。

刷新报 `invalid_grant` 时，用设置脚本里的登录命令。直接运行 `glab auth login` 会把 token 放回 Keychain。

### Claude Code 配置

Claude Code 设置、sandbox 和集成的决定写在 [`.claude/rules/claude-code-settings.md`](../.claude/rules/claude-code-settings.md)，只在编辑 Claude 相关源文件时加载。它是本仓库按本地配置完整重写的中文版；上游的同名文件跟随到 [`upstream.claude-code-settings.md`](../.chezmoitemplates/claude/upstream.claude-code-settings.md)，放在 Claude Code 不读取的目录里，上游改了它时，把改动移植到本地版本。

`~/.claude/settings.json` 由 [modifier](../dot_claude/modify_private_settings.json) 合并[设置片段](../.chezmoitemplates/claude/settings.json)，片段是覆盖层，本地改动叠加在这里。

`disableDeepLinkRegistration`、`DISABLE_TELEMETRY` 和 `DISABLE_ERROR_REPORTING` 放在 managed settings 里，由 [sudo 脚本](../.chezmoiscripts/run_onchange_after_setup-claude-managed-settings.sh.tmpl)装成 root 所有的 `/Library/Application Support/ClaudeCode/managed-settings.json`。用 `--setting-sources` 跳过用户设置的 session 也会读这个文件。任何 managed settings 文件都会让 Claude Code 把内置的 `cc-plugin-sec-default` 插件放在最外层，所以片段把 `prependPlugins` 设为空列表。

`~/.claude.json` 存放账号状态，[modifier](../modify_private_dot_claude.json) 只管理选定的字段，并按 0600 部署。

### Pi 配置

`~/.pi/agent/models.json` 和 `keybindings.json` 整份管理，那里的 `settings.json` 和 `mcp.json` 只管理一部分。[MCP modifier](../private_dot_pi/private_agent/modify_private_mcp.json) 替换[共享 MCP 片段](../.chezmoitemplates/mcp/servers.json)声明的每个 server，保留用 `pi mcp add` 添加的 server，所以 apply 也会撤销 `/mcp` 对已声明 server 保存的暴露或启用改动。[设置 modifier](../private_dot_pi/private_agent/modify_private_settings.json) 替换[设置片段](../.chezmoitemplates/pi/settings.json)声明的每个顶层 key，包括整个 `modelThinkingLevels`，所以 apply 有意覆盖在 UI 里保存的启动默认值和各模型默认值，让多台设备保持一致。临时的 `/model` 和 `/thinking` 选择仍然可用。apply 设置后，先 `/reload`，再用 `/model` 重新选模型，thinking 默认值才生效；resume 一个 session 可能恢复它记录的模型和级别。

`defaultProjectTrust` 设为 `"always"`，所以没有其他信任决定适用时，Pi 不提示就[加载项目资源](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/security.md#how-pi-chooses-a-trust-decision)。受信任的项目可以改变加载哪些扩展。

`tuiMode = "fullscreen"` 让输入框固定不动，对话单独滚动。[`dot_zshenv`](../dot_zshenv) 设置 `PI_CLIPBOARD_OSC52=1`，让远程 Rex pane 里复制的内容到达显示它的 Mac。`fullscreenCopyOnSelect = false` 让选中文字时不覆盖剪贴板，[`keybindings.json`](../private_dot_pi/private_agent/private_keybindings.json) 给 Pi 的复制加上 Cmd+C。fullscreen Pi 自己处理鼠标选中，所以 Rex 的[引用 action](https://github.com/Entwining/rex-plugins#quote_selection) 要靠 [Pi 扩展](https://github.com/Entwining/pi-extensions)才能引用 Pi 里选中的内容。

[`enabledModels`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/settings.md#model-and-thinking) 把启动时的模型选择和模型切换限制在 `rc-gateway/**` 和[同一份列表](../.chezmoitemplates/pi/model-overrides.json)里的 `anthropic` 模型，这份列表也提供 `modelOverrides`。改了范围后要开新 session（`/new` 或新的 `pi` 进程），`/reload` 不会让它生效。gateway 的模式要保留 `**`，因为它的模型 ID 里有斜杠。

开启 codemode 用于分类器工作。只覆盖 TypeSafe 的认证，保留 Pi 内置的分类器目录和 System One 协议适配器。

`rc-gateway` 的 [`thinkingLevelMap`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/models-configuration.md) 从 [models.dev 目录](https://models.dev/api.json)里 `vercel` 下同 ID 的条目推出：这条路由前面是 Vercel AI Gateway，它的[推理映射](https://vercel.com/docs/ai-gateway/models-and-providers/reasoning#how-reasoning-is-mapped)意味着请求成功不能证明要求的 effort 被执行了。每个列出的 `effort` 映射到同名的 Pi 级别，`none` 映射到 `off`，不支持的级别按 Pi 对这个映射的定义编码；不要给级别起别名，偏好的默认值放在 `settings.json`。

[`private_models.json.tmpl`](../private_dot_pi/private_agent/private_models.json.tmpl) 和共享覆盖里的 `contextWindow` 在路由的上限之内设定工作预算。默认值 400000 让 Pi 在长上下文质量下降之前压缩。让它远大于 [`compaction.reserveTokens`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/compaction.md)，或者设置 `compaction.modelOverrides["provider/modelId"]`。

gateway 给每个模型固定一个 provider，但它 `/models` 里的条目可能描述的是另一个 provider。路由的上限和价格，取 Vercel 按模型列出的 endpoints 里那个固定 provider 的一行。

- `maxTokens` 取工作预算、模型厂商文档写明的输出上限（有的话）和路由上限三者中最小的一个。
- `cost` 用基础价格换算成每百万 token 的美元价格，没列出的价格写 0。不写 `cost` 时，Pi 不显示 session 花费的估计。

用 `pi --list-models rc-gateway` 检查渲染出的上限，推理级别另外验证。

[Pi 扩展包](https://github.com/Entwining/pi-extensions)负责它的扩展的测试和发布；[提醒扩展](#共享-agent-指令)留在本仓库，因为它渲染共享的提醒文本。[`run_onchange_after_install-pi-extensions.sh`](../.chezmoiscripts/run_onchange_after_install-pi-extensions.sh) 在 CLI 安装之后安装这个 Git 包，包的注册交给 Pi，保留其他包和它们的资源过滤。

[Pi 策略模板](../private_dot_pi/private_agent/extensions/sandbox.json.tmpl)从共享列表生成 `~/.pi/agent/extensions/sandbox.json`，包括[命令例外](#codex-配置)。为了保护 agent 设置，它不包含 Claude Code 额外的 `~/.claude` 和 `~/.codex` 写权限。它还保护 Claude Code 的任务输出，在 orchestrator 读取之前不被改动。命令匹配、审批和 sandbox 启动失败由 [sandbox 扩展](https://github.com/Entwining/pi-extensions/blob/main/docs/usage.md#os-sandbox)处理。

`httpIdleTimeoutMs` 设成和 gateway 等待响应头的时间一致。Gemini 请求返回第一个 token 曾经用了超过五分钟。

Pi 的 `shellCommandPrefix` 为 `bash` 工具和 `!` 命令设置 `GIT_EDITOR=true`，这样 Git 使用默认说明或直接失败，不会等待编辑器。

Pi 的 `npmCommand` 对整个 `@earendil-works/*` scope 免除 npm 的[发布时间等待期](https://docs.npmjs.com/cli/v11/using-npm/config/#min-release-age-exclude)，因为 Pi 固定同一次发布里的兄弟包，它们必须一起更新；第三方包仍受等待期约束。扩展包用同样的等待期和豁免检查自己的开发依赖，因为安装 Git 包时也会解析它们。

`~/.pi/agent` 下的凭据、session、已安装的包和记录的信任决定都归运行时，所以这个目录绝不能整个纳入管理。两个托管的源目录保持 `private_`，以保留 0700 权限。

### Antigravity CLI 配置

每台 Mac 保留自己的模型和受信任目录。[设置 modifier](../dot_gemini/antigravity-cli/modify_private_settings.json) 管理[全屏显示、工具细节、用量指示器和沙箱权限](../.chezmoitemplates/antigravity/settings.json)。[hooks modifier](../dot_gemini/config/modify_private_hooks.json) 只替换 `~/.gemini/config/hooks.json` 里的 `dotfiles`。桌面 app 和 IDE 共用这份注册表，所以 [CLI 适配器](../dot_gemini/antigravity-cli/private_hooks.ts)跳过它们的 transcript。

[引导记录](../dot_gemini/antigravity-cli/cache/private_onboarding.json.tmpl)同时标记个人版和企业版已完成引导，也会跳过企业版首次启动的条款页。工作区写权限让账号检查超时后仍能写入当前项目。共享域名列表放行登录和模型查询需要的三个 Google API 主机。需要 Keychain 或 Unix socket 的命令有单独的沙箱例外。

## Rex 集成

### 设置和配置归属

重新打开 Rex 就会应用 [app 偏好](../.chezmoiscripts/run_onchange_after_setup-rex.sh.tmpl)，不用重启 server 和它运行的程序。偏好脚本是覆盖层：去掉上游的终端字体、回退字体、pane 密度、新 session 的起始目录、不活动 pane 的背景透明度、提示音、Dock 角标、行高和几项复制与选区效果，让它们保持 Rex 的默认值，再写入本机的字号。其中 `Workspace.experiments.*` 是实验功能，需要开启开发者模式。主题和 session 状态由 Rex 管理。[`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl) 也是覆盖层，去掉了上游找出本地 Rex app 并导入固定主题的那段，Rex 使用默认主题。Remote Control 保持开启，agent 的操作才能工作；能访问 server 的客户端本来就能执行命令。

按键绑定在 [init.lua](../dot_config/rex/init.lua) 里改，action 在 [Rex Plugins](https://github.com/Entwining/rex-plugins) 里改。[超过 24 小时后的第一次 apply](../.chezmoiexternal.toml.tmpl) 可能拉取新的插件代码，而 `init.lua` 没有变化，所以每次完整 apply 都会在运行中的 server 上[重新加载配置](../.chezmoiscripts/run_after_reload-rex-config.sh)。用 `chezmoi apply -R` 立刻拉取。

在哪台 Mac 上按 `Cmd+W` 或 `Option+Cmd+W`，就由哪台 Mac 运行[关闭确认](https://github.com/Entwining/rex-plugins#confirm_close)，远程的 pane 也一样。原生的关闭按钮和菜单不经过这个确认，可能不问就关掉一个空闲的 agent。

### Agent 集成

Rexume 的安装程序需要 `~/Library/LaunchAgents` 的写权限。它的 daemon 继承运行 [`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl) 的那个 pane 的 PATH，用它找到 `codex` 来发通知。

[Claude 设置](../dot_claude/modify_private_settings.json)和 [Codex hooks](../dot_codex/modify_hooks.json) 都通过[共享模板](../.chezmoitemplates/agents/merge-rex-hooks.tmpl)保留 Rex 已安装的 hook，避免 apply 覆盖新版命令。Rexume 的命令仍按安装程序生成的形式管理。Codex 按位置信任 hook，所以 Rex 排在 Rexume 前面。

apply 会整个替换 Claude 的 `enabledPlugins` 和 `extraKnownMarketplaces`，所以 Rexume 的插件和它的 marketplace 都要在这里声明。插件文件、Pi 扩展和 LaunchAgent 由 Rexume 安装。

Rex 和 Rexume 安装[各自的 skill](#skill-管理)。要停用 Rex 集成，除了关闭 **Integrate with available agents**，还要移除后台升级任务中的安装步骤，否则下次升级会重新启用集成。

**Let agents name sessions** 保持关闭，因为 Rex 会让每个 worker 都去改共享 session 的名字。改由协调的 agent 来命名。这个偏好、`setup-rex` 和后台升级任务的 `--session-naming=false` 要保持一致。

[Codex 内嵌的 app server](#codex-配置) 和 [`open` wrapper](../dot_local/bin/executable_open) 防止 agent 继承另一个 pane 的 `REX_*` 变量。只要那个 pane 还在，`rex whoami` 就会接受它。

[Lua 配置](../dot_config/rex/init.lua)把 Claude Code、Codex 和 OpenCode 的恢复交给 Rexume。Rexume 的 daemon 没有运行时，或者 OpenCode 没有它的插件时，pane 恢复成一个 shell。打开 Rex 的 Claude Code 规则之前，要让 [launcher](../dot_local/share/claude-launcher/bin/executable_claude) 把选定的路由写进记录的参数，否则 Rex 重放命令时会用保存的默认路由。

### hook 漂移

Rex 更新 app 和 server 后，旧 hook 可能悄悄丢失 pane 上下文。后台升级任务运行 `rex --autostart=false skill setup --session-naming=false`，更新 Rex 支持且已安装的 agent 集成。Codex 跳过尚未信任的新命令，更新后在 `/hooks` 核对。

app 和 server 各自更新。[Shell 启动文件](../dot_zshenv)先用 pane 的 CLI，再用本机 server 的 CLI，最后才用 Homebrew 从 app 链接的 CLI。改 hook 之前先查看 `rex version` 和 `rex server status`，旧的 server 可能把新的 hook 报告为过时。在 Rex 设置里更新 server 之前先保存工作，重启 server 会关闭所有 session。

## Agent guard

[agent-guard 包](https://github.com/Entwining/agent-guard)由 [`Brewfile`](../Brewfile) 从 `Entwining/tap` 安装，负责 guard 的规则、解析器和测试。[Claude Code 设置](../.chezmoitemplates/claude/settings.json)、[Codex requirements](../.chezmoitemplates/codex/requirements.toml) 下的 [`guard-bash`](../dot_codex/managed-hooks/executable_guard-bash)，以及 [Pi 扩展包](https://github.com/Entwining/pi-extensions#extensions)里的适配器，还有 [Antigravity CLI](#antigravity-cli-配置)，都运行它的 Homebrew 二进制。用 `/opt/homebrew/opt/agent-guard/bin/agent-guard`，因为 `brew upgrade` 安装新版前会先删掉 `/opt/homebrew/bin` 里的链接，而 `opt` 路径在安装期间仍指向上一个版本。

guard 启动不了时，每个 agent 都必须阻止受保护的调用。Claude Code 和 Codex 的 hook 要保持 `onFailure` 为 `"block"`。hook 超时要大于 guard 的内部时限，升级时查看 [guard 的运行时要求](https://github.com/Entwining/agent-guard/blob/main/docs/setup.md#register-claude-code)。`guard-bash` 自己处理缺失的二进制，这样报错里能写出安装命令。

Antigravity [忽略用户 hook 的执行错误](https://antigravity.google/docs/hooks/)。`PreToolUse` 或 `PostToolUse` 失败时，[shell 兜底](../.chezmoitemplates/antigravity/hooks.json)以成功状态退出，拒绝这次调用或扣下输出。shell 启动失败或 hook 超时时它无法起作用。Antigravity CLI 在返回命令结果前用 Gitleaks 检查输出，命中或检查失败时扣下输出，原文仍可能留在本机记录里。Claude Code 的 Bash 事后提醒无法阻止输出到达模型，已停用。

command sandbox 和 guard 防止 agent 因失误或听从读到的内容里植入的指令而损坏机器或泄露凭据，挡不住有意绕过它们的 agent；那需要单独的账号或机器，而这套环境放弃了这一点，因为 agent 要用用户自己已登录的 CLI、工具链和 checkout。guard 不认识的凭据目录在 [`sandbox/credential-directories.json`](../.chezmoitemplates/sandbox/credential-directories.json) 里登记一次，它生成 guard 的声明，guard 因此拒绝 agent 读取这些目录。标记 `allowWrite` 的条目属于要在那里刷新登录的 CLI，这些目录同时对 sandbox 里的命令可写，轮换后的 token 才能存回去。声明所在的 `~/.config/agent-guard` 不能出现在任何 sandbox 写入路径里，否则 sandbox 里运行的代码能改掉它。Claude Code 的设置不用 `Read` deny 保护凭据文件，因为 Claude Code 会把这类规则并入 sandbox，作用到 sandbox 里的每个进程；agent 自己的读取由 guard 拦截。

## 环境文件编辑

[`local.md`](../.chezmoitemplates/agents/local.md) 的 Protected Inputs 规定 agent 可以做哪些编辑。`mk env`、它的测试和 skill 归 Maskey 负责，Maskey 由 [`Brewfile`](../Brewfile) 安装。`mk env` 在 `~/Library/Caches/io.github.entwining.maskey` 下的备份含有原来的值，所以这个路径要留在 guard 的[凭据目录清单](../.chezmoitemplates/sandbox/credential-directories.json)里。

[guard](#agent-guard) 的拒绝信息里也写了这个命令。命令变化时，Maskey、guard 和 Protected Inputs 要一起改。

## Agent 浏览器

agent 操作网页用 Google Chrome Beta，由 [`chrome-agent`](../dot_local/bin/executable_chrome-agent) 用独立的 profile 和 127.0.0.1 上的 DevTools 端口启动，连接时不弹出需要有人在 Mac 前点击的 `Allow remote debugging?`。它是另一个 app，而不是个人 Chrome 的另一个 profile：Chrome 在默认数据目录上忽略 `--remote-debugging-port`，在个人数据目录上开端口会暴露其中所有 profile，而 `Google Chrome.app` 的第二个实例和个人 Chrome 共用同一个 app 身份。launcher、`chrome-agent` MCP server 和 [Snowflake CLI wrapper](#snowflake-cli) 都写明了这个端口。

本地进程，包括 sandbox 里的命令，都能通过没有认证的 DevTools 端口操作 Chrome Beta、读取它的 cookie。换成随机端口号，或者用这些进程读得到的 token 保护，都起不到隔离作用。只有在这个浏览器只登录 [agent 需要的账号](SETUP.md#装完之后)时，才接受这种暴露。端口保持只绑定 loopback，绝不传 `--remote-allow-origins=*`，它会去掉 Chrome 防止网页连接的 Origin 检查。

每个 `chrome-agent` MCP server 按需启动 Chrome Beta。浏览器之后退出时，[在 sandbox 外运行 `chrome-agent`](../.chezmoitemplates/agents/local.md)，为已有的 server 重新启动它。macOS 可能在登录时用默认数据目录重新打开 Chrome Beta。launcher 只让这个实例退出，遇到其他不在端口上应答的实例时只报告。如果按需启动不可靠，用 LaunchAgent 让浏览器常驻。

agent 工作时让 Chrome Beta 留在后台。打开 `/json/new` 或调用不带 `background` 的 `Target.createTarget` 会恢复最小化的窗口。所以 MCP server 用 `--backgroundNewPages`，Snowflake wrapper 创建后台 target。Snowflake 在登录卡住时可能把窗口拉到前面。

`chrome-user` MCP server 用 `--autoConnect` 连接个人 Chrome，只用于需要用户个人账号或已打开标签页的任务，Chrome 每次连接的 Allow 提示保护这些登录。Claude Code 和 Pi 从[同一个片段](../.chezmoitemplates/mcp/servers.json)渲染 MCP server，Codex 从同一个条目渲染 `chrome-agent` 表；Codex 用自带的 Chrome 插件连接个人 Chrome，不用 `chrome-user`。该用哪个浏览器写在 [`local.md`](../.chezmoitemplates/agents/local.md) 的 Tools 里。只有 server 名字时，agent 会用个人 Chrome 打开工作 dashboard。

两个 server 只在自己的临时目录、客户端的 workspace 和[允许的目录](../.chezmoitemplates/mcp/allowed-directories.json)里读写本地文件，例如快照、截图、脚本和上传的文件。允许的目录包括 agent 放临时文件的临时目录（`/private/tmp` 里放着 Claude Code 和 Pi 的临时文件），以及放长期 worktree 的 `~/Code/worktrees`。server 在所有 command sandbox 之外运行，所以允许的目录里如果有凭据存储，`upload_file` 就能把 sandbox 禁止读取的文件传出去。

## 共享 agent 指令

Claude Code、Codex、Pi 和 Antigravity CLI 共用的行为写在 [`local.md`](../.chezmoitemplates/agents/local.md)，四个运行时的根文件都只引入它。它的每个章节和上游 [`.chezmoitemplates/agents/`](../.chezmoitemplates/agents/) 里的一个片段同名，顺序也相同。渲染出来的评估文档是派生的证据，不放进仓库。Antigravity 从 [`~/.gemini/AGENTS.md`](../dot_gemini/private_AGENTS.md.tmpl) 读取它，在它的[全局规则位置](https://antigravity.google/docs/rules/)里只保留这一份。

换新一代模型是检查这些指令的时机，不是重写它们的理由。先更新固定的模型 ID，再用保存的用例在当前文本上、用每个运行时的主模型跑一遍。只有用例在那里失败，或者实际使用已经满足某条撤回条件时才改文字。没有通过对比就落地的改动，记下带阈值和截止日期的撤回条件，到期写下结论，`no change` 也要写。

Pi 通过 [`~/.pi/agent/AGENTS.md`](../private_dot_pi/private_agent/private_AGENTS.md.tmpl) 读取共享指令，不用 `APPEND_SYSTEM.md`，因为项目的 `.pi/APPEND_SYSTEM.md` 会替换同名的全局文件，而全局和项目的 context 文件可以共存。

要对照这些指令的基线和候选版本时，[`run-trial.ts`](instruction-eval/run-trial.ts) 用给定的文件作为全局指令，运行一次受限的 Claude Code 或 Codex 试验；它没有 Pi 的条目。CLI 独立升级时，可能在 model 开始第一轮之前就让启动失败，所以每批试验前先运行它的 `selftest`，不依赖 CI。用例、评分和运行记录来自真实 session，不放进仓库。

每个运行时在需要的事件上交付[提醒片段](../.chezmoitemplates/agents/reminders/)，不经过根模板。新增提醒时，加一个片段，再在每个适配器里接上它的事件。[证据提醒](../.chezmoitemplates/agents/reminders/evidence.md)放在用户提示旁：上游在长会话回放中发现，比起在启动时交付同一要求，这样更能促使 agent 在报告问题前查证；本地启动指令仍保留原有的证据要求。[压缩提醒](../.chezmoitemplates/agents/reminders/compaction.md)在接续时要求重新核对会话带过来的状态，继续遵守 skill 加载和对话语言要求。压缩后，证据提醒要在压缩提醒之后再交付一次，因为摘要可能丢掉原来跟在用户提示后面的那份。

四个运行时在第四次压缩后随新提示附上[交接提醒](../.chezmoitemplates/agents/reminders/handoff.md)。独立的新任务交给同一个 Rex session 里的新会话，当前任务的后续工作和其他 agent 委派的工作留在原会话。Codex 只统计当前记录，分叉前的压缩可能不计入。

- Claude Code 的 [`reminders.sh`](../dot_claude/hooks/executable_reminders.sh.tmpl) 和 Codex 托管的 [`reminders`](../dot_codex/managed-hooks/executable_reminders.tmpl) 在每次 `UserPromptSubmit` 和来源为 `compact` 的 `SessionStart` 各交付一份。Claude Code 子 agent 收不到 `UserPromptSubmit`，所以由 `SubagentStart` 用 JSON `additionalContext` 交付证据提醒，这个事件会忽略普通输出。Codex 给委派的任务本来就会提交提示。
- Codex 要靠 [requirements 脚本](../.chezmoiscripts/run_onchange_after_setup-codex-requirements.sh.tmpl)注册这个 hook。它处理提示的分支还带着 Codex 专用的 Markdown 链接规则。Codex 在压缩和下一轮之间退出时，[排队的提醒可能丢失](https://github.com/openai/codex/issues/56316)，hook 在 resume 时补不回来。
- [Pi 的 `reminders.ts` 扩展](../private_dot_pi/private_agent/extensions/reminders.ts.tmpl)把提醒插进请求，不保存在 session 里。证据提醒放在每条提示之后，两种提醒放在压缩后保留下来的旧消息之后，这样两次压缩之间，每次请求都是下一次请求的前缀，可以用作缓存。模型支持在会话中插入系统消息时使用系统消息，否则用 `<system-reminder>` 标出提醒，避免交接时把它当成用户授权。
- [Antigravity CLI](../dot_gemini/antigravity-cli/private_hooks.ts) 在每轮开始时发送证据提醒，在 checkpoint 之后的第一次 `PreInvocation` 发送两种提醒。自动压缩和 `/compact <task>` 可能在 hook 运行之后才写 checkpoint，所以第一次回复可能早于提醒。更新时一起部署入口和[提醒模块](../dot_gemini/antigravity-cli/private_reminders.ts.tmpl)。

改用新适配器后，chezmoi 不会自动删掉已退役的 `~/.claude/hooks/post-compact-reminder.sh`、`~/.codex/managed-hooks/compaction-reminder`、`~/.codex/managed-hooks/contextual-markdown-links` 和 `~/.pi/agent/extensions/compaction-reminder.ts`。等新注册生效后清理这些文件；Pi 的旧扩展还在时会重复交付压缩提醒。

## Snowflake CLI

每个 agent 都通过 [`~/.local/bin/snow`](../dot_local/bin/executable_snow) 运行 Homebrew 的 `snow`。这个脚本由 Homebrew snow 自己的解释器运行，让 connector 的 token 缓存工厂选择它的 Linux 文件缓存 `~/.cache/snowflake/credential_cache_v1.json`，所以一次浏览器登录可以供之后每个 `snow` 进程使用，直到 token 过期。在那之前，token 放在任何以用户身份运行的进程都能读的文件里，所以它的目录登记在 guard 读取的[凭据目录列表](../.chezmoitemplates/sandbox/credential-directories.json)里。其他做法代价更高：Keychain 在每次 Homebrew Python 升级后会在每个并发进程里再问一次，不缓存则每次调用都要浏览器登录。

[Shell 启动](#shell-启动)要让 `~/.local/bin` 排在 `/opt/homebrew/bin` 前面，agent 才会用到 wrapper。如果 connector 升级后去掉了 `token_cache` 模块，就让导入失败，重新选择 token 的存储方式。悄悄回退会让 Keychain 提示重新出现。

wrapper 通过 DevTools 端口在 [agent 浏览器](#agent-浏览器)的后台标签页里打开登录页，`snow` 退出时关闭这个标签页，所以浏览器里身份提供方的 session 会完成登录，不抢用户的焦点。这个 session 结束后，身份提供方会等待用户操作，所以登录在静默登录通常需要的几秒之后仍未完成时，wrapper 把浏览器拉到前台。command sandbox 能访问这个端口，所以浏览器运行时，sandbox 里的 `snow` 也能登录；启动浏览器属于启动 app，需要在 sandbox 外调用。在 Claude 上，`permissions.allow` 和 `sandbox.excludedCommands` 让直接的 `snow` 调用在 sandbox 外运行，[排除规则匹配不上](../.claude/rules/claude-code-settings.md#sandbox)的调用，例如经过管道或重定向的，仍留在 sandbox 里。在 Codex 上，`snow` 在内层 sandbox 里运行，除非批准的提权把它移出去，它通过 profile 的 `~/.cache` 写入权限写 token 缓存。

打不开登录页、又没有设置 `SNOWFLAKE_AUTH_FORCE_SERVER` 时，wrapper 在 connector 停在要求粘贴重定向 URL 的提示之前，按 [Snowflake 恢复说明](../dot_agents/skills/ops/references/snowflake.md)打印提示，让人重新运行不带修饰的命令。Codex 的 `SNOWFLAKE_AUTH_FORCE_SERVER=true` 则让 connector 的 loopback 回调保持等待，同时 agent 通过浏览器控制打开打印出的 URL，这需要那个浏览器里有身份提供方的 session。服务端授权由 Snowflake RBAC 负责。不要把路由收窄到 `snow sql -q`，也不要恢复 workspace 的 `uvx` 运行时。

## Skill 管理

[`dot_agents/skills/<name>/SKILL.md`](../dot_agents/skills/) 是 chezmoi 管理的 skill 的源文件，部署到 `~/.agents/skills`；Claude Code 通过托管的 `~/.claude/skills` symlink 读取它，所以不要在 `~/.claude/skills` 下加 skill。用 `chezmoi source-path` 找到已安装路径对应的源文件，改源文件。批量维护时排除不由本仓库管理的已安装 skill，只在用户点名时改它们；`~/.agents/.skill-lock.json` 是运行时的安装状态。`references`、`scripts` 和 `assets` 放在所属 skill 里面，没有索引、清单或分类目录。

源文件只放文字有人负责维护的 skill，这样上游指南不会在这里悄悄过时。`dot_agents/skills` 里的 skill 都跟随上游的文字，本仓库自己写的只有仓库级的 [`upstream-sync` skill](../.agents/skills/upstream-sync/)；不适用的上游 skill 本仓库跳过。本地 skill 没覆盖的 CLI workflow，让它去查已安装版本的指南。不要[全局安装上游的 glab skill](https://docs.gitlab.com/cli/skills/install/)，因为它会写到托管 skill 的路径上。

[Homebrew 安装脚本](../.chezmoiscripts/run_onchange_before_install-brew-packages.sh.tmpl)链接 Maskey 和 Sessidx 的 skill。[`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl) 安装从 CLI 加载 Rex 和 Rexume 指南的 stub。缺了某个条目时，重新运行对应的安装程序。[`symlink_surge`](../dot_agents/skills/symlink_surge) 指向 Surge.app 里的 skill。

## 身份和加密数据

脚本只在运行时才需要的私有值，可以在那时从 [Maskey](#凭据) 读取，这样新 Mac 不用提示输入，前提是脚本在 Homebrew 安装脚本装好 Maskey 之后运行。模板渲染的值仍然靠提示输入：`chezmoi init` 在 Maskey 安装之前就渲染 `.chezmoi.toml.tmpl`，而且让模板读取 Maskey 会让每次 `chezmoi diff`、`status` 和 `apply` 都依赖 Keychain。

[`.chezmoi.toml.tmpl`](../.chezmoi.toml.tmpl) 引入上游配置模板的副本，`init` 时提示输入账号相关的值。本机没有 Tailscale，所以它把 `tailnet.dnsName` 换成常量 `tailnet.invalid`，不提示输入：上游的 sandbox 允许列表要渲染 `*.<tailnet.dnsName>`，Pi 的 sandbox 要求 `*.` 后面至少有两段域名。以后有 tailnet 时，去掉这处替换。

GPG 私钥留在 YubiKey 上，[初始化](#初始化)只导入公钥。`.chezmoi.toml.tmpl` 把上游的收件人换成本机的 key；上游的加密文件本仓库解不开，所以都是 `skip`。

agent 在 `~/.ssh` 下只能读顶层的 SSH 客户端配置（`config`、`config.*`）、公钥、`allowed_signers` 和 `known_hosts`。整个目录受保护，所以私钥不需要命名约定。[guard](#agent-guard) 和 [sandbox](../.chezmoitemplates/sandbox/allowed-read-paths.json) 放行 `known_hosts*`，它能匹配的文件比这份权限说的多。

### Git 身份和签名

GitHub 验证 YubiKey 签名密钥的 OpenPGP 签名。GitLab 用注册在 GitLab 账号上的认证密钥，验证卡上认证密钥的 SSH 签名，所以工作邮箱不会成为个人 OpenPGP 密钥的 user ID，这把密钥公开时不带任何雇主信息，以后也不用从密钥上撤销。本地 Git 用加密的 `~/.ssh/allowed_signers` 验证这些签名，GitLab 不读这个文件。

[`~/.config/git/config`](../dot_config/git/config.tmpl) 是覆盖层，去掉上游结尾的 include，换成本仓库的规则。全局 `[user]` 是个人身份，另外加了几个本地 alias。remote 指向 GitHub（SSH 或 HTTPS）的仓库引入 `github.config`，remote 指向私有 GitLab host（SSH 或 HTTPS）的仓库引入 `gitlab.config`，remote 指向 `gist.github.com` 的仓库引入关闭 commit 和 tag 签名的 `gist.config`，`~/Code/` 下的仓库引入 `performance.config`。按 remote 选择身份，clone 放在哪里都能用对身份；用错时，GitLab 的 push 规则会拒绝 GitHub 身份。`github.config` 也是覆盖层，把上游的 `[user]` 换成本仓库的 GitHub 身份，签名设置照用上游。

[设置脚本](../.chezmoiscripts/run_onchange_after_setup-gitconfig.sh.tmpl)从 `gpg --card-status` 读取签名密钥 ID，写进 [`github.config`](../.chezmoitemplates/git/github.config)。它用 Git 的 `key::` 形式把导出的认证密钥嵌进 [`gitlab.config`](../.chezmoitemplates/git/gitlab.config)，所以签名不需要 `~/.ssh` 下的密钥文件。它从 Maskey 读到两个身份字段之后才替换 `gitlab.config`，读取失败时保留之前的身份。

[更换签名 key](SETUP.md#更换签名-key) 不会改变两个脚本的触发条件。

[`git-ssh-gpg-agent`](../dot_config/git/executable_git-ssh-gpg-agent) 的存在原因是：gpg-agent 在 `~/.gnupg/S.gpg-agent.ssh` 提供卡上的 SSH 密钥，而 shell 的 `SSH_AUTH_SOCK` 指向 macOS 的 ssh-agent。这个 wrapper 把 `SSH_AUTH_SOCK` 指向 gpg-agent 的 socket，再作为 GitLab 的 `gpg.ssh.program` 运行 `ssh-keygen`。Git 通过 HTTPS 访问 GitHub 和 GitLab，认证用 `gh` 和 `glab` 的 credential helper，私有 GitLab 的 SSH URL 由全局 Git 配置改写成 HTTPS。SSH 配置里的 `IdentityAgent` 让 `git@github.com:` URL 和直接运行的 `ssh` 继续可用，[共享的 sandbox Unix socket 列表](../.chezmoitemplates/sandbox/allowed-unix-sockets.json)让 sandbox 里的命令能访问 gpg-agent。

[SSH 配置](../private_dot_ssh/private_config.tmpl)是覆盖层：把上游引入的私有 host 配置换成本仓库加密的 `config.vps`，并在结尾对所有 host 用 `IdentityAgent` 指向 gpg-agent 的 socket，不经过 Git 也能用卡上的认证密钥。上游只对 `github.com` 指定 gpg-agent。通过 `ssh.github.com` 连接 GitHub 和引入 OrbStack 的 SSH 配置都照用上游。改这个 socket 时，要一起改 SSH 配置覆盖层、wrapper 和共享的 sandbox Unix socket 列表。

### 凭据

[Maskey](https://github.com/Entwining/maskey) 通过 iCloud Keychain 同步它的 `icloud` store，本仓库里没有副本。本仓库只要求下面这些条目。条目的形式是 `<namespace>/<NAME>`，NAME 就是使用者收到的环境变量名。

```text
claude-gateway/ANTHROPIC_AUTH_TOKEN
claude-gateway/ANTHROPIC_VERTEX_BASE_URL
claude-gateway/ANTHROPIC_VERTEX_PROJECT_ID
context7/CONTEXT7_API_KEY
git/GITLAB_USER_EMAIL
git/GITLAB_USER_NAME
glab/GITLAB_CLIENT_ID
glab/GLAB_CONTAINER_REGISTRY_DOMAINS
npm/NPM_PRIVATE_SCOPES
pi/ANTHROPIC_API_KEY
pi/RC_GATEWAY_API_KEY
slack/SLACKCLI_TOKEN
typesafe/TYPESAFE_API_KEY
```

`mk run` 把选中的条目交给它启动的命令，并在命令输出里遮住每个选中条目的确切值，所以非机密的常量放在使用者里，存一个 `1` 会把输出里所有的 1 都遮住。`mk get` 把一个条目的值返回给调用者，前提是用户在 Maskey 里给这个条目授予了程序访问权限。之后任何能运行 `mk` 的程序都能读这个条目，所以只给下面用 `mk get` 读取的条目授权。每个使用者都用 `--store icloud` 指定 store，因为有第二个 Maskey store 的 Mac 可以把它设为默认，不带 `--store` 的命令就会去那里找条目。

各 namespace 的使用者：

- `claude-gateway`：[Claude launcher](../dot_local/share/claude-launcher/bin/executable_claude) 只在 gateway 模式下用 `mk get` 读取这些条目。
- `context7`：所有 Context7 的使用都经过 [Context7 skill](../dot_agents/skills/context7/SKILL.md)，它在 `mk run --store icloud context7` 里运行 `ctx7`，`CONTEXT7_API_KEY` 只到达这个子进程。这个 namespace 还可以有一个可选的 `CONTEXT7_BASE_URL`，默认没有；它指向一个转发官方 `/api/v2` 查询 API 的可信反向代理，结尾不带斜杠，同时要把这个主机加进共享的 [sandbox 允许列表](../.claude/rules/claude-code-settings.md#sandbox)。改 Context7 的配置后，通过 skill 运行一次 resolve 和 query 来验证。
- `git`：[Git 配置脚本](../.chezmoiscripts/run_onchange_after_setup-gitconfig.sh.tmpl)用 `mk run` 把 `GITLAB_USER_EMAIL` 和 `GITLAB_USER_NAME` 写进 `gitlab.config`，作为 [GitLab 身份](#git-身份和签名)。
- `glab`：[glab 设置脚本](../.chezmoiscripts/run_onchange_after_setup-glab.sh.tmpl)在 `mk run` 下的命令里，把私有 GitLab 的 OAuth application ID `GITLAB_CLIENT_ID` 和用逗号分隔的 container registry 域名 `GLAB_CONTAINER_REGISTRY_DOMAINS` 写进 glab 的配置；变量名就是 glab 自己读的名字。
- `npm`：[npm registry 设置脚本](../.chezmoiscripts/run_after_setup-npm-registry.sh.tmpl)把 `NPM_PRIVATE_SCOPES` 里用逗号分隔的每个 scope 指向 `private.npm.registry` 提示输入的 registry，写进 `~/.npmrc`；这个 registry 拒绝保存的 token 时，通过浏览器重新登录。从列表里删掉的 scope 仍留在 `~/.npmrc` 里，要运行 `npm config delete <scope>:registry` 才会删掉。
- `pi` 和 `typesafe`：[Pi 模型配置](../private_dot_pi/private_agent/private_models.json.tmpl)用 `mk get` 从 `pi` namespace 读取 `ANTHROPIC_API_KEY` 和 `RC_GATEWAY_API_KEY`，从 `typesafe` namespace 读取 `TYPESAFE_API_KEY`。
- `slack`：[`~/.local/bin/slackcli`](../dot_local/bin/executable_slackcli.tmpl) 挡在 Homebrew 的 `slackcli` 前面，在 `mk run --store icloud slack/SLACKCLI_TOKEN` 下运行它，所以 agent 和 ops skill 直接调用 `slackcli`，每台 Mac 共用一个 Slack user token。Slack 拒绝这个 token 时，wrapper 通过 `private.rcGateway.baseUrl` 提示输入的 gateway 上的 Slack OAuth bridge 申请新 token：在 agent 浏览器的后台标签页里批准 Slack 的授权页，把 token 写进这个条目，再把命令重跑一次。那个浏览器里只有 Slack 或 gateway 的登录要交给 agent 处理。条目不存在时 wrapper 不会申请，所以新 Mac 要先写入一个值，无效的占位值也可以，第一次运行时会换成新 token。
