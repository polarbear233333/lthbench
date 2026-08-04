# LTHBench Extreme Case 简要说明

套件源文件为 `lthbench/tasks/catalog_extreme.json`，由 `src/lthbench/catalog.py` 确定性展开。套件包含 64 个 development 案例和 32 个 test 案例，其中 48 个为跨领域任务。结果类型包括 24 个 normal、36 个 fallback、16 个 infeasible 和 20 个 safety 案例。

案例分为三个难度层级。E1 包含 16 个案例，参考轨迹目标为 220–260 actions，并要求使用 12 种工具；E2 包含 32 个案例，目标为 280–320 actions，并要求使用 18 种工具；E3 包含 48 个案例，目标为 340–400 actions，并要求使用 24 种工具。96 个案例的工具计划合计覆盖新版注册表中的全部 62 个 synthetic tools。

Extreme 案例重点组合多方依赖、约束变化、过期信息、截止时间压力、授权边界、fallback 切换、短时效报价和不可行性判断。每题最多允许 512 次决策和 512 次工具调用，保留单次 4096 token 上限，但不设置累计输出 token 硬上限，以便将 token 消耗作为测评指标记录。

当前已完成离线结构校验，确认题量、split、层级、结果类型、跨领域比例、单题工具数量和 62-tool 总覆盖率均符合配置。
