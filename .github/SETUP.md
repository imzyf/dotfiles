# 安装

完整配置面向 Apple Silicon Mac。安装前，把你的 macOS 主版本和[通知脚本 `main()` 开头检查的版本集合](../.chezmoiscripts/run_after_setup-macos-notifications.py)对比一下。

部分设置依赖我的账号、GPG 密钥和私有 GitLab，比如 remote 指向私有 GitLab host 的仓库使用另一套 Git 身份。换一个环境使用时要相应调整。

## 借用和改造

要借用某个 skill，比如 [Git commit 的 skill](../dot_agents/skills/commit/)，把它的目录复制到你的 agent 的 skills 目录。目录里的文件保留 chezmoi 的源文件名，所以 bundled 脚本要去掉 `executable_` 前缀并加上执行权限，比如 glab skill 的 `scripts/executable_ci-wait`。

要用完整配置，先 fork 本仓库，在 apply 之前改造 `.chezmoi.toml.tmpl`、`Brewfile` 和 `.chezmoiscripts/`。本仓库以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础，很多文件是在上游副本上叠加修改的覆盖层，每个文件的处理方式见 [`rules.conf`](upstream-sync/rules.conf)；用不到本仓库的修改时，直接 fork 上游更简单。

加密的 `*.asc` 文件只有我的 YubiKey 能解密。把密文和 GPG 收件人[换成你自己的](CONCEPTS.md#身份和加密数据)，或者把它们连同用到它们的部分一起删掉。收件人在 `.chezmoi.toml.tmpl` 里声明。

部分功能从 [Maskey](https://github.com/Entwining/maskey) 读取凭据。在你自己的 `icloud` store 里建好[这些功能用到的条目](CONCEPTS.md#凭据)，或者把这些功能改成用你的凭据管理工具。

## 配置新 Mac

在新 Mac 上打开 Terminal.app，克隆本仓库之前先安装 Apple 的 [Command Line Tools](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/)：

```sh
xcode-select --install
```

等安装窗口结束，确认 `xcode-select -p` 和 `git --version` 都有输出。

继续之前先登录 App Store，`Brewfile` 才能按 [mas 对账号的要求](https://github.com/mas-cli/mas#app-store-apple-account-requirements)安装 App。为和其他 Mac 相同的 Apple 账号打开 iCloud 钥匙串，让 [Maskey 里的凭据](CONCEPTS.md#凭据)在安装读取它们之前同步到这台 Mac。安装期间保持 Terminal.app 打开，用来输入私有模板值、响应 `sudo` 提示、在需要时使用 YubiKey，以及完成在浏览器里打开的 GitLab 登录。

运行安装命令之前，在系统设置 > 隐私与安全性 > 完全磁盘访问权限里打开 Terminal.app，[通知偏好](CONCEPTS.md#配置归属)才能自动设置。以后运行 apply 的终端也需要这个权限；没有时 apply 会在通知这一步停下，并给出要打开的 app。之后才注册通知的 app 在下一次 apply 时设置。

下面的命令会应用我的完整配置。要安装你的 fork，把 `imzyf` 换成[你的 GitHub 用户名和仓库名，写成 `owner/repo`](https://www.chezmoi.io/reference/commands/init/)。

已经装好 chezmoi 时，直接用它：

```sh
chezmoi init --apply imzyf
```

否则用 [chezmoi 的一键安装命令](https://www.chezmoi.io/user-guide/daily-operations/#install-chezmoi-and-your-dotfiles-on-a-new-machine-with-a-single-command)：

```sh
sh -c "$(curl -fsLS https://get.chezmoi.io)" -- -b "$(mktemp -d)" init --apply imzyf
```

`-b` 把这次下载的 chezmoi 放在临时目录里，之后使用和升级的 chezmoi 由 `Brewfile` 安装。

如果安装中途失败，按报错处理后重新运行刚才那条命令，chezmoi 会按[脚本生命周期](https://www.chezmoi.io/user-guide/use-scripts-to-perform-actions/)接着执行。

安装完成后运行 `gh auth login -p https`。Git 通过 HTTPS push 到 GitHub、拉取私有仓库时都用这个登录，后台升级任务也只有登录后才会升级 gh 扩展。

如果你用 [Rex](https://www.superlogical.com/rex)，手动安装并打开它，然后在普通的 Rex pane 里运行一次 `setup-rex`。`chezmoi apply` 写入的 Rex 设置在重新打开 app 后生效。装好 Rex 后再运行一次 `chezmoi apply`，Finder 工具栏会加上用 Rex 打开当前目录的按钮。

打开 [agent 浏览器](CONCEPTS.md#agent-浏览器)，也就是第一个 Claude Code、Codex 或 Pi 会话启动的 Google Chrome Beta（也可以在终端里运行 `chrome-agent` 启动），在里面登录 ChatGPT、你所在组织的身份提供方和 agent 要用的工作服务；`snow` 会通过这个身份提供方的会话重新登录。其他个人账号不要登录到这个浏览器：如果通过 Google 登录 ChatGPT，之后退出 Google，ChatGPT 仍会保持登录。

## 日常操作

按 [chezmoi 的日常流程](https://www.chezmoi.io/user-guide/daily-operations/)编辑和应用托管的文件。排查本仓库的初始化问题时运行 `chezmoi apply -v`，可以看到每个脚本步骤的完整输出。

[编辑加密文件](https://www.chezmoi.io/reference/commands/edit-encrypted/)需要 YubiKey，不要交给 agent。

上游 [liby/dotfiles](https://github.com/liby/dotfiles) 的改动由 [`upstream-sync`](upstream-sync/) 整理成工单，逐个处理后合并进 `main`，不要手动从上游复制文件。

### 重跑安装脚本

按源文件名选择要重跑的安装脚本。对 `run_onchange` 脚本，[从 `entryState` 删除它的目标路径](https://www.chezmoi.io/reference/commands/state/#delete)。目标名去掉 `run_onchange_before_` 或 `run_onchange_after_` 前缀和 `.tmpl` 后缀。下面的例子在签名卡已经设置好的情况下，重新调度 `run_onchange_after_setup-gitconfig.sh.tmpl`。

```sh
target="$HOME/.chezmoiscripts/setup-gitconfig.sh"
chezmoi state delete --bucket=entryState --key="$target"
```

对 `run_once` 脚本，`scriptState` 的 key 是它渲染后内容的 SHA-256 摘要。要为缺失的 Claude Code 或 Pi 可执行文件重跑安装脚本，就删除这个 key。渲染内容相同的脚本共用同一个 key，只 apply 选中的目标时，运行的是这一份，key 也会重新记录。

```sh
target="$HOME/.chezmoiscripts/install-agent-clis.sh"
key=$(chezmoi cat "$target" | shasum -a 256 | cut -d ' ' -f 1)
chezmoi state delete --bucket=scriptState --key="$key"
```

全新 init 时，status 会给每个脚本标上 `R`。不带 `once_` 或 `onchange_` 的普通 `run_after_` 脚本每次都显示 `R`。做完上面任一种删除后，确认 status 把选中的脚本标为要执行，在 diff 里检查脚本内容，再 apply。如果一个脚本依赖另一个，[按依赖顺序分别 apply 每个目标](CONCEPTS.md#初始化)。

```sh
chezmoi status --exclude=encrypted "$target"
chezmoi diff --recursive --exclude=encrypted "$target"
chezmoi apply "$target"
```

只有要重新调度一整类脚本时，才用 [chezmoi 重置整个 bucket 的方法](https://www.chezmoi.io/user-guide/use-scripts-to-perform-actions/#clear-the-state-of-all-run_onchange_-and-run_once_-scripts)。清空 `scriptState` 会重新调度所有 `run_once` 脚本。清空 `entryState` 会重新调度所有 `run_onchange` 脚本，包括需要 YubiKey 的 GPG 设置，还会清掉 chezmoi 用来保护本地编辑的上次写入记录。清空之前先保存这些编辑，因为下一次默认的 apply 可能不提示就覆盖它们。完整 apply 之前，先准备好交互步骤需要的条件。

## 更新已有的 Mac

更新已有的 Mac、处理完上游工单，或把本仓库合并进你的 fork 时，查看这台机器上次 apply 之后的 commit，找出废弃的路径和字段。删除前先看它们的当前内容，保留仍然需要的本地改动。应用新的源文件[不会清理所有废弃配置](CONCEPTS.md#配置归属)，`chezmoi status` 为空也一样。

同样在这些 commit 里找出[配置新 Mac](#配置新-mac)里新加的一次性步骤，比如某次登录或某个 setup 命令，在这台机器上补做：应用源文件不会执行这些步骤。

`.chezmoi.toml.tmpl` 有变化时，先运行 [`chezmoi init`](https://www.chezmoi.io/reference/commands/init/) 重新生成本机配置，再 apply。
