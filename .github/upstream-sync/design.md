# 上游同步设计

## 1. 总体结构

整个流程都在本机运行，不使用 GitHub Actions。GitHub 只用来存放上游镜像分支和 `main`。

上游的新 commit 先进入镜像分支；准备任务按规则把它们准备成工单里的 commit，并生成报告；用户在处理会话里逐个决定；处理过的部分合进 `main`，再由 chezmoi 应用到机器上。

| 组成部分 | 作用 | 位置 |
|---|---|---|
| 上游镜像分支 | 原样保存上游的 commit，供查看和引用 | origin 的 `upstream` 分支 |
| 处理方式规则 | 确定每个上游文件的处理方式和本地位置 | `.github/upstream-sync/rules.conf` |
| 工单 | 一个本地分支，放着准备好、待处理的上游改动 | worktree 里的 `upstream-sync` 分支 |
| 准备任务 | 更新镜像、准备 commit、生成报告 | 脚本，先手动运行，跑顺以后由 launchd 定时运行 |
| 处理会话 | 用户坐下来处理工单 | agent 加载 `upstream-sync` skill |

不使用 GitHub Actions 的原因：报告只能在本机生成（C9），用户也只在电脑前处理同步，线上提前检查上游没有用处。少一个运行环境，脚本只需要在本机测试，也不需要在 GitHub 上配置 Actions 的权限。

机械步骤都写成脚本，有测试（R34）。需要理解和判断的步骤写进 skill，判断标准和报告格式都写在 skill 里。

## 2. 上游镜像分支

- 准备任务用 URL 直接 fetch `https://github.com/liby/dotfiles` 的 `main`，不配置 remote（C5）。
- fetch 到的结果快进到本地的 `upstream` 分支。处理会话收尾时，它和 `main` 一起 push 到 origin，`main` 上的 trailer 引用的上游 commit 在 origin 上总能找到。换一台机器时，`git fetch origin` 就会拿到它（R32）。完整的上游 commit 和 diff 都在这个分支上查看（R10）。
- 镜像分支原样带着上游 `.github/workflows/` 里的 workflow。GitHub 收到 push 时会运行被 push 的分支自己带的 workflow。上游的 workflow 目前都只在 push 到 `main` 时触发，但上游随时可能修改（C10）。本仓库没有自己的 workflow，所以在仓库设置里关闭 GitHub Actions。
- 如果上游改写了历史，快进会失败（C10）。这时准备任务停下来，把旧的 `upstream` 留成 tag `upstream-archive/<日期>`，然后在报告里提醒用户，不自动覆盖。已经有 `upstream-archive/*` 指向旧的 `upstream` 时沿用它，同一次改写遇到几次也只有一个 tag；当天的名字已经指向别的 commit 时，依次加 `-2`、`-3` 后缀。
- 用户看过改写的内容、决定接受时，用 `upstream-sync prepare --accept-rewrite` 运行准备任务，`mirror` 命令也有这个选项。archive tag 照样保留，`upstream` 从旧的末端移到改写后的末端，更新时以旧的末端为期望值，期间被改动过就失败。之后照常准备，改写后的 commit 的准备方式见 4.1。
- 接受改写以后，`upstream` 在 origin 上不再能快进，`main` 的 trailer 引用的旧 commit 只能通过 archive tag 找到。所以这次收尾的 push 强制更新 `upstream`，期望值写明 origin 上原来的 commit（用 `git ls-remote origin refs/heads/upstream` 查到），不依赖可能被后台 fetch 更新的远程跟踪分支；新的 archive tag 放在同一次 `--atomic` push 里，origin 上不会出现 `upstream` 已经改写、旧 commit 却找不到的状态：

  ```
  git push --atomic --force-with-lease=upstream:<origin 上原来的 upstream> origin main upstream refs/tags/upstream-archive/<日期>
  ```
