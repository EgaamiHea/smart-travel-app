"""Ralph 可续跑执行器：状态落盘、硬校验、停止谓词、离线 demo。

本仓适配（相对参考骨架）：
- 探针产物只写 run 目录沙箱（artifacts/inbox/），不碰真实 tests/、不切 git 分支；
- 校验复用 qa_hooks 单一实现（沙箱文件按 tests/ 虚拟路径过钩子）；
- ledger 为 ledger.jsonl 只追加；heal 连续失败 ≤2 次，第 3 次标 needs-human。
"""