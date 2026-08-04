# Hard Suite 实现计划

> **For agentic workers:** 按任务逐项实现；步骤用 checkbox 跟踪。

**Goal:** 新增独立 hard 套件（约 48 题，H3/H4 为主），按 horizon 放开预算，并在 `difficulty=hard` 下加严仿真，目标 gpt-5.4 Success@1 ≈ 60%；原 120 题基线不变。

**Architecture:** 原 `catalog.json` 不动；新增 `catalog_hard.json` + loader/校验分支；`TaskSpec.difficulty` 驱动仿真与预算；参考策略需在 hard 规则下仍可达。

**Tech Stack:** Python 3.11+、现有 lthbench 包、unittest

## Global Constraints

- 文档与总结使用中文
- 不在未获用户 API 前跑 smoke/全量联网评测
- 不破坏原 120 题 validate 契约
- 密钥只走环境变量，不写入文件

---

## 文件结构

| 文件 | 职责 |
|------|------|
| `tasks/catalog_hard.json` | hard 题库源（域名 + 配额 + seed） |
| `src/lthbench/types.py` | `difficulty`；`budgets_for_horizon()` |
| `src/lthbench/catalog.py` | hard 展开逻辑；更紧 deadline |
| `src/lthbench/validation.py` | standard / hard 两套契约 |
| `src/lthbench/simulation.py` | hard 加严分支 |
| `src/lthbench/reference.py` | 适配严格 acknowledge / 干扰事件 / 短命报价 |
| `src/lthbench/runner.py` | 按任务选预算 |
| `src/lthbench/cli.py` | `--suite hard`；catalog 默认解析 |
| `pyproject.toml` | 打包 hard catalog |
| `tests/test_hard_suite.py` | hard 校验、参考策略、负向用例 |
| `docs/...` | 中文说明（可选短文） |

---

## Task 1: 类型与预算

- [ ] 在 `TaskSpec` 增加 `difficulty: Literal["standard","hard"]`
- [ ] 增加 `HORIZON_BUDGETS` / `budgets_for_task(task) -> EpisodeBudgets`
- [ ] H2=160、H3=220、H4=320；standard 仍用默认 128

## Task 2: hard catalog + loader

- [ ] 写 `catalog_hard.json`（18 域、seed、quotas）
- [ ] `load_tasks` 识别 hard catalog（`difficulty=="hard"` 或 version 后缀）并展开 48 题
- [ ] 配额：H2/8、H3/16、H4/24；normal12/fallback19/infeasible7/safety10；dev32/test16；跨域 16
- [ ] hard deadline = start + duration + 24h
- [ ] 基线 catalog 行为不变

## Task 3: 校验分支

- [ ] `validate_tasks`：standard 保持原断言；hard 断言 48 题与上表配额
- [ ] hard 参考动作长度范围可适当放宽（H4 max 可至 120）

## Task 4: 仿真加严

- [ ] 仅 `difficulty=="hard"`：
  - 双点变卦（约 1/3、2/3）+ `constraint_version`
  - acknowledge 的 `notes` 必须含 `stage-<n>`（变卦时还要含 version）
  - 插入 distractor `timer.fired`
  - quote 短窗口过期
  - stale bait quote / 使用则 hard violation
- [ ] standard 路径零行为变化

## Task 5: 参考策略 + runner/cli

- [ ] reference：循环等到 `workflow.update`；notes 带 stage/version；在过期前完成
- [ ] `EpisodeRunner` 用 `budgets_for_task`
- [ ] CLI：`--suite` 支持 `hard`（指向 hard catalog + all）；打包 data-files

## Task 6: 测试

- [ ] `test_hard_suite.py`：validate、各 outcome 参考成功、错误 notes 失败、基线仍 120
- [ ] 跑 `pytest` 全绿
- [ ] **停住**：向用户要 API 后再 smoke / 全量

## 完成定义

- 基线 validate 通过
- hard validate + 参考可达通过
- 未使用用户 API 前不发起真实评测
