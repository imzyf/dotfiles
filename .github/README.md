# dotfiles

我的个人 dotfiles，使用 [chezmoi](https://www.chezmoi.io/) 管理，只支持 Apple Silicon Mac。

## 来自上游

这套配置以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础，大部分文件直接跟随上游。Claude Code、Codex 和 Pi 共用的 skills，agent-guard 和命令 sandbox，Maskey 管理的凭据，Rex 里的 agent orchestration，以及一条命令配置新 Mac，这些功能都来自上游，介绍见[上游 README](https://github.com/liby/dotfiles/blob/main/.github/README_CN.md)。本仓库跟随的版本存放在 [`upstream.README_CN.md`](../.chezmoitemplates/github/upstream.README_CN.md)。

本仓库没有 fork 上游，而是把它的 `main` 镜像成 `upstream` 分支，再用 [`upstream-sync`](upstream-sync/) 把新 commit 逐个处理后合进 `main`。每个上游文件怎么处理写在 [`rules.conf`](upstream-sync/rules.conf)：大部分整份跟随，少数存成 `upstream.*` 副本，由本地文件叠加修改或者只用来对照、本地另写，其余不需要或者只用来学习。和上游不同的地方及原因见 [CONCEPTS.md](CONCEPTS.md)。

重要的文件：

- 三个 agent 共用的全局指令：[`local.md`](../.chezmoitemplates/agents/local.md)，由本仓库自己写；上游共享片段的中文版是同目录下的 `*_CN.md`
- 共享的 skills：[`dot_agents/skills/`](../dot_agents/skills/)
- 命令 sandbox 共用的允许列表和凭据目录：[`.chezmoitemplates/sandbox/`](../.chezmoitemplates/sandbox/)
- 各 agent 的配置片段：[Claude Code](../.chezmoitemplates/claude/settings.json)、[Codex](../.chezmoitemplates/codex/config.toml)、[Pi](../.chezmoitemplates/pi/settings.json)
- Rex 的设置：[`setup-rex`](../dot_local/bin/executable_setup-rex.tmpl)、[偏好脚本](../.chezmoiscripts/run_onchange_after_setup-rex.sh.tmpl)、[Lua 配置](../dot_config/rex/init.lua)
- Finder 工具栏按钮：[工具栏脚本](../.chezmoiscripts/run_onchange_after_setup-finder-toolbar.sh.tmpl)
- 软件包和安装脚本：[`Brewfile`](../Brewfile)、[`.chezmoiscripts/`](../.chezmoiscripts/)

## 新设备初始化

一条命令就能配置好新 Mac，但中途要登录账号、输入 `sudo` 密码，还要插上 YubiKey。完整步骤见 [SETUP.md](SETUP.md)。

## 致谢

特别感谢 [liby/dotfiles](https://github.com/liby/dotfiles)。这里的大部分文件和整套机制都来自它：共享的 agent 配置、guard 和 sandbox、可重复执行的初始化脚本，以及把每个设计决定写清楚的文档。