- 保存镜像的主要原因是 R36：本地 commit 用上游 commit 的 hash 引用原改动，上游即使改写历史或者删库，这些 hash 在本仓库里也仍然能查到。

## 3. 处理方式规则

### 3.1 格式

规则文件取代现在的 `sync-upstream.paths`。每行一条规则：

```
# 起点：第一个纳入新流程的上游 commit 之前的位置
base       2e8b1f355

# 处理方式  上游路径模式                                   [> 本地路径 [= 覆盖层]]
follow     .chezmoiscripts/**
own        .chezmoiscripts/run_onchange_after_setup-macos-defaults.sh.tmpl
follow     dot_zshrc                                      > .chezmoitemplates/zsh/upstream.dot_zshrc
follow     .chezmoitemplates/claude/settings.json         > .chezmoitemplates/claude/upstream.settings.json
own        AGENTS.md
watch      dot_agents/skills/oracle/**
skip       **/encrypted_*
skip       **/*.test.*

# 本地自有  本地路径模式
local      .github/upstream-sync/**
local      dot_zsh/lib/**
```

- `base` 只有一行，记录起点：这个 commit 之后的上游 commit 才进入待处理列表。
- 处理方式有四个关键字：`follow` 跟随、`own` 自己维护、`watch` 观察学习、`skip` 不需要。没有被任何规则匹配的文件属于未分类（R2、R6）。
- 模式语法沿用现在清单的规则：`*` 只匹配一级路径，`**` 匹配零级或多级目录。
- 同一个文件匹配多条处理方式规则时，后面的规则生效，和 `.gitignore` 的习惯一样。
- `> 本地路径` 只用于跟随的文件，`>` 前面必须是单个路径，不能用通配符，表示上游文件复制到这个本地路径，而不是原来的路径。
- `= 覆盖层` 只能跟在 `> 本地路径` 后面，也必须是单个路径，写明引入副本的本地文件（3.2）。
- `local` 登记上游没有这个路径的本地文件（R3）。模式匹配本地路径，不是上游路径，也不参与「后面的规则生效」：上游文件要落到的本地路径（跟随的文件按 `>` 映射后的路径，其他文件按原路径）被登记时，不管处理方式规则怎么写，都不应用，prepared message 的 `Not applied` 里标为 `local`。
- 默认带两条 `skip`：上游的加密文件本项目解不开（C4），上游的测试不重复运行。
- 准备任务每次运行先校验规则文件，处理会话改过规则文件以后也要校验，再提交。以下情况是错误，准备任务停下来报错，不猜测用户的意思：
  - 关键字不是 `base`、`follow`、`own`、`watch`、`skip`、`local` 之一，或者字段数不对；`>` 用在 `follow` 以外的规则上；`=` 不在 `> 本地路径` 后面；路径里有空格。
  - `base` 不是正好一行，或者这个 commit 不在镜像分支上。
  - `>` 后面的本地路径不存在。
- 以下情况不算错误，写进报告提醒用户：
  - 某条规则在上游当前版本里一个文件都匹配不到，可能是拼错了，也可能是上游改名或删除了文件（C10）。
  - 某条规则匹配到的文件全被后面的规则改了处理方式，这条规则已经没有作用。
  - 未分类的文件（R2）。
  - 上游文件落到了 `local` 登记或 `>` 隐含登记的路径上。上游开始用这个路径，用户决定把本地文件改名，还是改登记：`local` 登记改成 `own`，隐含登记就修改对应的 `follow X > 本地路径` 规则。
  - 某条 `local` 规则在本地一个文件都匹配不到。
  - 本地文件既不是跟随文件的本地路径，也不是自己维护的文件，又没有被 `local` 登记或 `>` 隐含登记，按未登记列出。和上游观察学习、不需要或未分类的文件同名的本地文件也算。
- `upstream-sync check` 列出未分类或未登记的文件时退出码为 1，每个上游文件和本地文件都有处理方式时才通过。准备任务不因为它们停下来。

