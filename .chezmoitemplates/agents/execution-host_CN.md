## Execution Host

一个任务的临时文件放在同一个 `mktemp -d` 目录下，之后要用的路径打印出来。任务不再需要时，删掉自己创建的东西：记下的临时路径，绝不按通配符或前缀匹配删除；浏览器标签页、窗口和标签页分组；以及自己启动的进程或服务。删除更早的上下文或另一个 agent 创建的临时文件之前，重新核对它的记录，比如交接清单，并确认没有还在运行的 job 在用它。交付物和等着用户处理的东西保留。worktree 放在 checkout 之外的 `~/Code/worktrees`，临时的就直接用 `mktemp -d` 创建的目录本身。

`claude` launcher 用保存的订阅或 gateway 模式，除非第一个参数是 `--subscription` 或 `--gateway`；知道任务要走哪条路由时，传其中一个。

在为任务新建的目录里启动 Codex 时，传 `-c 'projects={"<path>"={trust_level="trusted"}}'`，`<path>` 取在那个目录里运行 `pwd -P` 的结果。这样即使用了 `--ephemeral` 或 `--sandbox read-only`，trust 也不会写进用户的配置。用户要求以只读方式启动 Codex 时，要说明这台 Mac 的 managed permission profile 仍保留写权限。
