# 安装

完整配置面向 Apple Silicon Mac。安装前，确认[通知脚本](../.chezmoiscripts/run_after_setup-macos-notifications.py)支持你的 macOS 主版本。

## 借用和改造

要借用某个 skill，比如 [Git commit 的 skill](../dot_agents/skills/commit/)，把它的目录复制到你的 agent 的 skills 目录。目录里的文件保留 chezmoi 的源文件名，所以 bundled 脚本要去掉 `executable_` 前缀并加上执行权限，比如 glab skill 的 `scripts/executable_ci-wait`。

要完整安装，先 fork 本仓库，在 apply 之前检查 `.chezmoi.toml.tmpl`、`Brewfile` 和 `.chezmoiscripts/`。本仓库以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础，很多文件是在上游副本上叠加修改的覆盖层，每个文件的处理方式见 [`rules.conf`](upstream-sync/rules.conf)；用不到本仓库的修改时，直接 fork 上游更简单。

- 加密的 `*.asc` 文件只有我的 YubiKey 能解密。把[加密数据](CONCEPTS.md#身份和加密数据)和 `.chezmoi.toml.tmpl` 里的 GPG 收件人换成你自己的，或者把两者连同用到它们的部分一起删掉。
- 确认哪些仓库会用 [GitLab 的身份和签名 key](CONCEPTS.md#git-身份和签名)。
- 在你的 `icloud` store 里建好需要的 [Maskey 条目](CONCEPTS.md#凭据)，或者把用到它们的地方改成用你的凭据管理工具。

## 配置新 Mac

在 Terminal.app 里，克隆本仓库之前先安装 Apple 的 [Command Line Tools](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/)。

```sh
xcode-select --install
```

等安装程序结束，确认 `xcode-select -p` 输出一个路径，`git --version` 输出一个版本号。

- 用和其他 Mac 相同的 Apple 账号打开 iCloud 钥匙串，等 Maskey 的条目同步过来。
- 在系统设置 > 隐私与安全性里给 Terminal.app 完全磁盘访问权限。终端没有这个权限时，[通知设置](CONCEPTS.md#配置归属)会停下并给出要授权的 app。以后运行 apply 的终端也要给同样的权限。

下面两条命令都会应用我的完整配置。安装 fork 时，把 `imzyf` 换成[你的 `owner/repo`](https://www.chezmoi.io/reference/commands/init/)。安装期间守在终端前，要输入私有设置、响应 `sudo` 和 YubiKey 提示、接受 `twg` 安装程序的条款，并完成浏览器里的 GitLab 登录。事先备好私有设置提示的回答：chezmoi 只把它们存在 `~/.config/chezmoi/chezmoi.toml` 里，换机时从另一台 Mac 的这个文件里抄。

已经装好 chezmoi 时，直接用它。

```sh
chezmoi init --apply imzyf
```

否则用 [chezmoi 的一键安装命令](https://www.chezmoi.io/user-guide/daily-operations/#install-chezmoi-and-your-dotfiles-on-a-new-machine-with-a-single-command)。

```sh
sh -c "$(curl -fsLS https://get.chezmoi.io)" -- -b "$(mktemp -d)" init --apply imzyf
```

`-b` 把这次下载的 chezmoi 放在临时目录里，之后使用和升级的 chezmoi 由 `Brewfile` 安装。

安装中途失败时，按报错处理后重新运行同一条命令。哪些步骤会再次运行，由[脚本的触发条件](CONCEPTS.md#初始化)决定。

### 装完之后

运行 `gh auth login -p https`，之后才能通过 HTTPS push 到 GitHub、拉取私有仓库。后台任务也要有这个登录才能升级 gh 扩展。

Homebrew 会安装 [Rex Snapshot](../Brewfile)。打开一个本机的 Rex app，如果安装期间它就在运行，重新打开一次。让 server 保持运行。在普通的 Rex pane 里、agent 的 sandbox 之外运行一次 [`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl)。在 Codex 里用 `/hooks` 检查并信任 Rex 和 Rexume 的 hook。

运行 `chrome-agent`，或者打开一个 Claude Code、Codex 或 Pi 会话，启动 [agent 浏览器](CONCEPTS.md#agent-浏览器)。本机任何进程都能使用它的会话，包括通过你的身份提供方访问其他 app。在 Chrome Beta 里按需登录，用完后退出身份提供方，除非 `snow` 等工具还需要这个会话。

## 日常操作

按 [chezmoi 的日常流程](https://www.chezmoi.io/user-guide/daily-operations/)编辑和应用托管的文件。排查本仓库的初始化问题时运行 `chezmoi apply -v`，可以看到每个脚本步骤的完整输出。

[编辑加密文件](https://www.chezmoi.io/reference/commands/edit-encrypted/)需要 YubiKey，不要交给 agent。

上游 [liby/dotfiles](https://github.com/liby/dotfiles) 的改动由 [`upstream-sync`](upstream-sync/) 整理成工单，逐个处理后合并进 `main`，不要手动从上游复制文件。

需要检查已保存的会话时，运行 [`scan-session-secrets`](../dot_local/bin/executable_scan-session-secrets)。默认检查 Claude Code、Codex、Pi 和 Antigravity CLI，也可指定 `claude`、`codex`、`pi` 或 `agy`。报告列出位置和规则，路径可能包含项目名称。退出码 0 表示未命中，1 表示有命中，2 表示检查不完整。编码或拆开的值可能漏检。

### 重跑安装脚本

在 [`.chezmoiscripts/`](../.chezmoiscripts/) 里查到源文件名，再照对应的例子做。全新 init 时，status 已经给每个脚本标上 `R`。普通的 `run_after_` 脚本每次完整 apply 都会运行。

对 `run_onchange` 脚本，[从 `entryState` 删除它的目标路径](https://www.chezmoi.io/reference/commands/state/#delete)。目标路径去掉 `run_onchange_before_` 或 `run_onchange_after_` 前缀和 `.tmpl` 后缀。下面的例子为一张 GPG 已经认识的卡重跑 Git 设置。

```sh
target="$HOME/.chezmoiscripts/setup-gitconfig.sh"
chezmoi state delete --bucket=entryState --key="$target"
```

对 `run_once` 脚本，从 `scriptState` 删除渲染后脚本内容的 SHA-256 摘要。内容相同的脚本共用这个 key。要重新安装缺失的 Claude Code 或 Pi 可执行文件，用 agent 安装脚本。

```sh
target="$HOME/.chezmoiscripts/install-agent-clis.sh"
key=$(chezmoi cat "$target" | shasum -a 256 | cut -d ' ' -f 1)
chezmoi state delete --bucket=scriptState --key="$key"
```

先[分开调用](CONCEPTS.md#初始化) apply 前置的目标。删除 key 之后，确认 status 给选中的脚本标上 `R`，检查 diff，再只 apply 这个目标，key 会重新记录。

```sh
chezmoi status --exclude=encrypted "$target"
chezmoi diff --recursive --exclude=encrypted "$target"
chezmoi apply "$target"
```

只有要重跑一整类脚本时，才用[重置整个 bucket 的方法](https://www.chezmoi.io/user-guide/use-scripts-to-perform-actions/#clear-the-state-of-all-run_onchange_-and-run_once_-scripts)。清空 `scriptState` 会重新调度所有 `run_once` 脚本。清空 `entryState` 之前先保存本地编辑：它会重新调度所有 `run_onchange` 脚本，包括需要交互的 YubiKey 设置，还会清掉 chezmoi 的写入记录，下一次 apply 就可能不提示地覆盖这些编辑。

### 更换签名 key

新的 YubiKey 上是另一把 key 时，插上它，在交互终端里分别[重跑下面两个脚本](#重跑安装脚本)。两个都是 `run_onchange` 脚本。

1. apply `setup-gpg-agent.sh`，导入新的公钥。
2. apply `setup-gitconfig.sh`，根据卡重新生成 [Git 签名配置](CONCEPTS.md#git-身份和签名)。

## 更新已有的 Mac

应用带有 `--claude-sandbox-git` 的 Claude Code 设置前，确认 `agent-guard --version` 至少为 0.8.33。先部署 Gitleaks 规则，再启用新的 Antigravity CLI hook。

查看这台 Mac 上次 apply 之后的 commit，包括处理完的上游工单，或者合并进 fork 的上游改动。

- 删除废弃的文件和字段之前，先看有没有本地改动。`chezmoi status` 为空也[可能漏掉过时的设置](CONCEPTS.md#配置归属)。
- 照做[配置新 Mac](#配置新-mac) 里新加的手动步骤，包括登录。`chezmoi apply` 不执行这些步骤。
- `.chezmoi.toml.tmpl` 有变化时，先运行 [`chezmoi init`](https://www.chezmoi.io/reference/commands/init/) 重新生成本机配置，再 apply。