### 3.2 继承后调整

继承后调整对应 R4：本地使用上游的某个文件，只做少量修改，上游更新时继承的部分跟着更新，修改的部分保留。以 `follow dot_zshrc > .chezmoitemplates/zsh/upstream.dot_zshrc` 为例：

- 上游文件复制到 `>` 后面的副本，放在 `.chezmoitemplates/` 下，文件名加 `upstream.` 前缀。chezmoi 不部署 `.chezmoitemplates/` 里的文件，所以副本只供本地覆盖层引入。副本和其他跟随文件一样，整份接受上游改动，不能手改。
- 本地模板用 `includeTemplate` 引入副本，只叠加必要的修改。修改依赖副本里的某段内容时，先检查这段内容还在，不在就用 `fail` 报错，上游结构变化不会让修改悄悄失效。
- 本地模板部署到上游文件原来的目标。上游文件本来就按模板渲染时（文件名带 `.tmpl`，或者放在 `.chezmoitemplates/` 下），本地模板直接用这个路径，比如 `.chezmoitemplates/claude/settings.json`。上游文件不是模板时，本地模板要加 `.tmpl` 后缀才能引入副本，比如 `dot_zshrc.tmpl`；chezmoi 部署时去掉这个后缀，目标还是 `~/.zshrc`。
- 有的上游文件不经过 chezmoi 渲染，由别的程序直接读取源目录里的这个路径，比如安装脚本交给 `brew bundle` 的 `Brewfile`。这时覆盖层不能是模板，只能留在原路径上，用文件自己的格式引入副本，规则用 `= 覆盖层` 写明：`follow Brewfile > .chezmoitemplates/homebrew/upstream.Brewfile = Brewfile`。
- `follow X > 副本` 隐含登记本地覆盖层，不用另写：写了 `= 覆盖层` 时登记它；否则上游文件本来就是模板时登记本地的 `X`，不是模板时登记本地的 `X.tmpl`。效果和一条 `local` 规则相同。上游的 `X` 已经映射到副本，`X.tmpl` 上游也没有，所以这些路径不会和上游冲突。
- 带 `>` 的规则通常也被前面的通配 `follow` 规则匹配，比如 `.chezmoitemplates/claude/settings.json` 也匹配 `follow .chezmoitemplates/**`。按「后面的规则生效」，带 `>` 的规则要写在这些通配规则后面，否则上游文件会直接写到本地模板的路径上。

### 3.3 改变处理方式

- 改变处理方式就是改规则文件，单独一个 commit，原因写在 commit message 里（R8）。
- 改成跟随时，脚本直接从镜像分支复制上游当前的版本，不回头处理以前跳过的 commit（R22）。
- 从跟随改成不需要或观察学习时，删除本地对应的文件（R1）。机器上已经部署的那份列进手动步骤，由用户决定删不删。
- 上游在已有规则覆盖的目录里新增文件时，准备任务按 diff 里的新增状态识别出来，在报告里作为新文件单独提醒（R7）。准备好的 commit 照常包含这个文件，并在 message 的 `New upstream files` 里列出；处理会话遇到时必须让用户明确确认。用户不要时，加一条规则把它归入不需要，并从 commit 里去掉。apply 只在处理会话结束时发生，所以确认一定在新文件生效之前。

### 3.4 检查跟随文件和上游一致

`upstream-sync drift` 逐个比较当前 checkout 工作目录里的跟随文件和上游的期望版本，找出违反 R17 的文件，比如手改过的跟随文件或 `upstream.*` 副本，或者跳过、调整后留下的偏离。

