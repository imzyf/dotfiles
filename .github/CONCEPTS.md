# 仓库概念

## 与上游的关系

本仓库以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础。[`upstream-sync/rules.conf`](upstream-sync/rules.conf) 按上游路径给每个文件定一种处理方式。跟随的文件整份接受上游改动，按本地怎么用分三种：`follow` 原样使用，`inherit` 由本地覆盖层引入 `upstream.*` 副本再修改，`reference` 只用来对照、由本仓库另写本地文件。`watch` 的文件不进入本仓库、上游改动只用来学习，`skip` 的文件本仓库不需要。上游没有这个路径的本地文件用 `local` 按本地路径登记；代替上游文件的本地文件由带 `>` 的规则隐含登记：`inherit` 的覆盖层一般是模板，用上游文件的路径，上游文件不是模板时再加 `.tmpl` 后缀；不能用模板的覆盖层和 `reference` 的本地文件由规则末尾的 `=` 写明。上游以后用到这些路径时，改动不会写进来。上游改动由 [`upstream-sync`](upstream-sync/) 整理成工单，逐个 commit 决定后才合并进 `main`，所以跟随的文件停在最后一次处理到的上游 commit。本仓库不运行 Renovate，`.github/dev-tools` 里的版本和 `.chezmoiexternal.toml` 里固定的 commit 也随工单从上游进来。

跟随的文件需要本地改动时，规则改为 `inherit`，用覆盖层：上游文件复制成 `.chezmoitemplates/` 下的 `upstream.*` 副本，本地模板用 `includeTemplate` 引入副本，只叠加差异。叠加的改动依赖副本里的某段内容，例如一行 `zoxide init` 或结尾的一组 include；上游改掉这段内容时，本地模板用 `fail` 让渲染报错，不让改动静默失效。哪些上游文件有 `upstream.*` 副本，以 [rules.conf](upstream-sync/rules.conf) 里带 `>` 的规则为准；`reference` 的本地文件不引入副本，`upstream-sync check` 要求 `inherit` 的覆盖层写出副本的文件名。

## 初始化

[`.chezmoiscripts`](../.chezmoiscripts/) 里的脚本文件名不带排序前缀，所以一个脚本依赖同一阶段的另一个脚本时，先检查对方的结果再写入。指定 target 的 apply 只运行其中的脚本，并按 target 路径的顺序运行，所以和输入文件一起指定的 `after` 脚本会在这些文件写入之前运行；这些文件要在前一次调用里先 apply。

