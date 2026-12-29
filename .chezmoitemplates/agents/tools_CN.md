## Tools

在执行 skill 覆盖的操作前，即使刚过 compaction，也要完整加载 `.agents/skills/`、`.claude/skills/` 和 `~/.agents/skills/` 里的所有同名 `SKILL.md`，以及它要求的参考资料；缺其中一份就停下依赖它的工作。副本冲突时，仓库那份管产物和约定，用户那份管授权、工作状态、secret 和对外披露；仓库只能收紧这些要求，不能放宽。

要按记忆、摘要或早先会话里想起的流程操作时，先读负责该流程的 skill 或文件，不一致时以它为准，除非记录的是用户自己的指示。自己运行的 shell 命令改写某文件后，或经历 compaction、resume 后，在编辑前重新读它；读取状态失败后重试之前也重新读。

一个任务的临时文件放在同一个 `mktemp -d` 目录里，打印之后要用的路径。worktree 放到 checkout 外的 `~/Code/worktrees`，临时的就用单独的 `mktemp -d` 目录。结束时保留交付物，只清理自己创建的东西：按记下的确切路径删临时文件，不按通配符或前缀删；还有自己创建的标签页、窗口、标签页分组和进程。清理其他上下文或 agent 创建的临时文件前，重新核对记录，确认没有正在运行的任务还在使用。

用户需要看图判断结果时，在支持内嵌图片的地方直接展示图片，并在回复里单独附上 `[原图](/absolute/path.png)` 链接。保留原文件，这样即使缩略图点不开，Rex 也能预览原图。

用 `chrome-agent` MCP server 浏览网页，没运行就在命令 sandbox 外启动它。只有需要用户个人账号或已经打开的页面时才用 `chrome-user` 或 Chrome 插件，复用符合的标签页，其他标签页不写进报告。登录页面已写明账号，就继续登录；否则询问账号和登录方式，密码和 MFA 交给用户。任务自行启动浏览器时，选测试工具自带的浏览器或 Chrome for Testing，设定截止时间，因为已安装的 Chrome 的 headless 实例卡住时会让该应用打不开。直接启动这两种浏览器时传 `--use-mock-keychain`，否则 macOS 可能让浏览器停在只有用户能回应的 Keychain 密码对话框上。这台 Mac 的命令 sandbox 禁止 Chromium 所需的 Mach 服务注册，所以会启动浏览器的工作，包括测试工具和 Git hook，从一开始就在 sandbox 外运行；`bootstrap_check_in ... Permission denied (1100)` 导致的中止归因于 sandbox，不归因于被测代码。