- 期望版本按 checkout 的 HEAD 上已经记录的 `Upstream-Commit` 算。上游路径被某个待处理 commit 改过时，期望版本是第一个这样的 commit 之前的上游版本；没有待处理 commit 改它时，是镜像分支上的最新版本。这样待处理的上游改动不算偏离，`main` 上记成处理过却没应用的改动算偏离。待处理 commit 改写了已经记录的旧 commit 时（4.1），本地停在旧 commit 的状态，所以它改过的路径按两棵树里内容不同的路径算，之前的版本取旧 commit 里的版本。
- 检查的上游路径包括镜像分支最新版本里的文件、起点时的文件，以及起点之后上游 commit 改动过的路径，所以上游已经删除、本地还留着的文件也会被找出来。只检查当前规则下会应用到本地的跟随文件，按 `>` 映射到副本，落到登记路径上的不检查。
- 内容按原始字节比较，不经过 Git attributes 里的转换，文件权限也要一致。每个不一致的文件按 `content`（内容不同）、`mode`（只有权限不同）、`missing`（本地没有）或 `extra`（上游期望版本里没有，本地还有）列出，有不一致时退出码为 1。
- 只读本地的镜像分支，不先更新它。规则文件有错误时停下来报错，`check` 的提醒不重复显示。

## 4. 工单

### 4.1 分支上的 commit

工单是本地的 `upstream-sync` 分支，基于 `main`，上面是准备好、还没处理的 commit。工单分支不 push：它由 `main`、镜像分支和规则文件完全确定，换一台机器时重新运行准备任务就能得到同样的工单（R32）。

`upstream-sync` 分支只在 worktree `~/Code/worktrees/chezmoi-upstream-sync` 里检出，准备任务和处理会话都在这里操作。`~/.local/share/chezmoi` 是 chezmoi 的源目录，`chezmoi apply` 部署的是这里检出的版本，所以它始终停在 `main` 上，只用来做收尾时的合并和 apply。这样处理到一半时，任何一次 apply 都不会把没处理的改动部署出去，日常改配置也不用等同步结束。两个目录共用同一个 `.git`，会话做好的 commit 不用 push 就能在源目录里合并。

每个待处理的上游 commit 对应一个准备好的 commit，按上游的顺序排列。列上游 commit 时跳过 merge commit，只处理带实际改动的 commit，这样每个改动只处理一次。

- 内容只包含对应得到本地文件的改动：跟随的文件按规则改写路径后应用，删除和改名也一样应用（R19）。对应不到任何本地文件时，是一个空 commit。
- 作者是用户。合进 `main` 的 commit 只包含上游改动里对应得到本地文件的部分，还带着用户的中文说明和决定，不等于上游的原 commit，所以上游作者只记在 trailer 里，只写名字。
- message 保留上游的原文，后面由脚本补上改了哪些文件、哪些没改和原因、上游新增了哪些文件，最后是三行 trailer：

```
feat(claude): add statusline hook

<上游原来的 message 正文>

Applied:
  .chezmoitemplates/claude/settings.json -> .chezmoitemplates/claude/upstream.settings.json
Not applied:
  dot_config/oracle/config.toml (skip)
New upstream files:
  none

Upstream-Commit: 4a1c2e7f...
Upstream-Author: Bryan Lee
Upstream-Decision: pending
```

上游改写了已经记录进 `main` 的 commit 时（第 2 节），改写后的 commit 换了 hash，重新进入待处理列表。准备任务把它对应回被改写的旧 commit：旧 commit 记录在 `main` 的 trailer 里，本地找得到（archive tag 保留着它），不在镜像分支上，而且作者、作者邮箱、作者时间和标题都和它相同。rebase、amend 和 fixup 都保留作者和作者时间，标题一般也不变；patch-id 只能对上内容没变的 commit，而要处理的正是内容改过的那些。不在镜像分支上这个条件排除上游 cherry-pick 出的副本。几个旧 commit 都对得上时（同一个 commit 被改写过几次），取 `main` 上最近记录的那个。改了标题的 commit 对应不上，按普通 commit 准备。

