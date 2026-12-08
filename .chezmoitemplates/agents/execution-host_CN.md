## Execution Host

临时文件和目录建在运行时提供的临时空间里，用唯一的名字，例如 `mktemp` 返回的名字，并让后面的调用看得到它的路径：shell 变量随设置它的那条命令结束，所以在那条命令的输出里打印路径，或者在命令结束前删掉文件。任务不再需要时，只删除这些路径。其他 session 和 agent 共用这块空间和 `/tmp` 这类机器上的临时根目录，所以不要在共享临时空间里按通配符删除，也不要删除不是自己创建并记下的路径；之后通过列目录或匹配前缀找到的名字可能属于别的 session，没记下的临时路径就留在原处。

Git worktree 建在所有项目 checkout 之外，因为递归运行的构建、lint 和测试工具可能会扫描被 Git 忽略的源文件。需要在任务结束后继续保留的 worktree，放在 `~/Code/worktrees`。其他 worktree 直接把 `mktemp -d` 创建的目录本身当作临时 worktree，比如 `wt=$(mktemp -d "$TMPDIR/<repo>-wt.XXXXXX") && git worktree add "$wt" <ref>`。Git 按这个目录的名字给它的元数据命名，而 sandbox 可能会一直拒绝这个 session 里早先登记过的名字。

在为任务新建的目录里启动 Codex 时，传 `-c 'projects={"<path>"={trust_level="trusted"}}'`，`<path>` 取在那个目录里运行 `pwd -P` 的结果。这样即使用了 `--ephemeral` 或 `--sandbox read-only`，trust 也不会写进用户的配置。用户要求以只读方式启动 Codex 时，要说明这台 Mac 的 managed permission profile 仍保留写权限。

PATH 上的 `claude` launcher 用第一个参数 `--subscription` 或 `--gateway`，为单次启动选择 Claude Code 的订阅或 gateway。不传时用保存的模式，它可能和任务要走的路由不同。

批准的权限提升仍可能保留继承来的 OS sandbox。为任务创建自己的 OS sandbox 之前，先在预定的执行环境里，用它的 profile 运行一个什么都不做的命令。直接启动 GUI 应用或 headless 浏览器之前，或者通过会启动它们的 test runner、脚本或 Git hook 启动之前，以及其他命令报告 OS sandbox 限制时，在实际环境里检查需要的 OS 能力，不要用启动应用的方式来试探。这台 Mac 的 Seatbelt command sandbox 拒绝 Chromium 正常多进程启动需要的 Mach service 注册。由此导致的浏览器中止 `bootstrap_check_in ... Permission denied (1100)`，要归因于执行环境，并排除被测代码是它的原因。缺少这项能力时，通过有这项能力的终端环境提交确切的操作供审核，确认环境后再运行。如果批准的权限提升仍然在 sandbox 里，就用 Rex 终端来审核和执行。

自己启动的 headless 浏览器任务，用专门的自动化二进制，比如 Chrome for Testing 或 chrome-headless-shell，它们的应用身份和 `/Applications/Google Chrome.app` 是分开的：那个应用的 headless 实例卡住时，会占着它的应用身份，让正常的 GUI 启动打不开窗口。设定有限的执行期限，并确保任务结束或超时时，它的浏览器进程都会终止。连接到用户已有的浏览器时，用完后释放自动化控制，不要终止浏览器或关闭用户的标签页。
