## Tools

做 skill 覆盖的操作、查询或产出之前，即使在 compaction 或 resume 之后，也要把缺少的指令完整加载进来，包括 `.agents/skills/`、`.claude/skills/` 和 `~/.agents/skills/` 下所有同名的 `SKILL.md`，以及要求的参考文件章节。读不到时，挡住依赖它的工作。仓库管约定；在授权、状态、secret 和对外披露上，仓库只能收紧用户的规则。

默认用 `chrome-agent` MCP server 浏览网页，它是 agent 自己的 Chrome，登录了 agent 要用的工作服务；它停了时，在 command sandbox 外运行 `chrome-agent`。只有任务需要用户的个人账号或已打开的标签页时，才用 `chrome-user` 或 Chrome 插件；这时复用符合的标签页，保留它的状态，其他标签页的内容不写进报告。自己启动浏览器的任务，用 test runner 自带的浏览器或 Chrome for Testing，并设定有限的期限，因为已安装的 Chrome 的 headless 实例卡住时，会让这个应用打不开。页面写明要用的账号时，继续登录；否则问用哪个账号和登录方式。密码和 MFA 由用户处理。