`run_once` 和 `run_onchange` 脚本不重新检查已经安装的东西。要恢复手动删掉的工具，或者换卡后的新密钥，需要[重新调度对应的安装脚本](SETUP.md#重跑安装脚本)。安装脚本里的注释也会[让脚本重新调度](https://www.chezmoi.io/user-guide/use-scripts-to-perform-actions/#understand-how-scripts-work)，改 `Brewfile` 会改变安装脚本里嵌入的 hash，所以只在计划重跑时才改它们。

会打印进度或无事可做提示的外部命令，用 [`.chezmoiscripts/.lib/step.zsh`](../.chezmoiscripts/.lib/step.zsh) 里的 `step` 包装，脚本从 `$CHEZMOI_SOURCE_DIR` source 这个库。不打印内容的命令和需要交互的命令不包装，例如 `brew bundle`、会提示输入的安装程序、sudo、浏览器登录、启动 GUI 和 YubiKey 操作。修改这个库在下一次脚本运行时生效，不会重新调度任何脚本；但脚本改用 `step` 会改变脚本内容并让它重跑，所以需要用户在场的脚本，要和本来就会让它重跑的改动一起改用。

顺序约束：

- dev-tools 脚本在 `after` 阶段运行：proto 从 `~/.proto/.prototools` 解析所有版本，这个文件由 chezmoi 在同步文件时从 [`dot_proto/dot_prototools`](../dot_proto/dot_prototools) 写入，工具要求的 Node.js 版本没有配置时，proto 拒绝安装它。agent CLI 脚本也在这个阶段运行，因为 Pi 需要这个 Node。
- gpg-agent 和 keyboxd 由 launchd LaunchAgent 管理，`~/.gnupg/common.conf` 里的 `no-autostart` 阻止任何客户端隐式启动它们，因为从 sandbox 里的 agent shell 启动的 daemon 会一直留在那个 sandbox 里，访问不到 YubiKey。GPG 脚本在 `before` 阶段、Homebrew 之后 bootstrap 这些 job，因为同步加密文件需要私钥。每个 job 在登录时和之后定期检查自己的 daemon，daemon 不在或者运行的不是 Homebrew 当前链接的 keg 时就启动它：有了 `no-autostart`，没有客户端会重启被 kill 的 daemon，Homebrew 升级后旧的 daemon 也会继续运行。这个脚本是以这些 daemon 链接的 Homebrew keg 为触发条件的 `run_onchange`，所以只升级了库、GnuPG 的 keg 不变时，daemon 在下一次 apply 时重启。dirmngr 有意不管理，keyserver 操作会失败，而不是自动启动它；脚本通过 HTTPS 从卡上存的 URL 导入卡的公钥。

上游还会创建一个区分大小写的 `Code` APFS 卷，本仓库跳过了这个脚本，`~/Code` 是 home 所在卷上的普通目录。

## 软件包和工具的归属

一个工具在哪里声明，取决于它能容忍多久的更新延迟：

- Coding agent 不能容忍延迟。`claude` 和 `pi` 由 `after` 阶段的一个 `run_once` 脚本用厂商安装程序安装，不固定版本；`claude` 自己更新，`pi` 只在运行 `pi update` 时更新，所以由 unattended-upgrades job 运行它。Pi 保留托管安装，不用 Homebrew 或 npm，因为只有托管安装固定了传递依赖。`codex` 是 [`Brewfile`](../Brewfile) 里 `homebrew/cask` 官方的 CLI cask，所以同一个 job 升级它，Codex 报告的更新命令也是 `brew upgrade --cask codex`。
- 和 agent 相关的 CLI（`ctx7`、`oracle`）以及 `ops` skill 用到的服务 CLI 在 `Brewfile` 里；`oracle` 来自 `steipete/tap`，因为它没有自更新。`twg` 没有 formula，由 agent 脚本用厂商安装程序安装，由 job 升级。`brew bundle` 没有 gh extension 的条目，Claude Code 的 sandbox 也写不了 gh 的 extension 目录，所以 [`run_onchange_after_install-gh-extensions.sh`](../.chezmoiscripts/run_onchange_after_install-gh-extensions.sh) 在 apply 时安装它们，这不需要 gh 登录。
- 后台开发工具的版本固定在 `.github/dev-tools`，随上游工单更新。
- 运行时（通过 proto 管理的 `node`、`bun`、`pnpm`、`go`，以及通过 rustup 管理的 Rust）跟随各自的管理器，不固定版本，也没有等待期。`oracle` 和 `ctx7` 的 formula 拉入的 Homebrew `node`（`oracle` 还有 `pnpm`），以及本地 `Brewfile` 装的 Homebrew `go`，都排在 proto 的 shim 后面，不是运行时渠道，所以这些 CLI 用的 Node 版本本仓库不固定。
- GUI 和日常 app 是 `Brewfile` 里的 cask。本机不用 mas 安装软件，本地覆盖层去掉上游的 `mas` formula 和所有 `mas` 条目。

上游的 `Brewfile` 映射到 [`upstream.Brewfile`](../.chezmoitemplates/homebrew/upstream.Brewfile) 副本。`brew bundle` 直接读取源目录里的 [`Brewfile`](../Brewfile)，不经过 chezmoi 渲染，所以本地覆盖层用 Brewfile 本身的 Ruby 写：先执行副本，去掉本机不用的 app 和服务 CLI，例如 Resend 和 Inngest 的 CLI，再加上自己的 app 和 PHP、Composer 等开发工具。副本里没有要去掉的条目时，`brew bundle` 报错。这个覆盖层只能叫 `Brewfile`，规则用 `= Brewfile` 写明它。上游的安装脚本只嵌入本地 `Brewfile` 的 hash，副本更新时不会重跑，所以它也映射到[副本](../.chezmoitemplates/chezmoi/upstream.run_onchange_before_install-brew-packages.sh.tmpl)，本地的[安装脚本](../.chezmoiscripts/run_onchange_before_install-brew-packages.sh.tmpl)引入这个副本，再嵌入 `upstream.Brewfile` 的 hash。

Brewfile 安装脚本运行 [`brew bundle --no-upgrade`](https://docs.brew.sh/Manpage#bundle-subcommand)，formula 和 cask 的升级交给 unattended-upgrades job；App Store 的更新偏好留在本机。job 的 [LaunchAgent](../private_Library/private_LaunchAgents/com.liby.unattended-upgrades.plist.tmpl) 也会在登录或重新加载时运行，这是有意的。它的 [helper](../private_Library/private_Application%20Support/com.liby.unattended-upgrades/executable_unattended-upgrades) 有自己的可执行路径，这样登录项用 helper 的名字称呼这个 job。[注册脚本](../.chezmoiscripts/run_onchange_after_setup-unattended-upgrades.sh.tmpl)嵌入了这两个文件的 hash，任一文件变化都会重新加载 job；改 `Brewfile` 不会。helper 还运行其他工具的更新、定期清理包缓存和升级后的维护，所以这个 job 做的不只是 Homebrew 升级。helper 和 Brewfile 安装脚本都会清除 Codex cask 可执行文件的 quarantine 属性，因为批准 CLI 本身覆盖不到它的辅助程序和替换后的文件。

有自己更新器的 cask 通过 Homebrew 的 [`HOMEBREW_NO_UPGRADE_AUTO_UPDATES_CASKS`](https://docs.brew.sh/Manpage#environment) 排除在 job 之外，这个变量设在 [`dot_homebrew/brew.env`](../dot_homebrew/brew.env) 里，Homebrew 因此使用 cask 自己的 `auto_updates` 声明，本仓库不另外维护一份列表。这个文件放在 `~/.homebrew/brew.env` 时，不要设置 `XDG_CONFIG_HOME`；job 里也不要加 `--greedy`。不带 `auto_updates` 的 cask，例如 `codex`，仍由 job 升级。

一个 `run_onchange` 安装脚本先安装 proto 声明的工具，再逐个协调 [`.github/dev-tools`](dev-tools/) 里的声明，不删除机器上的其他工具；不要拆分它。Claude Code 的 Rust 插件运行 [`~/.local/bin/rust-analyzer`](../dot_local/bin/executable_rust-analyzer)，它在每个项目里都用 stable 工具链的 rust-analyzer。

每个声明都有发布时间等待期，被攻破的版本在固定下来之前，有时间被报告和撤回。安装脚本拒绝比等待期更新的 npm 和 PyPI 包。[`dot_config/uv/uv.toml`](../dot_config/uv/uv.toml) 用 `exclude-newer` 设置 PyPI 的等待期，安装脚本把同一个值渲染进自己的 `uv tool install` 命令，不依赖 uv 找到部署的文件。安装脚本用 `npm config set` 设置 npm 的等待期，写进 `~/.npmrc`：写在 `.zshenv` 的环境变量会漏掉不继承它的 npm 进程，而 `~/.npmrc` 里有 registry token，源文件不能管理整个文件。这些后台工具没人等着用，所以所有等待期共用一个值就够了。

npm 和 uv 的等待期也约束本机每个项目的依赖解析，所以 pnpm（[`config.yaml`](../private_Library/private_Preferences/pnpm/config.yaml)）、Bun（[`.bunfig.toml`](../dot_bunfig.toml)）和 Cargo（[`config.toml`](../dot_cargo/config.toml)）设了同样的等待期，每个工具自己的覆盖方式可以让单条命令使用更新的版本。npm 的 `allow-git=none` 防止没有发布时间的 git 依赖绕过等待期。

`Brewfile` 拥有 `proto` 可执行文件。proto 的[自升级命令](https://moonrepo.dev/docs/proto/commands/upgrade)会在 `$PROTO_HOME/bin` 装一份副本，在这个 PATH 上遮住 Homebrew 的版本；proto 的独立安装程序也不是后备路径。

mbx 是本机的 Cargo 构建缓存：[`dot_zshenv`](../dot_zshenv) 把它的 Cargo shim 放在 `~/.cargo/bin` 前面，项目和 agent 不需要另外的 mbx 步骤。rustup 默认保持 stable，需要 nightly 的项目固定一个带日期的 nightly，因为后台 job 每天都会推进不带日期的 nightly，让它缓存的输出失效。缓存放在 `~/Code/.mbx`，和代码 checkout 在同一个卷上，移动和 clone 都便宜；保持 Cargo 默认的 target 位置，让输出进入 [mbx 管理的 target 生命周期](https://mr-boxington.jdx.dev/managed-targets)。在已有机器上移动[缓存目录](https://mr-boxington.jdx.dev/configuration)要显式迁移，否则旧缓存会落在回收范围之外。怀疑构建输出有问题时，在新的 target 目录里用 `MBX_VERIFY=1` 运行 [mbx 校验](https://mr-boxington.jdx.dev/troubleshooting)，让 Cargo 真的编译要检查的单元。

上游的 `.chezmoiexternal.toml` 把 zsh 插件和 rime-ice 的压缩包固定在指定 commit，[Rex 插件](#rex-集成)的 Git 仓库则跟踪 `main`，不固定版本。上游用 Squirrel 运行 rime-ice，本机用微信输入法，所以 Rime 的配置和部署脚本按 `skip` 处理。`.chezmoiexternal.toml` 映射到 [`upstream.chezmoiexternal.toml`](../.chezmoitemplates/chezmoi/upstream.chezmoiexternal.toml) 副本，本地 [`.chezmoiexternal.toml.tmpl`](../.chezmoiexternal.toml.tmpl) 解析副本，删掉 `Library/Rime` 条目后输出其余的 external，副本里没有这个条目时用 `fail` 报错。

## 仓库校验

本仓库不运行 CI，也不带测试，上游的测试和 workflow 都不进入本仓库。本地改动在提交前用限定目标的 `chezmoi diff` 检查渲染结果。上游改动在工单里由 `upstream-sync affected` 渲染新旧两个版本，列出部署结果有变化的文件和脚本，任一版本渲染失败就报错。

## 配置归属

Codex、Claude Code 和其他应用会把运行时状态写进自己的配置，所以 [`modify_` 源文件](https://www.chezmoi.io/reference/target-types/#modify-file)只管理选定的字段，保留其余内容。归属根据应用里谁写这些字段来定，不看文件的形状。源文件完全拥有的子树整个替换，这样删掉的字段会消失；共享子树里应用自己的字段，通过覆盖或显式例外保留。覆盖会保留没声明的字段，所以删掉一个声明，不会清除它已经生效的值。

废弃的路径和字段用显式清理处理，不用 [chezmoi 的删除列表](https://www.chezmoi.io/reference/special-files/chezmoiremove/)，这样源文件不记录过去的删除。更新已有机器时，要检查废弃的文件和字段，`chezmoi status` 为空也不会显示它们。

JSON 和 TOML modifier 在解析后的值已经一致时原样输出输入，所以应用自己的格式和片段的 key 顺序都不算漂移。嵌在脚本里的片段，例如 [`codex/requirements.toml`](../.chezmoitemplates/codex/requirements.toml)，是脚本触发 hash 的一部分，改顺序会让脚本重跑。

源文件管理可移植、长期的偏好，包括操作习惯，前提是它们应该在多台机器间保持一致。和默认值相同的便利设置不写出来，除非显式值用来守住仓库边界，或者抵消观察到的回写漂移。生成的运行时状态、机器特定的路径和在别处同步的设置，留给它们自己的系统。

[macOS 设置脚本](../.chezmoiscripts/run_onchange_after_setup-macos-defaults.sh.tmpl)管理 Apple 自带的界面和电源偏好。它是覆盖层：去掉上游的一周从周一开始、输入法标记、第三方输入法列表、三指手势、Dock 的自动隐藏、app 列表和左下触发角、部分系统快捷键，再写入本机的区域、文件扩展名、功能键、触控板轻点、Dock 的最小化效果、图标跳动和图标大小、右上触发角、`.DS_Store`、Finder 的路径栏和状态栏、模拟表盘的菜单栏时钟；继承和去掉了哪些设置，列在脚本开头的注释里。首选语言用整个数组写入，手动添加的语言在重跑后不会保留；语言、区域和外观在下次登录时生效，不在当前会话生效。[app 设置脚本](../.chezmoiscripts/run_onchange_after_setup-apps.sh.tmpl)管理用 `defaults` 写入的第三方偏好，并通过 System Events 注册登录项，System Events 写的是登录项数据库，不是某个偏好域。它是覆盖层：去掉本机没装的 Bob、Input Source Pro 和 Xnip，以及 Itsycal 的一周从周一开始，再写入本机 Itsycal 的日程天数、时钟格式、图标里的月份、尺寸和主题；继承和去掉了哪些设置，列在脚本开头的注释里。

[Finder 工具栏脚本](../.chezmoiscripts/run_onchange_after_setup-finder-toolbar.sh.tmpl)在 `~/Applications` 里构建 `Open in VS Code.app` 和 `Open in Rex.app`，并管理 Finder 工具栏的按钮列表。Finder 工具栏只能放 app，所以每个按钮都是一个 AppleScript 小程序，向 Finder 取要打开的路径，再交给 `open`：`Open in VS Code` 用 VS Code 打开选中的文件和文件夹，没有选中时打开最前面窗口的目录；`Open in Rex` 取第一个选中的文件夹，或者第一个选中的文件所在的目录，没有选中时取最前面窗口的目录，Rex 在 app 当前显示的 session 里以这个目录新开一个 tab。第一次点击某个按钮时，macOS 会询问是否允许它控制 Finder。脚本整个替换 `com.apple.finder` 里 `NSToolbar Configuration Browser` 的 `TB Item Identifiers` 和 `TB Item Plists`，工具栏的其他设置留给 Finder，所以在 Finder 里手动调整的按钮，下次脚本运行时会被覆盖。VS Code 由 `Brewfile` 安装，Rex 是手动安装的，所以 Rex 的按钮只在渲染时已经装了 Rex 才会生成；装好 Rex 后的下一次 apply，脚本内容变化，会重新运行。

[通知脚本](../.chezmoiscripts/run_after_setup-macos-notifications.py)管理 usernoted 存储里选定的各 app 偏好。这个存储还保存通知注册数据，放在一个 group container 里，macOS 只允许宿主 app 有完全磁盘访问权限的终端打开它；没有这个权限时，apply 会在这一步停下。脚本在两次 apply 之间保留待重启 usernoted 的标记，因为存储里的值一致不能证明 usernoted 已经用上了它们。flags 的位布局是 macOS 私有的，把新的大版本加进脚本支持的列表之前，要先对照系统设置重新核对。改写选定字段要写回整个 `apps` 数组，所以读和写之间改动的注册或偏好可能被覆盖，即使那个 app 不在策略里；这个风险是接受的。重启 usernoted 可能清掉正在显示的横幅。

### Shell 启动

[zsh 在不同时机加载不同的启动文件](https://zsh.sourceforge.io/Doc/Release/Files.html#Startup_002fShutdown-Files)。agent 和 chezmoi 脚本需要的环境变量，以及必须排在 Homebrew 前面的工具链目录，放在 [`~/.zshenv`](../dot_zshenv)，不依赖交互式启动和 agent 的 shell 快照。[`~/.zprofile`](../dot_zprofile) 为登录 shell 设置 Homebrew 和 OrbStack，并在 macOS 的 `path_helper` 之后恢复工具链的优先级；[`~/.zshrc`](../dot_zshrc.tmpl) 放交互式设置。

Claude Code 的 Bash 工具和 Pi 运行 Homebrew 的 bash，分别由 [`CLAUDE_CODE_SHELL`](../.chezmoitemplates/claude/settings.json) 和 [`shellPath`](../.chezmoitemplates/pi/settings.json) 选定，因为模型写的是 bash，而在 zsh 下，不匹配的 glob、`=` 展开和不拆分的变量曾让其中一些命令悄悄出错。Codex 没有 shell 设置，用登录 zsh。这些 bash 进程从启动 agent 的 zsh 继承 PATH 和环境变量，不读任何 zsh 启动文件；launchd helper 两者都不继承，自己设置环境。proto 的 shim 目录要留在 `~/.zshenv` 设置的 PATH 里：`proto activate` 只在 zsh 的提示符和切换目录的 hook 里更新 PATH，agent 继承激活后的 PATH 以后，换了目录仍沿用启动它的那个项目的工具版本。

`~/.zshenv` 原样跟随上游，不设置 XDG 目录变量。Homebrew 在设置了 `XDG_CONFIG_HOME` 时从 `~/.config/homebrew` 读 `brew.env` 和 `trust.json`，没设置时从 `~/.homebrew` 读；launchd job 不读 zsh 文件，所以在 `~/.zshenv` 设置它，会让终端和后台 job 各用一份配置和信任名单。按 XDG 规范处理的工具在变量没设置时本来就用 `~/.config`、`~/.local/share`、`~/.local/state` 和 `~/.cache`。`~/.zshrc` 是覆盖层，它让 zoxide 用 `cd` 代替上游默认的 `z`，在上游内容之后定义本地 alias，覆盖或删除同名的上游 alias。最后它 source `~/.zsh/lib/*.zsh`，这些本地函数、alias 和补全只在本仓库里。

### Codex 配置

[`.chezmoitemplates/codex/config.toml`](../.chezmoitemplates/codex/config.toml) 声明 [Codex 用户配置](https://developers.openai.com/codex/config-reference/)里由源文件拥有的部分。[modifier](../dot_codex/modify_private_config.toml) 整个替换 `plugins`、`permissions.development` 和源文件声明的每个 `mcp_servers` 表，其余部分做深度覆盖。替换 server 表能去掉过时的传输字段，这些字段可能让 Codex 拒绝整份配置；这些表里只保留 Desktop 生成的 `node_repl.env` 和 `node_repl.env_vars`。Desktop 之后还可能改写它的运行时表，apply 挡不住这些回写。从源文件删掉整个 server 时，仍要显式清理目标。设置了 `default_permissions` 时，每次 apply 都会删除 `sandbox_mode` 和 `sandbox_workspace_write`，这两个旧选项可能覆盖 profile。

app 是否启用由模板决定：`apps._default.enabled` 设为 `false`，只列出启用的 app。上游只启用 Linear，本地覆盖层去掉了它，所以本机所有 app 都关闭。apply 时 modifier 删掉未列出 app 的本地 `enabled` 覆盖，保留它们的权限和工具设置。`model` 和 `model_reasoning_effort` 不写进源文件，这样本地的选择在 apply 后仍然保留。不要声明旧的独立 `mcp_servers.computer-use`：它可能覆盖同名插件的注册，并和 [Desktop 拥有的运行时状态](https://github.com/openai/codex/issues/24387#issuecomment-4531286877)冲突。内置的 `computer-use` 和 `unified-computer-use` 插件保持启用，后者提供 Desktop 的 `cua_repl` 浏览器和电脑操作运行时；`code-review` 保持禁用，因为它在 `gh` 和 `review` skill 之外又加了一条在 GitHub 上评论和合并 PR 的路径。

Desktop 把已注册的偏好存在 `[desktop]` 下，迁移后删除它们的旧副本，所以已注册的偏好在 `config.toml` 里管理。上游还用 modifier 把一个片段里没有注册设置的 persisted atom 覆盖到 `~/.codex/.codex-global-state.json` 上；本仓库跳过这个片段和 modifier，整份文件归 Desktop。Desktop 会把一部分 persisted atom 移到按账号区分的 `electron-owner-atoms:<hash>` 下，key 里的 hash 由账号 ID 算出，模板写不到那里。片段声明了被移走的 atom 时，每次 apply 都会把它们写回旧位置，`chezmoi diff` 一直显示这个文件有差异，Desktop 迁移时还会用写回的值覆盖保存的选择（[liby/dotfiles#67](https://github.com/liby/dotfiles/issues/67)）。

`approval_policy = "on-request"`、`approvals_reviewer = "auto_review"` 和唯一的自定义 profile `default_permissions = "development"` 要一起保留。[`.chezmoitemplates/codex/requirements.toml`](../.chezmoitemplates/codex/requirements.toml) 约束这组值，因为 Desktop 用保存的 agent 模式而不是 `config.toml` 生成新任务的审批策略和审核者（[#33552](https://github.com/openai/codex/issues/33552)）：不加约束时，保存的 `auto` 模式得到 `on-request` / `user`，`full-access` 得到 `never` / `user`。这个约束去掉了内置模式，包括 Full Access。修改这个文件后重启 Desktop，目前没有复现显示 Desktop 会热加载它。这个文件还注册 `~/.codex/managed-hooks` 里的 hook，其中 [`guard-bash`](../dot_codex/managed-hooks/executable_guard-bash) 是唯一的 `PreToolUse` Bash hook，把每个事件交给 [agent guard](#agent-guard)。[Codex requirements 脚本](../.chezmoiscripts/run_onchange_after_setup-codex-requirements.sh.tmpl)把它装成 root 所有的 `/etc/codex/requirements.toml`，需要 sudo，所以在交互式终端里 apply。

`development` 文件系统 profile 独立存在，它的注释说明了写入列表的理由，以及为什么不拒绝任何读取：共享的禁读路径交给 [agent guard](#agent-guard)。其他写入，例如另一个 checkout 里 linked worktree 的共享 Git 目录，要经过批准的提权，在 sandbox 外运行命令。每个 workspace 根目录下精确列出的只读 `.git/config` 和 `.git/hooks`，和 Claude Code、Pi 拒绝写入的一致，但静态条目跟不到 linked worktree 的共享 Git 目录，所以在 profile 让它可写的地方，这个目录不受保护。profile 不复制各工具的缓存列表，也不放行宽泛的命令。文件系统权限不等于授权：凭据和环境文件什么时候可以改，由 [`local.md`](../.chezmoitemplates/agents/local.md) 的 Protected Inputs 决定，文件系统权限也不授权远程 Git 操作或涉及密钥的 chezmoi 操作。

[`sandbox/excluded-commands.json`](../.chezmoitemplates/sandbox/excluded-commands.json) 为 Codex 渲染 `prefix_rule` 的 `allow` 条目，为 Pi 渲染 `excludedCommands`。匹配的命令在 sandbox 外执行，不经过提权审核或 auto review；只有 sandbox 会破坏日常操作、且这个前缀覆盖的所有操作都适合不经审核运行时，才加入这份清单。`pgrep` 和指定的 Surge 诊断需要看到 sandbox 外的进程。`ps` 可能输出其他进程的环境变量，故不加入；Surge 的状态修改、配置档导出和 HTTP 探测也不加入。Claude Code 的 `sandbox.excludedCommands` 仍受它自己的权限规则和分类器约束，所以不共用这份清单。

[Browser modifier](../dot_codex/browser/modify_config.toml) 把[它的模板](../.chezmoitemplates/codex/browser/config.toml)覆盖到 Desktop 在那里写入的 full-CDP 和上传允许列表上，有意给予无需确认的 full-CDP 控制，让 agent 的运行不需要有人在键盘前。保留 `~/.codex/plugins/cache/openai-bundled/browser` 作为唯一额外的只读路径，让可信 worker 能加载 Desktop 的 Browser 服务：没有它，Chrome 无法通过可信 RPC 的路径校验（[openai/codex#40254](https://github.com/openai/codex/issues/40254)），而 chezmoi 的 `private_`、`readonly_` 源文件和 `chmod` 都不能建立可信的权限根。只有在删除源文件规则、apply、完全重启 Desktop、确认实际权限表里已经没有这条规则，并且新任务第一次初始化 Chrome 就成功、之前没有尝试或重试之后，才删除这个例外。

`features.network_proxy = true` 对 sandbox 里的命令执行 profile 的域名和 Unix socket 规则。Claude Code、Codex 和 [Pi 的命令 sandbox](#pi-配置) 从 [`sandbox/allowed-domains.json`](../.chezmoitemplates/sandbox/allowed-domains.json) 和 [`sandbox/allowed-unix-sockets.json`](../.chezmoitemplates/sandbox/allowed-unix-sockets.json) 渲染共享的域名和 socket；Claude Code 和 Pi 还渲染那里的其他列表。共享域名列表里由 `tailnetDomain` 渲染的条目在本机是 `*.tailnet.invalid`，`invalid` 是保留的顶级域名，永远解析不到。`allow_local_binding` 让命令能监听和访问 loopback，开发服务器和浏览器 SSO 回调需要这一点。它也关掉了代理的私有地址检查：解析到私有地址的允许列表内主机名会被放行，云 metadata 端点这类不在列表里的私有或链路本地地址只因不在允许列表而被拒绝；Codex 把私有网段放进 `NO_PROXY`，所以直接连局域网地址会在 OS sandbox 里表现为连接错误，而不是策略拒绝。Web search、MCP、Browser 和 Computer Use 有各自的网络控制。修改代理功能后重启 Desktop。

代理在命令第一次被拒绝的请求时结束整个命令，并报告 `Network access to "<host>" was blocked: <reason>`；Claude Code 的 sandbox 只在 `<sandbox_violations>` 里列出拒绝，命令继续运行。所以 Claude Code 在命令正常工作之外报告的主机，在 Codex 下也会让这个命令失败。工具自己的遥测、更新检查或平台探测，用它的开关在 [`dot_zshenv`](../dot_zshenv) 里关掉，从终端启动的每个 agent 都继承这个文件的设置。只有没有这种开关的请求，才按[准入规则](../.claude/rules/claude-code-settings.md#sandbox)考虑加进共享允许列表；一个主机因为别的请求被允许后，它的开关仍然保持设置。

`cli_auth_credentials_store` 和 `mcp_oauth_credentials_store` 都明确设为 `keyring`，因为 `auto` 可能退回到明文文件。在另一台机器上启用前，先用不泄露凭据的状态检查确认这个存储里已有登录；agent 不迁移、不改写、不删除真实的凭据存储。

`features.daemon_auto_start = false` 让每个 TUI 运行自己内嵌的 app server：共享 daemon 用启动它的那个终端的环境，运行所有连接上的 session 的 hook 和工具命令，所以 [Rex hook](#rex-集成) 会报告错误的 pane 或者不报告，工具命令里的 `REX_*` 指向别的 pane（[openai/codex#48500](https://github.com/openai/codex/issues/48500)）。已经在运行的 daemon，TUI 仍会连上它，停掉它会让连着的 TUI 离线。要停掉它，等它的 session 都不在工作，退出每个连着的 TUI 并记下它打印的 `codex resume <id>`，运行 `codex app-server daemon stop`，再在原来的 pane 里 resume 每个 session。`codex queue` 不需要 daemon，仍能发到忙碌的内嵌 session。

`features.omit_skill_descriptions = false` 把每个 skill 的 description 放回模型看到的 skill 列表。Codex 默认只列名字和路径，模型就看不出什么时候该用哪个 skill，比如 Rexume 要和 Rex 的 skill 一起加载。列表超出预算时，Codex 会缩短所有描述，不给提示。

### GitLab CLI 配置

[`dot_zshenv`](../dot_zshenv) 把 `GLAB_CONFIG_DIR` 指向 `~/.config/glab-cli`，不用 macOS 默认的 `~/Library/Application Support`，后者保持不可写。`~/.config/glab-cli` 登记在[凭据目录列表](../.chezmoitemplates/sandbox/credential-directories.json)里并标记 `allowWrite`，所以 sandbox 里的命令能写它，agent guard 拒绝 agent 读取它。glab 把登录状态写进这个目录的 `config.yml`，所以 [config modifier](../dot_config/private_glab-cli/modify_private_config.yml) 每次 apply 只设置[模板](../.chezmoitemplates/glab/config.yml)里的顶层偏好，其余内容留给 glab。[glab 设置脚本](../.chezmoiscripts/run_onchange_after_setup-glab.sh.tmpl)用 `glab config set` 从 Maskey 复制私有 GitLab 的 OAuth application ID 和 container registry 域名，只在 glab 从没登录过那个 host 时运行网页登录，并用 `glab auth configure-docker` 把 glab 登记为这些域名的 Docker credential helper。ID 或域名列表改变后，要[重新调度](SETUP.md#重跑安装脚本)这个脚本才会写进 glab；从列表里删掉的域名，Docker 仍保留它的 helper 条目。

网页登录把 token 明文存进 `config.yml`，不用 Keychain。glab 每次刷新都要保存新 token，保存不了就拒绝刷新，而 Codex 的 sandbox 拒绝 Keychain 写入需要的共享内存写，用 Keychain 时 Codex 下的每次刷新都要批准提权。Keychain 本来也限制不了 agent 通过 glab 能做的事；明文放弃的只是文件副本（例如备份）的保护。每次刷新都会让旧 token 失效，所以副本只在下次刷新前有用，除非偷到副本的人先刷新并保住 session，这时 glab 的下次刷新会报 `invalid_grant`。重新登录用设置脚本里的登录命令；`glab auth status` 提示的 `glab auth login` 会把 token 放回 Keychain。

### Claude Code 配置

Claude Code 设置、sandbox 和集成的决定写在 [`.claude/rules/claude-code-settings.md`](../.claude/rules/claude-code-settings.md)，只在编辑 Claude 相关源文件时加载。它是本仓库按本地配置完整重写的中文版；上游的同名文件跟随到 [`upstream.claude-code-settings.md`](../.chezmoitemplates/claude/upstream.claude-code-settings.md)，放在 Claude Code 不读取的目录里，上游改了它时，把改动移植到本地版本。

`~/.claude/settings.json` 由 [modifier](../dot_claude/modify_private_settings.json) 合并[设置片段](../.chezmoitemplates/claude/settings.json)，片段是覆盖层，本地改动叠加在这里。

`disableDeepLinkRegistration`、`DISABLE_TELEMETRY` 和 `DISABLE_ERROR_REPORTING` 放在 managed settings 里，由 [sudo 脚本](../.chezmoiscripts/run_onchange_after_setup-claude-managed-settings.sh.tmpl)装成 root 所有的 `/Library/Application Support/ClaudeCode/managed-settings.json`。用 `--setting-sources` 跳过用户设置的 session 也会读这个文件。任何 managed settings 文件都会让 Claude Code 把内置的 `cc-plugin-sec-default` 插件放在最外层，所以片段把 `prependPlugins` 设为空列表。

`~/.claude.json` 存放账号状态，[modifier](../modify_private_dot_claude.json) 只管理选定的字段，并按 0600 部署。

### Pi 配置

`~/.pi/agent/models.json` 和 `keybindings.json` 整份管理，那里的 `settings.json` 和 `mcp.json` 只管理一部分。[MCP modifier](../private_dot_pi/private_agent/modify_private_mcp.json) 替换[共享 MCP 片段](../.chezmoitemplates/mcp/servers.json)声明的每个 server，保留用 `pi mcp add` 添加的 server，所以 apply 也会撤销 `/mcp` 对已声明 server 保存的暴露或启用改动。[设置 modifier](../private_dot_pi/private_agent/modify_private_settings.json) 替换[设置片段](../.chezmoitemplates/pi/settings.json)声明的每个顶层 key，包括整个 `modelThinkingLevels`，所以 apply 有意覆盖在 UI 里保存的启动默认值和各模型默认值，让多台设备保持一致。临时的 `/model` 和 `/thinking` 选择仍然可用。apply 设置后，先 `/reload`，再用 `/model` 重新选模型，thinking 默认值才生效；resume 一个 session 可能恢复它记录的模型和级别。

`defaultProjectTrust = "always"` 有意让每个目录都加载项目本地的设置、资源、包和扩展，不弹信任提示。`tuiMode = "fullscreen"` 让输入框固定不动，对话单独滚动，鼠标选中由 Pi 自己处理。Pi 只在 SSH 或 Mosh session 里通过 OSC 52 把复制的内容发给正在显示它的终端，所以 [`dot_zshenv`](../dot_zshenv) 为从另一台 Mac 查看的 pane 设置 `PI_CLIPBOARD_OSC52=1`。`fullscreenCopyOnSelect = false` 让选中文字时不覆盖剪贴板，[`keybindings.json`](../private_dot_pi/private_agent/private_keybindings.json) 给 Pi 的复制加上 Cmd+C。Rex 自己没有选中内容时，Rex 的[引用 action](https://github.com/Entwining/rex-plugins/blob/main/quote_selection.lua) 在 fullscreen Pi 里按 Alt+Shift+Q，再由 Pi 扩展包把 Pi 的选中内容引用进输入框。设置开启了 Pi 内置的 codemode，用于分类器工作；TypeSafe provider 条目只覆盖认证，保留 Pi 内置的分类器目录和 System One 协议适配器。

[`enabledModels`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/settings.md#model-and-thinking) 只允许 `rc-gateway/**` 和 `modelOverrides` 里的 `anthropic` 模型，不开放整个内置目录；[共享的模型覆盖](../.chezmoitemplates/pi/model-overrides.json)同时提供这些覆盖和 `anthropic/` 条目。改了范围后要开新 session（`/new` 或新的 `pi` 进程），`/reload` 不会让它生效。gateway 的模式要保留 `**`，因为它的模型 ID 里有斜杠。

`rc-gateway` 的 [`thinkingLevelMap`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/models-configuration.md) 从 [models.dev 目录](https://models.dev/api.json)里 `vercel` 下同 ID 的条目推出：这条路由前面是 Vercel AI Gateway，它的[推理映射](https://vercel.com/docs/ai-gateway/models-and-providers/reasoning#how-reasoning-is-mapped)意味着请求成功不能证明要求的 effort 被执行了。每个列出的 `effort` 映射到同名的 Pi 级别，`none` 映射到 `off`，不支持的级别按 Pi 对这个映射的定义编码；不要给级别起别名，偏好的默认值放在 `settings.json`。

[`private_models.json.tmpl`](../private_dot_pi/private_agent/private_models.json.tmpl) 和共享模型覆盖里的 `contextWindow` 是本仓库在路由接受范围内的工作预算，默认 400000，让 session 在长上下文质量下降之前压缩。改它时，按 [Pi 的压缩规则](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/compaction.md)让它远大于 `compaction.reserveTokens`，或者给这个模型加一条 `compaction.modelOverrides["provider/modelId"]`。`maxTokens` 取工作窗口、模型厂商文档写明的确切输出上限（没写时用工作窗口）和路由执行的上限三者中最小的一个。gateway 给每个模型固定一个上游 provider，而它的 `/models` 目录透传 Vercel 模型级别的条目，其中的上限和描述可能属于别的 provider，所以路由的上限和每个模型的 `cost` 都取 Vercel 按模型列出的 endpoints 里那个固定 provider 的一行，不能只看宣称的上限。`cost` 是那一行的基础定价，换算成每百万 token 的美元价格，那一行没列出的价格写 0；Pi 把缺少的 `cost` 当作 0，footer 就不显示 session 花费，footer 里的总额是按这些价格算出的估计，不是账单。用 `pi --list-models rc-gateway` 检查渲染出的窗口和上限，推理映射另外验证。

[Pi 扩展包](https://github.com/Entwining/pi-extensions)负责它的扩展的测试和发布；[提醒扩展](#共享-agent-指令)留在本仓库，因为它渲染共享的提醒文本。[`run_onchange_after_install-pi-extensions.sh`](../.chezmoiscripts/run_onchange_after_install-pi-extensions.sh) 在 CLI 安装之后安装这个 Git 包，包的注册交给 Pi，保留其他包和它们的资源过滤。

命令 sandbox 让 `bash` 工具和 `!` 命令在 [sandbox 策略](../private_dot_pi/private_agent/extensions/sandbox.json.tmpl)下运行，策略文件不存在时拒绝运行这些命令。策略不允许的工作，例如 apply chezmoi、Homebrew 或 launchd 服务，由 auto review 或用户批准那条命令后运行；print 和 JSON 模式没有对话框，会拒绝这类操作。`!` 命令没有这种批准，要在用 `--no-sandbox` 启动的 session 里运行。[共享清单](#codex-配置)里的命令只有以单条命令和普通字面参数调用时才匹配 sandbox 例外；早于 v0.0.14 的 Pi 扩展会忽略这个字段。从另一个 agent 的 sandbox shell 里启动的 Pi 会拒绝运行命令，因为 Seatbelt 不能嵌套。

`httpIdleTimeoutMs` 设为 600000，因为 gateway 的 Gemini 模型在第一个 token 之前不发响应头，这可能超过 5 分钟，Pi 默认的 300000 会结束这些请求；gateway 自己也等这么久。

`shellCommandPrefix` 为 `bash` 工具和 `!` 命令导出 `GIT_EDITOR=true`，和 Claude Code 对自己 shell 的做法一样。这些命令没有终端，也没有默认超时，打开编辑器的 Git 命令，例如 `tag.gpgsign` 下不带 `-m` 的 `git tag`，会一直等到有人结束它；加上前缀后，它会立刻失败或使用 Git 的默认说明。

Pi 的 `npmCommand` 对整个 `@earendil-works/*` scope 免除 npm 的[发布时间等待期](https://docs.npmjs.com/cli/v11/using-npm/config/#min-release-age-exclude)，因为 Pi 固定同一次发布里的兄弟包，它们必须一起更新；第三方包仍受等待期约束。扩展包用同样的等待期和豁免检查自己的开发依赖，因为安装 Git 包时也会解析它们。

`~/.pi/agent` 下的凭据、session、已安装的包和记录的信任决定都归运行时，所以这个目录绝不能整个纳入管理。两个托管的源目录保持 `private_`，以保留 0700 权限。

### Oracle 配置

[config modifier](../private_dot_oracle/modify_private_config.json) 把[模板](../.chezmoitemplates/oracle/config.json)里的 key 覆盖到 `~/.oracle/config.json` 上，其余 key 由各台机器自己维护；`browser.chatgptUrl` 留在本机，因为本仓库是公开的。模板让手动运行的 Oracle 使用和 [oracle skill](../dot_agents/skills/oracle/SKILL.md) 一样的 attach 和模型选择方式，用 `browser.remoteChrome` 连接 [agent 浏览器](#agent-浏览器)，并让浏览器留在后台、关掉通知，因为启动运行的 agent 会等待结果。

## Rex 集成

### 设置和配置归属

打开 Rex app 后，在普通的 Rex pane 里、sandbox 外运行一次 [`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl)：它安装 Rex 的 skill，再运行 [Rexume 的安装程序](https://github.com/Entwining/rexume)，安装程序写入 `~/Library/LaunchAgents`，它的 daemon 沿用这个 shell 的 PATH 找到 `codex` 来发通知。`setup-rex` 是覆盖层，去掉了上游找出本地 Rex app 并导入固定主题的那段，Rex 使用默认主题。

[偏好脚本](../.chezmoiscripts/run_onchange_after_setup-rex.sh.tmpl)写入可移植的 Rex 设置，重新打开 app 后生效，server 和它运行的程序保持不动。它也是覆盖层：去掉上游的终端字体、回退字体、pane 密度、新 session 的起始目录、不活动 pane 的背景透明度、提示音、Dock 角标、行高和几项复制与选区效果，让它们保持 Rex 的默认值，再写入本机的字号。其中 `Workspace.experiments.*` 是实验功能，需要开启开发者模式。[Lua 配置](../dot_config/rex/init.lua)把按键绑定到 [Rex Plugins](https://github.com/Entwining/rex-plugins) 里的 action，[external](../.chezmoiexternal.toml.tmpl) 把这个仓库 clone 到 `~/.config/rex/rex-plugins`，超过一天后的第一次 apply 时拉取；插件的改动在那个仓库里做，`chezmoi apply -R` 立刻拉取。每次 apply 最后都运行[重新加载脚本](../.chezmoiscripts/run_after_reload-rex-config.sh)，改动不用重启 server 就生效。Remote Control 保持开启，setup 和 agent 的操作才能工作；它不会让访问范围超出 server 本来就能执行的命令。主题和 session 状态归 app。

`Cmd+W` 和 `Option+Cmd+W` 关闭 pane 或 tab 前，先做[前台进程确认](https://github.com/Entwining/rex-plugins/blob/main/confirm_close.lua)，不向 Rex 报告活动的程序也会被问到。原生的关闭按钮和菜单用 Rex 按活动判断的确认，可能不问就关掉这类程序。action 在按键那台 Mac 的 server 上运行，所以关闭另一台 Mac 上的 pane 时，按的是按键那台 Mac 的配置。

### Agent 集成

Rexume 自带的 `rexume` skill 是安装程序写入的 stub，通过 `rexume skill show` 输出已安装版本的指南，所以和[其他工具自带的 skill](#skill-管理)一样不放进源文件；这套环境对被启动 agent 的约束写在[共享 agent 指令](#共享-agent-指令)里。

源文件拥有 [Claude 设置片段](../.chezmoitemplates/claude/settings.json)里 Rex 的 `SessionStart`、`UserPromptSubmit` 条目和 Rexume 的 hook 条目，以及整个 [Codex hooks 文件](../dot_codex/hooks.json)。Rex 的 `UserPromptSubmit` 在每次提交提示时报告当前用的是哪个 Rex app。命令要保持原样，`rex skill setup` 和 `rexume install` 才能认出它们并保持不变。新机器上要在 Codex 里通过 `/hooks` 信任这些 hook；同一事件里 Rexume 的条目要排在 Rex 的后面，插在已信任的条目前面会让 Codex 再问一次。apply 会整个替换 `enabledPlugins` 和 `extraKnownMarketplaces`，所以源文件也声明了 `rexume@rexume` 插件和 `rexume` 目录 marketplace，安装程序因此跳过注册；插件文件、Pi 扩展和 LaunchAgent 仍归安装程序。

server 重启后，Claude Code、Codex 和 OpenCode 的对话只由 Rexume 恢复：[Lua 配置](../dot_config/rex/init.lua)关掉了 Rex 对它们的内置恢复规则，所以 Rexume 的 daemon 没有运行时，或者 OpenCode 没有它的插件时，这类 pane 恢复成一个 shell。重新打开 Rex 的 claude 规则，还需要 `claude` launcher 把解析出的路由写进原生参数，因为 launcher 会消耗路由参数，而 Rex 只重放记录下来的参数，Rex 重新运行时会用保存的模式。

Rex 的 Integrations 设置管理它安装的 skill，但其中的开关也会修改 hook，下一次 apply 会把 hook 恢复。**Let agents name sessions** 保持关闭：它的请求会发给 session 里启动的每个 agent，包括其他 agent 在里面启动的辅助 agent，每个 agent 都会给整个共享的 session 改名；Rexume 的 skill 改为让协调这个 session 的 agent 直接命名，不等请求。偏好脚本、`setup-rex` 和两处源文件的 hook 条目都写着这个选择，要打开它就要一起改。关掉 **Integrate with available agents** 会让恢复后的 hook 没有对应的 skill；要保持关闭，也要一起改两处源文件的 hook 条目。

hook 报告的是运行它的进程继承的 `REX_*`，而 `rex whoami` 接受任何还存在的 pane，所以这些变量必须来自 agent 自己的 pane。因此 [Codex 配置](#codex-配置)让 Codex 的 TUI 不用共享的 app-server daemon。从 pane 启动的 app 也会保留 pane 的 `REX_*`，并传给它启动的终端和 agent，所以 [`~/.local/bin/open`](../dot_local/bin/executable_open) 从 pane 启动 app 时，用从 Dock 启动时的环境。

### hook 检查

每次 apply 都会把源文件里 Rex 的 hook 条目写回去，而这些条目的命令会丢掉 Rex 的报错，所以新版 Rex 不再接受某个条目时，agent 会在没有任何报错的情况下失去 Rex 的上下文。因此 [hook 检查](../.chezmoiscripts/run_after_check-rex-hooks.sh)对每个检测到的 agent，在 `rex skill status` 报告的 hook 状态既不是 current 也不是 unsupported 时发出警告。处理警告前，先确认正在运行的 server 不比 app 旧：PATH 上的 `rex` 属于这个 server，app 更新不会替换它，旧的 server 会把为新版 Rex 写的条目报告为过时。先保存进行中的工作，再通过 Rex 的 server 设置更新它，因为重启会关闭所有 session。

遇到 hook 的警告，先把 HOME 设成一个空的临时目录，运行 `rex skill setup --session-naming=false`，看它生成的条目。如果条目和源文件不同，Claude 设置片段里的 hook 和 Codex 的 hooks 文件都跟随上游，不能手改，要等上游更新后由同步工单带进来。如果条目已经和源文件相同，说明 Rex 是在拿 hook 和一个比源文件参数旧的已安装 skill stub 比较；在 Rex pane 里、sandbox 外运行一次同样的命令，它会更新 stub，hook 保持不变。

## Agent guard

[agent-guard 包](https://github.com/Entwining/agent-guard)由 [`Brewfile`](../Brewfile) 从 `Entwining/tap` 安装，负责 guard 的规则、解析器和测试。[Claude Code 设置](../.chezmoitemplates/claude/settings.json)、[Codex requirements](../.chezmoitemplates/codex/requirements.toml) 下的 [`guard-bash`](../dot_codex/managed-hooks/executable_guard-bash)，以及 [Pi 扩展包](https://github.com/Entwining/pi-extensions#extensions)里的适配器，都运行它的 Homebrew 二进制。

guard 把自己的失败，包括超过内部时限，报告为 exit 2，各运行时都把它当作阻止。guard 启动不了或 hook 超时，由运行时决定：Pi 扩展对干净通过以外的任何结果都阻止；Claude Code 和 Codex 的 hook 把 `onFailure` 设为 `"block"`，否则这两个运行时会执行调用，Codex 从 0.173.0 起读取这个设置。`guard-bash` 仍然自己阻止缺失的二进制，这样拒绝原因里能写出安装命令；它的 hook 超时也必须大于 guard 的时限。

command sandbox 和 guard 防止 agent 因失误或听从读到的内容里植入的指令而损坏机器或泄露凭据，挡不住有意绕过它们的 agent；那需要单独的账号或机器，而这套环境放弃了这一点，因为 agent 要用用户自己已登录的 CLI、工具链和 checkout。guard 不认识的凭据目录在 [`sandbox/credential-directories.json`](../.chezmoitemplates/sandbox/credential-directories.json) 里登记一次，它生成 guard 的声明，guard 因此拒绝 agent 读取这些目录。标记 `allowWrite` 的条目属于要在那里刷新登录的 CLI，这些目录同时对 sandbox 里的命令可写，轮换后的 token 才能存回去。声明所在的 `~/.config/agent-guard` 不能出现在任何 sandbox 写入路径里，否则 sandbox 里运行的代码能改掉它。Claude Code 的设置不用 `Read` deny 保护凭据文件，因为 Claude Code 会把这类规则并入 sandbox，作用到 sandbox 里的每个进程；agent 自己的读取由 guard 拦截。

## 环境文件编辑

[`local.md`](../.chezmoitemplates/agents/local.md) 的 Protected Inputs 允许 agent 不经询问，通过 Maskey 的 `mk env` 增删改工作区 `.env` 或 `.env.local` 的字段，Maskey 由 [`Brewfile`](../Brewfile) 安装。`mk env` 只打印 key 和 URL 的 host，从不打印值，只把密钥写进 Git 忽略的文件或不在任何仓库里的文件，并把每个文件备份到 `~/Library/Caches/io.github.entwining.maskey`；这个目录登记在凭据目录清单里，所以 [guard](#agent-guard) 拒绝 agent 读取它。`mk run --mask-env <file>` 遮住被启动的程序自己加载的 env 文件里的值。

Maskey 负责这个工具、它的测试和它的 agent skill。guard 的拒绝信息里也写了它，所以工具的名字或命令变了时，guard、Maskey 和 `local.md` 里的这句话要一起改。

## Agent 浏览器

agent 操作网页用 Google Chrome Beta，由 [`chrome-agent`](../dot_local/bin/executable_chrome-agent) 用独立的 profile 和 127.0.0.1 上的 DevTools 端口启动，连接时不弹出需要有人在 Mac 前点击的 `Allow remote debugging?`。它是另一个 app，而不是个人 Chrome 的另一个 profile：Chrome 在默认数据目录上忽略 `--remote-debugging-port`，在个人数据目录上开端口会暴露其中所有 profile，而 `Google Chrome.app` 的第二个实例和个人 Chrome 共用同一个 app 身份。launcher、`chrome-agent` MCP server、Oracle 的 `browser.remoteChrome` 和 [Snowflake CLI wrapper](#snowflake-cli) 都写明了这个端口。

这个端口没有认证，sandbox 里的命令也能访问本地 TCP 端口，所以任何本地进程都能操作这个浏览器、读取它的 cookie。用户接受这一点的条件是，这个 profile 只登录 agent 需要的账号：错误、日志和 workflow 监控这类工作服务，暴露程度和已经明文存在文件里的 CLI token 相当；Oracle 用的 ChatGPT，额外暴露它的对话和账号用量；Snowflake 用的组织身份提供方 session，在 session 结束前，这样的进程能以用户身份登录这个身份提供方后面的每个应用。Chrome 把端口绑定在 127.0.0.1，它的 Origin 检查阻止网页连接；不要传 `--remote-allow-origins=*`，它会去掉这个检查。给端口加密、用 token 保护或换成随机端口号都没有用，因为只有本地进程能访问端口，token 也只能放在它们读得到的文件里。

按用户的决定，浏览器按需启动：每个 runtime 的 `chrome-agent` MCP server 通过 `chrome-agent` 运行，端口没有响应时它才启动浏览器。浏览器之后退出时，这些 server 和 Oracle 不会再启动它，而 command sandbox 里启动不了 Chromium，所以 [`local.md`](../.chezmoitemplates/agents/local.md) 的 Tools 让 agent 在 sandbox 外运行 `chrome-agent`。macOS 开着「登录时重新打开窗口」时，会在登录后不带 launcher 的参数、用默认数据目录重新启动 Chrome Beta，并把它拉到前台一次；agent 从不用这个目录，所以 `chrome-agent` 启动浏览器前先让这个实例退出，遇到其他不在端口上应答的 Chrome Beta 时只报告，不让它退出。如果按需启动不可靠，用户的后备方案是用 LaunchAgent 让浏览器常驻。

操作浏览器的各个工具都不抢用户的焦点，所以 agent 工作时它的窗口可以一直最小化：`chrome-agent` 启动它时不开窗口，之后再开一个最小化的窗口；浏览器 MCP server 传 `--backgroundNewPages`；Oracle 设了 `browser.noFocus`；Snowflake wrapper 创建后台 target。前台页面，例如 `/json/new` 或不带 `background` 的 `Target.createTarget` 创建的页面，会把 Chrome Beta 拉到前台并恢复最小化的窗口。有两条路径仍会在需要有人操作时把窗口拉到前面：Snowflake wrapper 在登录等了 15 秒之后，以及 Oracle 在远程 attach 路径上遇到 Cloudflare 检查或无法模拟焦点时。

`chrome-user` MCP server 用 `--autoConnect` 连接个人 Chrome，只用于需要用户个人账号或已打开标签页的任务，Chrome 每次连接的 Allow 提示保护这些登录。Claude Code 和 Pi 从[同一个片段](../.chezmoitemplates/mcp/servers.json)渲染 MCP server，Codex 从同一个条目渲染 `chrome-agent` 表；Codex 用自带的 Chrome 插件连接个人 Chrome，不用 `chrome-user`。Pi 把每个 server 的 `description` 列进系统提示，Claude Code 接受这个字段但从不展示给模型，Codex 拒绝这个字段，所以该用哪个浏览器写在 [`local.md`](../.chezmoitemplates/agents/local.md) 的 Tools 里：只有 server 名字时，Claude 会选 `chrome-user`，Codex 打开工作服务的 dashboard 时也常用它的 Chrome 插件。

两个 server 只在自己的临时目录、客户端的 workspace 和[允许的目录](../.chezmoitemplates/mcp/allowed-directories.json)里读写本地文件，例如快照、截图、脚本和上传的文件。允许的目录包括 agent 放临时文件的临时目录（`/private/tmp` 里放着 Claude Code 和 Pi 的临时文件），以及放长期 worktree 的 `~/Code/worktrees`。server 在所有 command sandbox 之外运行，所以允许的目录里如果有凭据存储，`upload_file` 就能把 sandbox 禁止读取的文件传出去。

## 共享 agent 指令

Claude Code、Codex 和 Pi 共用的行为写在 [`local.md`](../.chezmoitemplates/agents/local.md)，三个运行时的根文件都只引入它。它的每个章节和上游 [`.chezmoitemplates/agents/`](../.chezmoitemplates/agents/) 里的一个片段同名，顺序也相同。渲染出来的评估文档是派生的证据，不放进仓库。

Pi 通过 [`~/.pi/agent/AGENTS.md`](../private_dot_pi/private_agent/private_AGENTS.md.tmpl) 读取共享指令，不用 `APPEND_SYSTEM.md`，因为项目的 `.pi/APPEND_SYSTEM.md` 会替换同名的全局文件，而全局和项目的 context 文件可以共存。

要对照这些指令的基线和候选版本时，[`run-trial.ts`](instruction-eval/run-trial.ts) 用给定的文件作为全局指令，运行一次受限的 Claude Code 或 Codex 试验；它没有 Pi 的条目。CLI 独立于本仓库一天升级好几次，升级可能在 model 开始第一轮之前就让启动失败，所以每批试验前先运行它的 `selftest`，不依赖 CI。用例、评分和运行记录来自真实 session，不放进仓库。

[提醒片段](../.chezmoitemplates/agents/reminders/)由每个运行时的一个适配器交付，不经过根模板。[证据提醒](../.chezmoitemplates/agents/reminders/evidence.md)放在用户提示旁：上游在长会话回放中发现，相比启动时交付同一要求，这样更能促使 agent 在报告问题前查证。[压缩提醒](../.chezmoitemplates/agents/reminders/compaction.md)在接续时要求重新核对会话带过来的状态，继续遵守 skill 加载和对话语言要求；这时也补发证据提醒，因为摘要可能丢掉被替换的用户提示旁的副本。本地启动指令仍保留原有证据要求。

Claude Code 的 [`reminders.sh`](../dot_claude/hooks/executable_reminders.sh.tmpl)和 Codex 托管的 [`reminders`](../dot_codex/managed-hooks/executable_reminders.tmpl)在 `UserPromptSubmit` 交付证据提醒，在 `compact` 来源的 `SessionStart` 交付两种提醒。Claude Code 子 agent 不收到 `UserPromptSubmit` 的输出，所以另由 `SubagentStart` 用 JSON `additionalContext` 交付证据提醒；Codex 的 `UserPromptSubmit` 已覆盖子 agent 的任务，其逐轮 hook 也交付 Codex 专用的 Markdown 链接规则。Codex 要先写入新 hook，再运行 [requirements 脚本](../.chezmoiscripts/run_onchange_after_setup-codex-requirements.sh.tmpl)更新系统注册；它的进程在压缩和下一轮之间退出时，[可能丢掉排队的提示](https://github.com/openai/codex/issues/56316)，hook 在 resume 时补不回来。

[Pi 的 `reminders.ts` 扩展](../private_dot_pi/private_agent/extensions/reminders.ts.tmpl)在每条用户消息后插入证据提醒，在压缩后保留下来的旧消息之后、新消息之前插入两种提醒。它只修改每次请求的上下文，不写会话记录；两次压缩之间，提醒在已有消息中的位置不变，旧请求仍可用作新请求的缓存前缀。

改用新适配器后，chezmoi 不会自动删掉已退役的 `~/.claude/hooks/post-compact-reminder.sh`、`~/.codex/managed-hooks/compaction-reminder`、`~/.codex/managed-hooks/contextual-markdown-links` 和 `~/.pi/agent/extensions/compaction-reminder.ts`。等新注册生效后清理这些文件；Pi 的旧扩展还在时会重复交付压缩提醒。

## Snowflake CLI

每个 agent 都通过 [`~/.local/bin/snow`](../dot_local/bin/executable_snow) 运行 Homebrew 的 `snow`。这个脚本由 Homebrew snow 自己的解释器运行，让 connector 的 token 缓存工厂选择它的 Linux 文件缓存 `~/.cache/snowflake/credential_cache_v1.json`，所以一次浏览器登录可以供之后每个 `snow` 进程使用，直到 token 过期。在那之前，token 放在任何以用户身份运行的进程都能读的文件里，所以它的目录登记在 guard 读取的[凭据目录列表](../.chezmoitemplates/sandbox/credential-directories.json)里。其他做法代价更高：Keychain 在每次 Homebrew Python 升级后会在每个并发进程里再问一次，不缓存则每次调用都要浏览器登录。

wrapper 只有遮住 Homebrew 的 `snow` 时才起作用：[Shell 启动](#shell-启动)让 `~/.local/bin` 在每个 zsh 和继承它 PATH 的 agent 命令里排在 `/opt/homebrew/bin` 前面，Homebrew 的 `snow` 排在前面的地方，登录和 Keychain 提示又会出现。Connector 5 通过 Rust 核心缓存，没有这样的工厂，所以升级带来它之后，wrapper 会在导入时失败，到时要重新选择 token 的存储方式。

wrapper 通过 DevTools 端口在 [agent 浏览器](#agent-浏览器)的后台标签页里打开登录页，`snow` 退出时关闭这个标签页，所以浏览器里身份提供方的 session 会完成登录，不抢用户的焦点。这个 session 结束后，身份提供方会等待用户操作，所以登录在静默登录通常需要的几秒之后仍未完成时，wrapper 把浏览器拉到前台。command sandbox 能访问这个端口，所以浏览器运行时，sandbox 里的 `snow` 也能登录；启动浏览器属于启动 app，需要在 sandbox 外调用。在 Claude 上，`permissions.allow` 和 `sandbox.excludedCommands` 让直接的 `snow` 调用在 sandbox 外运行，[排除规则匹配不上](../.claude/rules/claude-code-settings.md#sandbox)的调用，例如经过管道或重定向的，仍留在 sandbox 里。在 Codex 上，`snow` 在内层 sandbox 里运行，除非批准的提权把它移出去，它通过 profile 的 `~/.cache` 写入权限写 token 缓存。

打不开登录页、又没有设置 `SNOWFLAKE_AUTH_FORCE_SERVER` 时，wrapper 在 connector 停在要求粘贴重定向 URL 的提示之前，按 [Snowflake 恢复说明](../dot_agents/skills/ops/references/snowflake.md)打印提示，让人重新运行不带修饰的命令。Codex 的 `SNOWFLAKE_AUTH_FORCE_SERVER=true` 则让 connector 的 loopback 回调保持等待，同时 agent 通过浏览器控制打开打印出的 URL，这需要那个浏览器里有身份提供方的 session。服务端授权由 Snowflake RBAC 负责。不要把路由收窄到 `snow sql -q`，也不要恢复 workspace 的 `uvx` 运行时。

## Skill 管理

[`dot_agents/skills/<name>/SKILL.md`](../dot_agents/skills/) 是 chezmoi 管理的 skill 的源文件，部署到 `~/.agents/skills`；Claude Code 通过托管的 `~/.claude/skills` symlink 读取它，所以不要在 `~/.claude/skills` 下加 skill。用 `chezmoi source-path` 找到已安装路径对应的源文件，改源文件。批量维护时排除不由本仓库管理的已安装 skill，只在用户点名时改它们；`~/.agents/.skill-lock.json` 是运行时的安装状态。`references`、`scripts` 和 `assets` 放在所属 skill 里面，没有索引、清单或分类目录。

源文件只放文字有人负责维护的 skill，因为照抄的上游文字落后时没有任何提示。`dot_agents/skills` 里的 skill 都跟随上游的文字，本仓库自己写的只有仓库级的 [`upstream-sync` skill](../.agents/skills/upstream-sync/)；不适用的上游 skill 本仓库跳过。给某个 CLI 写了自己规则的 skill，在自己没覆盖的 workflow 上指向已安装版本的上游指南：`glab` 读取 `glab skills get glab` 输出的指南，`gh` 和 `oracle` 读取和已安装版本 tag 对应的上游 skill。这种 skill 不记录 tag，CLI 变化让它自己的文字过时时也没有提示。不要用 [GitLab CLI 的 skill 命令](https://docs.gitlab.com/cli/skills/install/)安装那份指南：它的 `--global` 范围会在 `~/.agents/skills` 里写一个同名 skill。

工具自带、原样使用的 skill 不放进源文件，`~/.agents/skills/<name>` 通过工具文档说明的方式，链接到跟随工具版本的那一份。[Homebrew 安装脚本](../.chezmoiscripts/run_onchange_before_install-brew-packages.sh.tmpl)运行 `mk skill install` 和 `sessidx skill install`，[`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl) 运行 `rex skill setup` 和 Rexume 的安装程序。这些命令都只链接一次，手动删掉的链接要等对应脚本再次运行才会回来。Surge 只在文档里给出路径，所以 [`symlink_surge`](../dot_agents/skills/symlink_surge) 链接到 Surge.app 里的 skill。

## 身份和加密数据

脚本只在运行时才需要的私有值，可以在那时从 [Maskey](#凭据) 读取，这样新 Mac 不用提示输入，前提是脚本在 Homebrew 安装脚本装好 Maskey 之后运行。模板渲染的值仍然靠提示输入：`chezmoi init` 在 Maskey 安装之前就渲染 `.chezmoi.toml.tmpl`，而且让模板读取 Maskey 会让每次 `chezmoi diff`、`status` 和 `apply` 都依赖 Keychain。

[`.chezmoi.toml.tmpl`](../.chezmoi.toml.tmpl) 引入上游配置模板的副本，`init` 时提示输入账号相关的值。本机没有 Tailscale，所以它把 `tailnetDomain` 换成常量 `tailnet.invalid`，不提示输入：上游的 sandbox 允许列表要渲染 `*.<tailnetDomain>`，Pi 的 sandbox 要求 `*.` 后面至少有两段域名。以后有 tailnet 时，去掉这处替换。

加密文件用 GPG，私钥在 YubiKey 上，所以要采用整个仓库，就得替换或删除它的 GPG 收件人和个人加密数据。`.chezmoi.toml.tmpl` 把上游的收件人换成本机的 key；上游的加密文件本仓库解不开，所以都是 `skip`。

agent 可以读 `~/.ssh` 顶层的客户端配置（`config`、`config.*`）、公钥、`allowed_signers` 和 `known_hosts`，这个目录下的其他文件都不能读。[agent guard](#agent-guard) 和 Claude 的 sandbox 按目录执行这份清单，所以私钥不需要命名约定，也不需要逐个规则。

### Git 身份和签名

GitHub 验证 YubiKey 签名密钥的 OpenPGP 签名。GitLab 用注册在 GitLab 账号上的认证密钥，验证卡上认证密钥的 SSH 签名，所以工作邮箱不会成为个人 OpenPGP 密钥的 user ID，这把密钥公开时不带任何雇主信息，以后也不用从密钥上撤销。本地 Git 用加密的 `~/.ssh/allowed_signers` 验证这些签名，GitLab 不读这个文件。

[`run_onchange_after_setup-gitconfig.sh.tmpl`](../.chezmoiscripts/run_onchange_after_setup-gitconfig.sh.tmpl) 从 `gpg --card-status` 读取密钥 ID，把带这个 ID 的 [`github.config`](../.chezmoitemplates/git/github.config) 和带导出的认证密钥（Git 的 `key::` 形式）的 [`gitlab.config`](../.chezmoitemplates/git/gitlab.config) 装到 `~/.config/git/`，所以签名不读 `~/.ssh` 下的任何文件。它先把 Maskey 里的 GitLab 姓名和邮箱写进新文件，再替换旧文件，所以读取失败时会保留之前的 `gitlab.config`，GitLab 仓库不会用 GitHub 身份提交。

`~/.config/git/config` 是覆盖层，去掉上游结尾的 include，换成本仓库的规则。全局 `[user]` 是个人身份，另外加了几个本地 alias。remote 指向 GitHub（SSH 或 HTTPS）的仓库引入 `github.config`，remote 指向私有 GitLab host（SSH 或 HTTPS）的仓库引入 `gitlab.config`，remote 指向 `gist.github.com` 的仓库引入关闭 commit 和 tag 签名的 `gist.config`，`~/Code/` 下的仓库引入 `performance.config`。`github.config` 也是覆盖层，把上游的 `[user]` 换成本仓库的 GitHub 身份，签名设置照用上游。

换上存有不同密钥的 YubiKey 时，两个脚本都不会自己重跑，因为 GPG 脚本在 Homebrew keg 变化时重跑，不在换卡时重跑。插上新卡，在交互式终端里按[单个脚本的重新调度、检查和 apply 步骤](SETUP.md#重跑安装脚本)，先处理 `setup-gpg-agent.sh`，让它导入新卡的公钥，再处理 `setup-gitconfig.sh`，它每次重跑都自己推导密钥。

[`git-ssh-gpg-agent`](../dot_config/git/executable_git-ssh-gpg-agent) 的存在原因是：gpg-agent 在 `~/.gnupg/S.gpg-agent.ssh` 提供卡上的 SSH 密钥，而 shell 的 `SSH_AUTH_SOCK` 指向 macOS 的 ssh-agent。这个 wrapper 把 `SSH_AUTH_SOCK` 指向 gpg-agent 的 socket，再作为 GitLab 的 `gpg.ssh.program` 运行 `ssh-keygen`。Git 通过 HTTPS 访问 GitHub 和 GitLab，认证用 `gh` 和 `glab` 的 credential helper，私有 GitLab 的 SSH URL 由全局 Git 配置改写成 HTTPS。SSH 配置里的 `IdentityAgent` 让 `git@github.com:` URL 和直接运行的 `ssh` 继续可用，[共享的 sandbox Unix socket 列表](../.chezmoitemplates/sandbox/allowed-unix-sockets.json)让 sandbox 里的命令能访问 gpg-agent。

[SSH 配置](../private_dot_ssh/private_config.tmpl)是覆盖层：把上游引入的私有 host 配置换成本仓库加密的 `config.vps`，并在结尾对所有 host 用 `IdentityAgent` 指向 gpg-agent 的 socket，不经过 Git 也能用卡上的认证密钥。上游只对 `github.com` 指定 gpg-agent。通过 `ssh.github.com` 连接 GitHub 和引入 OrbStack 的 SSH 配置都照用上游。改这个 socket 时，要一起改 SSH 配置覆盖层、wrapper 和共享的 sandbox Unix socket 列表。

### 凭据

凭据存放在 [Maskey](https://github.com/Entwining/maskey) 里，Maskey 的 `icloud` store 把它们存进 iCloud Keychain，登录同一个 Apple 账号的每台 Mac 都能拿到，本仓库里没有副本。条目的形式是 `<namespace>/<NAME>`，NAME 就是使用者收到的环境变量名。下面列出本仓库的文件用到的条目；其他条目不是本仓库的要求。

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
- `context7`：所有 Context7 的使用都经过 [Context7 skill](../dot_agents/skills/context7/SKILL.md)，它在 `mk run --store icloud context7` 里运行 `ctx7`，`CONTEXT7_API_KEY` 只到达这个子进程。这个 namespace 还可以有一个可选的 `CONTEXT7_BASE_URL`，默认没有；它指向一个转发官方 `/api/v2` 查询 API 的可信反向代理，结尾不带斜杠，同时要把这个主机加进共享的 [sandbox 允许列表](../.claude/rules/claude-code-settings.md#sandbox)。全局的 `--base-url` 对查询模式的请求有效，但上游只支持 MCP HTTP 方式的自定义部署。改 Context7 的配置后，通过 skill 运行一次 resolve 和 query 来验证。
- `git`：[Git 配置脚本](../.chezmoiscripts/run_onchange_after_setup-gitconfig.sh.tmpl)在 `mk run` 下的命令里，把 `GITLAB_USER_EMAIL` 和 `GITLAB_USER_NAME` 写进 `gitlab.config`，它们是 remote 指向私有 GitLab host 的仓库的 commit 身份。
- `glab`：[glab 设置脚本](../.chezmoiscripts/run_onchange_after_setup-glab.sh.tmpl)在 `mk run` 下的命令里，把私有 GitLab 的 OAuth application ID `GITLAB_CLIENT_ID` 和用逗号分隔的 container registry 域名 `GLAB_CONTAINER_REGISTRY_DOMAINS` 写进 glab 的配置；变量名就是 glab 自己读的名字。
- `npm`：[npm registry 设置脚本](../.chezmoiscripts/run_after_setup-npm-registry.sh.tmpl)把 `NPM_PRIVATE_SCOPES` 里用逗号分隔的每个 scope 指向 `private.npmHost` 提示输入的 registry 主机，写进 `~/.npmrc`；这个 registry 拒绝保存的 token 时，通过浏览器重新登录。从列表里删掉的 scope 仍留在 `~/.npmrc` 里，要运行 `npm config delete <scope>:registry` 才会删掉。
- `pi` 和 `typesafe`：[Pi 模型配置](../private_dot_pi/private_agent/private_models.json.tmpl)用 `mk get` 从 `pi` namespace 读取 `ANTHROPIC_API_KEY` 和 `RC_GATEWAY_API_KEY`，从 `typesafe` namespace 读取 `TYPESAFE_API_KEY`。
- `slack`：[`~/.local/bin/slackcli`](../dot_local/bin/executable_slackcli.tmpl) 挡在 Homebrew 的 `slackcli` 前面，在 `mk run --store icloud slack/SLACKCLI_TOKEN` 下运行它，所以 agent 和 ops skill 直接调用 `slackcli`，每台 Mac 共用一个 Slack user token。Slack 拒绝这个 token 时，wrapper 通过 `private.rcGatewayBaseUrl` 提示输入的 gateway 上的 Slack OAuth bridge 申请新 token：在 agent 浏览器的后台标签页里批准 Slack 的授权页，把 token 写进这个条目，再把命令重跑一次。那个浏览器里只有 Slack 或 gateway 的登录要交给 agent 处理。条目不存在时 wrapper 不会申请，所以新 Mac 要先写入一个值，无效的占位值也可以，第一次运行时会换成新 token。