对应上的 commit 不按它自己的改动应用。本地停在旧 commit 的状态，所以比较两个 commit 的整棵树，旧历史里被去掉的 commit 留下的改动也会撤回。两棵树里内容不同的每个跟随文件：本地和旧 commit 一致时换成新 commit 的版本，新 commit 里没有就删除；已经和新 commit 一致时不动；两边都不一致时列进 `Failed to apply`。message 在清单前面多一段 `Rewrites`，写明被改写的旧 commit；后面的清单列的是两棵树之间的差别，所以内容没变的改写是一个空 commit：

```
feat: run agent browsing in a separate Chrome Beta

<上游原来的 message 正文>

Rewrites:
  7d2e9b04... (recorded in main)
Applied:
  dot_local/bin/executable_chrome-agent
Not applied:
  .github/CONCEPTS.md (own)
New upstream files:
  none

Upstream-Commit: c31f5a88...
Upstream-Author: Bryan Lee
Upstream-Decision: pending
```

准备任务在后台运行，没法输入 GPG 密码，所以准备好的 commit 不签名。处理会话改写每个 commit 时会重新签名，所以合进 `main` 的 commit 都有签名。

### 4.2 状态和同步点

- 每个处理过的上游 commit，在 `main` 上都有一个带 `Upstream-Commit:` 的 commit，`Upstream-Decision:` 写明处理结果：`accepted`、`adjusted`、`combined` 或 `skipped`（R20）。
- 待处理列表等于镜像分支上起点之后的 commit，减去 `main` 上已经出现在 trailer 里的 commit。所以不按顺序处理也没有问题（R16），不需要另外的状态文件。
- 起点写在规则文件的 `base` 行（3.1）。

### 4.3 防止同时修改工单

- 处理会话在 worktree 的 detached HEAD 上做处理过的 commit，收尾前不动工单分支（6.1、6.2）。准备任务发现 worktree 不在工单分支上就报错退出，所以不会改动正在处理的工单。会话中途中断时，worktree 留在 detached HEAD 上，下一次会话开始时由用户决定继续收尾还是放弃。
- 准备任务另外用一个本地锁文件，防止两次准备任务同时运行，比如手动运行时 launchd 恰好也触发了一次。

## 5. 准备任务

### 5.1 触发

- 前几次手动运行，确认准备和报告的结果符合预期以后，再启用 launchd。
- 启用后，launchd 每天定时运行一次。电脑睡眠时错过的会在唤醒后补跑；再加上登录时运行一次，覆盖关机的情况（R29，C7）。
- 处理会话开始时先运行一次准备任务，工单总是对应最新的上游和 `main`。
- 启用 launchd 以后也可以随时手动运行。

### 5.2 步骤

1. 取得锁文件，已经有一次准备任务在运行就退出（4.3）。
2. 更新镜像分支（第 2 节）。worktree 不在工单分支上时到此结束（4.3）。
3. 工单分支不包含 `main` 时，先把它重置到 `main`。处理会话合并以后，或者在 `main` 上直接提交了规则改动以后，原来准备好的 commit 是按旧规则生成的，不能直接 rebase，所以剩下的待处理 commit 全部按当前规则重新准备。
4. 算出待处理列表（4.2），把还没准备的上游 commit 逐个准备到 `upstream-sync` 分支上（4.1）。某个 commit 应用失败时，比如它依赖一个被推迟的 commit，就生成一个说明失败原因的空 commit，交给处理会话。
5. 生成报告：
   - 脚本为每个 commit 整理出结构化数据：上游 message、diff、每个文件的处理方式、对应的上游 PR。
   - 脚本在 worktree 里分别渲染每个 commit 前后受影响的目标，算出每个 commit 对渲染结果的改动。这部分只写进本地报告。
   - `claude -p` 加载 skill，读结构化数据，写每个 commit 的中文说明和总览，按 R24 的三条标准逐个判断哪些改动要重点标出。
   - 跟随或观察学习的文件里出现新工具或新概念时，起草简报，作为一个待处理的 commit 放到分支上（R38）。
   - 报告连同本机影响写到 `~/.local/state/upstream-sync/`。

