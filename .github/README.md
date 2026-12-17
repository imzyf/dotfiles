# dotfiles

我的个人 dotfiles，使用 [chezmoi](https://www.chezmoi.io/) 管理，用于搭建和维护我的 macOS 开发环境。

本仓库以 [liby/dotfiles](https://github.com/liby/dotfiles) 为基础，继承了上游的大部分配置和设计思路，并根据自己的使用习惯进行增减和调整。

[上游 README](https://github.com/liby/dotfiles/blob/main/.github/README_CN.md) 介绍了主要功能，[CONCEPTS.md](CONCEPTS.md) 记录了本仓库的设计选择及与上游的差异，[SETUP.md](SETUP.md) 介绍了如何配置一台新 Mac。

## 如何跟随上游

我没有 fork 上游，而是把它的 `main` 镜像到本仓库的 `upstream` 分支，通过 [`upstream-sync`](upstream-sync/) 逐个审阅新的 commit，决定接受、调整或跳过，处理完再合入自己的 `main`。

为了在保留个人配置的同时持续受益于上游的改进，能直接使用的文件就原样跟随，需要定制的尽量在上游版本上叠加修改，差异较大的则独立维护。

## 致谢

特别感谢 [liby](https://github.com/liby) 开源并持续维护 dotfiles。
