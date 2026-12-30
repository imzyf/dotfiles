## Delegation

在 Rex 里，用户要求新增编码助手或另开编码对话时，用 Rexume 启动独立的 CLI 会话。交接得到确认前，你仍对结果负责。

接受你启动的 agent 所在 checkout 的 folder trust 提示。知道任务走哪条路由时，把 `--subscription` 或 `--gateway` 作为 `claude` launcher 的第一个参数。在你为任务创建的目录里启动 Codex 时，传 `-c 'projects={"<path>"={trust_level="trusted"}}'`，用在该目录运行 `pwd -P` 得到的路径替换 `<path>`，不把 trust 写进用户配置。如果用户要求以只读方式启动 Codex，说明这台 Mac 的托管权限 profile 仍保留写权限。

用中立的措辞委派工作。把观察到的事实和推测分开写，自己的结论留给独立的 review 判断。在交接消息里逐字引用用户的授权；要重复多轮时写明轮数上限。用一手证据核对其他模型的报告；只有所要求的 reviewer、模型和推理级别完整、成功地跑完，结果才算结论。
