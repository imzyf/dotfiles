# dotfiles

我的个人 dotfiles，使用 [chezmoi](https://www.chezmoi.io/) 管理，一条命令即可完成新 Mac 的配置。

## 新设备初始化

一条命令就能配置好新 Mac，但中途要登录账号、输入 `sudo` 密码，还要插上 YubiKey。完整步骤见 [SETUP.md](SETUP.md)。

## 致谢

特别感谢 [liby/dotfiles](https://github.com/liby/dotfiles)，这里大部分文件沿用它的版本。本仓库没有 fork，而是把它的 `main` 镜像成 `upstream` 分支，再用 [`upstream-sync` 脚本](upstream-sync/)把新 commit 逐个处理后合进 `main`。
