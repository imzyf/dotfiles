# 仓库指令

本仓库使用 [chezmoi](https://www.chezmoi.io/) 将 `~/.local/share/chezmoi` 中的配置部署到 `$HOME`。上游 [liby/dotfiles](https://github.com/liby/dotfiles) 的仓库指令跟随在 [`upstream.AGENTS.md`](.chezmoitemplates/github/upstream.AGENTS.md)，本仓库沿用其中的约定，包括公开仓库不写雇主信息、提交前限定目标的 `chezmoi status` 和 `diff`、`chezmoi merge` 的限制、停用托管路径的做法、加密文件的处理和保持顺序。这份副本不会自动加载：修改文件、提交或运行 chezmoi 命令前，先读它。下面只写本仓库和它不同的地方，以及本仓库自己的规则；两边冲突时以本文件为准。

## 上游同步与本地改造

[`.github/upstream-sync/rules.conf`](.github/upstream-sync/rules.conf) 按上游路径规定每个文件的处理方式，同一文件匹配多条规则时后面的生效。修改上游也有的文件前，先找到它的规则：

- `follow`、`inherit`、`reference`：本地只整份接受上游改动，不得手改，包括 `>` 映射出的 `upstream.*` 副本。三者的区别是本地怎么用上游的文件：
  - `follow`：原样使用。要定制它，先把规则改为 `inherit X > upstream.* 副本`，再另建覆盖层。
  - `inherit`：本地覆盖层引入副本，只叠加必要改动，上游结构变化使改动落空时用 `fail` 报错。`check` 要求覆盖层里写出副本的文件名，覆盖层不再引入副本时，规则改为 `reference`。各文件的覆盖方式不同，编辑前核对实际映射和消费者。
  - `reference`：上游文件只用来对照。规则带 `> 副本 = 本地文件` 时，本地文件由本仓库维护，可以直接修改，不引入副本；不带 `>` 时，上游文件留在原路径，本地不读取它。
- `watch`、`skip`：上游的这份文件不进入本仓库。要在同一路径维护本地版本，先把规则改为 `reference X > upstream.* 副本 = X`。
- `local`：上游没有这个路径的本地文件，按本地路径登记。带 `>` 的规则已经隐含登记了代替上游文件的本地文件，不用另写：`reference` 是 `=` 后面的文件；`inherit` 的覆盖层在 `X` 本来就是模板（带 `.tmpl` 或在 `.chezmoitemplates/` 下）时是 `X`，否则是 `X.tmpl`。消费者直接读取源目录里的 `X`、覆盖层不能是模板时，例如 `Brewfile`，在规则后面用 `= 覆盖层` 写明它的路径。其他这类文件新增时加一条登记，`check` 列出的 `unregistered` 就是还没登记的文件。上游以后在登记的路径上加文件，准备任务不应用，`check` 报冲突。

改完规则运行 `.github/upstream-sync/bin/upstream-sync check`。上游改动只经由 `upstream-sync` 工单引入，不要从 `upstream` 分支或上游仓库手动复制文件。

`.chezmoitemplates/agents/` 里除 `local.md` 以外的每个片段 `X.md` 都有一份中文版 `X_CN.md`，由本仓库维护，给用户对照阅读，不被任何运行时加载。中文版和原版逐段对应，段落顺序相同，标题保留英文。工单改动 `X.md` 时，在同一个工单里只改对应段落的译文；上游新增片段时补上中文版，删除片段时一并删掉中文版。

带副本的 `reference` 文件包括本文件、`.github/` 下的 README、SETUP、CONCEPTS、`.claude/rules/claude-code-settings.md` 和四个 runtime 的根模板，完整列表以 `rules.conf` 为准。工单改动这类副本时，在同一个工单里判断本地文件要不要跟着改，并把需要的改动移植过去。上游的仓库指令和设计说明都在这些副本里；应用其中的做法前，先用本仓库的规则、本地覆盖和实际消费者核对其适用性。

## 和上游指令不同的地方

- 维护地图：[README](.github/README.md) 介绍本仓库从上游继承了什么、怎么跟随上游，功能介绍引用上游 README，重要文件只给链接。[SETUP](.github/SETUP.md) 和 [CONCEPTS](.github/CONCEPTS.md) 以上游副本为底写成中文版，结构和上游相同，本地不同的地方写成本地的事实。本仓库没有英文版文档。
- 按章节阅读：上游指令让 agent 先读 CONCEPTS 的对应章节，本仓库读本地 CONCEPTS 里对应的中文章节；Claude Code 的设置读本地的 [`.claude/rules/claude-code-settings.md`](.claude/rules/claude-code-settings.md)。
- 本仓库不运行 CI，也不带测试和 workflow，上游指令里关于仓库校验、workflow、测试和改完 skill 运行校验命令的部分不适用。`dot_agents/skills` 里的 skill 都跟随上游，不在本地修改。
- 上游的根模板引入共享的指令片段，本仓库不用这些片段：Claude Code、Codex、Pi 和 Antigravity CLI 的根模板只引入 [`.chezmoitemplates/agents/local.md`](.chezmoitemplates/agents/local.md)。它的每个章节和上游根模板引入的一个片段同名，顺序也相同，不加没有对应片段的章节。`local.md` 里的决策规则由四个 runtime 共用，只有传达或强制的方式按各 runtime 的能力调整。撤掉某个 workaround 前，先在每个受影响的 runtime 里确认，没有它时是什么在防止原来的问题。写或改写 `local.md` 的规则前，先读同名的上游片段，再在 `.chezmoitemplates/agents/` 里找管同一件事的句子，因为相关约束可能写在别的片段里。找到了，就以上游的写法、条件和例外为基础来写，再结合本地的情况调整；找不到，才自己写。提交 `local.md` 的规则改动时，commit message 写明参考了哪个上游片段的哪句话；没有找到对应句子的，写明没有找到，以及这条规则是由什么问题引出的。

## 本仓库的工作流程

- 加密源文件可以和相关的非加密改动放在同一个 commit 里。commit message 只笼统地描述它，例如 `update encrypted zshenv`，依据元数据和用户对改动的归类来写，不推测明文改了什么。
