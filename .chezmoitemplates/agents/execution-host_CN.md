## Execution Host

一个任务的临时文件和目录都放在运行时提供的临时空间里的同一个唯一目录下，比如 `mktemp -d` 创建的目录。让后面的调用能找到每个路径：shell 变量随设置它的那条命令结束，所以在那条命令的输出里打印路径，或者在命令结束前删掉文件。任务不再需要时，删掉自己创建的东西：确切记下的临时路径、浏览器标签页、窗口和标签页分组，以及自己启动的进程或服务。交付物和等着用户处理的东西保留。其他 session 和 agent 共用这块空间及 `/tmp` 这类机器上的临时根目录，绝不在共享临时空间里按通配符或前缀删除，只删除自己创建并记下的路径，或者记录里交接给你的路径；之后通过列目录或匹配前缀找到的名字可能属于别的 session，留在原处。删除更早的上下文或另一个 agent 创建的临时文件之前，重新核对它的记录，比如交接清单，并确认没有还在运行的 job 在用它。

Git worktree 建在所有项目 checkout 之外，因为递归运行的构建、lint 和测试工具可能会扫描被 Git 忽略的源文件。需要在任务结束后继续保留的 worktree，放在 `~/Code/worktrees`。其他 worktree 直接把 `mktemp -d` 创建的目录本身当作临时 worktree，比如 `wt=$(mktemp -d "$TMPDIR/<repo>-wt.XXXXXX") && git worktree add "$wt" <ref>`。Git 按这个目录的名字给它的元数据命名，而 sandbox 可能会一直拒绝这个 session 里早先登记过的名字。

在为任务新建的目录里启动 Codex 时，传 `-c 'projects={"<path>"={trust_level="trusted"}}'`，`<path>` 取在那个目录里运行 `pwd -P` 的结果。这样即使用了 `--ephemeral` 或 `--sandbox read-only`，trust 也不会写进用户的配置。用户要求以只读方式启动 Codex 时，要说明这台 Mac 的 managed permission profile 仍保留写权限。

PATH 上的 `claude` launcher 用第一个参数 `--subscription` 或 `--gateway`，为单次启动选择 Claude Code 的订阅或 gateway。不传时用保存的模式，它可能和任务要走的路由不同，所以知道任务要走哪条路由时，传其中一个。

批准的权限提升仍可能保留继承来的 OS sandbox。为任务创建自己的 OS sandbox 之前，先在预定的执行环境里，用它的 profile 运行一个什么都不做的命令。直接启动 GUI 应用或 headless 浏览器之前，或者通过会启动它们的 test runner、脚本或 Git hook 启动之前，以及其他命令报告 OS sandbox 限制时，在实际环境里检查需要的 OS 能力，不要用启动应用的方式来试探。这台 Mac 的 Seatbelt command sandbox 拒绝 Chromium 正常多进程启动需要的 Mach service 注册。由此导致的浏览器中止 `bootstrap_check_in ... Permission denied (1100)`，要归因于执行环境，并排除被测代码是它的原因。缺少这项能力时，通过有这项能力的终端环境提交确切的操作供审核，确认环境后再运行。

自己启动浏览器的任务，用 test runner 自带的浏览器或 Chrome for Testing，它们的应用身份和 `/Applications/Google Chrome.app` 是分开的：Google Chrome 的 headless 实例卡住时，会占着它的应用身份，让正常的 GUI 启动打不开窗口。设定有限的执行期限，并确保任务结束或超时时，它的浏览器进程都会终止。连接到用户已有的浏览器时，用完后释放自动化控制，不要终止浏览器或关闭用户的标签页。