## 6. 处理会话

### 6.1 逐个决定

用户在 worktree 里启动 agent，agent 加载 skill，按总览的顺序逐个处理。处理过的 commit 做在 detached HEAD 上，起点是工单分支和 `main` 的分叉点：

| 决定 | 操作 |
|---|---|
| 接受 | 在 message 最前面加中文说明，`Upstream-Decision` 改成 `accepted`，签名 |
| 接受后调整 | 同上，改成 `adjusted`，后面加一个本地修改的 commit，理由写在 message 里 |
| 合并处理 | 几个 commit squash 成一个，附上所有上游原文和多个 `Upstream-Commit`，改成 `combined` |
| 跳过 | 去掉内容，留成空 commit，写上中文说明和理由，改成 `skipped` |
| 推迟 | 这次不处理，收尾后留在工单里 |
| 提前处理 | 先处理这一个，其余的收尾后按原来的顺序留在工单里（R16） |
| 改变处理方式 | 加一个修改规则文件的 commit，原因写在 message 里（3.3），然后照常处理。确认采用新文件也是这种情况 |

跳过一个改了跟随文件的 commit 会让文件偏离上游，违反 R17。遇到这种情况，skill 要求用户二选一：把这个文件改成自己维护，或者接受后用本地覆盖抵消。

### 6.2 收尾

一次会话结束时，处理过的那一段合进 `main`：

1. 在 `main` 上用 `git merge --no-ff` 合进处理过的那一段，merge commit 写明这次处理了哪些上游 commit。先不 push。
2. 按机器此刻的状态预览影响（R26），列出重点类别的改动（R24）和无法撤销的改动（R25）。预览有问题就撤销这次本地合并，回到分支上继续处理。预览和 apply 的范围相同：
   - 这次合并改动的文件对应的目标。
   - 会运行的脚本。软件包安装、系统设置这些改动由 `.chezmoiscripts/` 里的脚本完成，只 apply 文件不会运行它们。用 `chezmoi diff --include=scripts --exclude=encrypted` 找出会运行的脚本，其中包括内容引用了改动文件的 `run_onchange_` 脚本，比如 `Brewfile` 改了，安装软件包的脚本也会运行。和这次合并无关、但也会运行的脚本单独标出来，由用户决定这次是否运行。脚本的目标路径是 `~/.chezmoiscripts/<名字>`，可以和文件目标一起传给 chezmoi。
   - 不做整体 apply，因为整体 apply 会覆盖和这次同步无关的机器上的改动，比如手动改过、还没收进仓库的配置。所有命令都带 `--exclude=encrypted`：apply 加密文件需要解密，只能由用户来做；上游的加密文件本来就归入不需要（C4），排除它们不会漏掉同步的内容。
3. 对上一步的范围运行 `chezmoi apply --exclude=encrypted`。
4. 验证（R27）：重新生成 chezmoi 配置并渲染，和合并前对比，确认本地差异仍然生效；列出要手动做的事，比如重新运行 `chezmoi init`、重启服务、删除上游已经删掉的文件在机器上的部署结果。
5. 把 worktree 切回工单分支，运行准备任务：它把工单分支重置到合并后的 `main`，按当前规则重新准备剩下的待处理 commit（5.2）。然后把 `main` 和镜像分支一起 push 到 origin（第 2 节），接受过上游改写时连同新的 archive tag 一起强制 push。

这样每次会话处理的改动当次就生效（R21），没处理的留在工单里。每个 merge commit 对应一次会话，能看出哪些改动是同一次同步进来的。

## 7. 知识保留

- 合进 `main` 的上游 commit，message 依次是：中文说明、上游原文、改动的文件清单和 trailer（R36）。用 `git log --grep 'Upstream-Commit'` 或者 `git log -- <path>` 就能查到。
- 跳过的 commit 是空 commit，`git log -- <path>` 查不到。要用 `git log --grep '<路径>'`，从 message 的 `Not applied` 清单里找到它。
- 简报放在 `.github/docs/briefs/<工具名>.md`（R46）。

## 8. 文件位置

| 内容 | 位置 |
|---|---|
| 规则文件 | `.github/upstream-sync/rules.conf` |
| 脚本和测试 | `.github/upstream-sync/bin/`、`.github/upstream-sync/tests/` |
| 需求和设计文档 | `.github/upstream-sync/requirements.md`、`.github/upstream-sync/design.md` |
| skill | `.claude/skills/upstream-sync/SKILL.md` |
| launchd 配置 | `private_Library/LaunchAgents/` 下的 plist，由 chezmoi 部署 |
| 本地报告和准备任务的锁文件 | `~/.local/state/upstream-sync/` |
| 工单分支的 worktree | `~/Code/worktrees/chezmoi-upstream-sync` |
| 简报 | `.github/docs/briefs/` |

以 `.` 开头的路径不会被 chezmoi 部署（C1），所以规则、脚本、skill 和简报都不会出现在 `$HOME` 里。

## 9. 迁移

1. 在 GitHub 的仓库设置里关闭 GitHub Actions，放在第一次 push 镜像分支之前。
2. 在 Renovate App 的授权范围里移除本仓库，版本升级全部跟着上游走。本仓库的 Renovate 只改跟随的文件，会让它们偏离上游（R17），之后上游改同一行时，准备 commit 就会应用失败。上游的 `.github/renovate.json` 归入不需要。
3. 把 `sync-upstream.paths` 转成规则文件，起点定为 `2e8b1f355`，也就是最后一次完整同步时上游的位置：
   - 普通路径转成 `follow`。
   - `上游 > 本地` 转成带本地路径的 `follow`。本地路径在 `.github/.upstream/` 下的，原来只是参考副本：本地有对应文件的转成 `own`，比如 `AGENTS.md`；没有的转成 `watch`，比如 `.github/CONCEPTS.md`。
   - `!路径`：本地有这个文件的转成 `own`，没有的转成 `skip`。这些规则排在目录的 `follow` 后面，因为后面的规则生效。
   - 清单里没有的上游文件，逐个归入 `watch` 或 `skip`，拿不准的先归入 `skip`。
4. 核对跟随文件的起点：逐个比较本地的跟随文件和 `2e8b1f355` 时的上游版本。准备 commit 按 diff 应用上游的改动，本地文件和起点不一致，应用就会失败，或者把本地的偏离藏起来。有差异的查明来源：本地修改的，改成 `own` 或者改用继承后调整；上次没做完的同步或本仓库的 Renovate 留下的，恢复成起点的版本，让工单重新带进来。
5. 规则文件和上面的修正提交到 `main`。然后建立镜像分支，生成第一张工单，起点之后的 55 个上游 commit 都在里面。
6. 删除 `.github/.upstream/`。自己维护的文件，上游的版本以后从镜像分支查看。
7. 更新本仓库的 `AGENTS.md`，把同步清单和 `.github/.upstream/` 的说明换成新的规则文件和流程。
8. 第一张工单处理完以后，删除 `sync-upstream.sh`、`sync-upstream.paths`、外部 clone `~/Code/o-liby-dotfiles` 和 `stash@{0}`。

## 10. 已定的实施安排

- **D1** skill 放在 `.claude/skills/upstream-sync/`。agent 在沙箱里不能写这个目录，创建和修改 skill 时临时关闭沙箱。
- **D2** 前几次手动运行准备任务，跑顺以后再启用 launchd，到时候再定每天运行的时间。
- **D3** 第一张工单包含 `2e8b1f355` 之后的全部上游 commit，按积压的方式分几次处理。
