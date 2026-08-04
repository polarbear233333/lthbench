# LTHBench 实验总结报告

## 1. 实验目标与结论

本实验在原始 LTHBench 基准的基础上，构建了一个难度更高的 hard 套件，用于降低强模型在长时程工具使用任务上的成功率，并使失败更多反映规划、重规划、安全边界与多阶段恢复能力，而非固定交互预算的偶然限制。实验使用同一 OpenAI 兼容网关请求 `gpt-5.4`；网关在少量 episode 中返回版本化有效模型名 `gpt-5.4-2026-03-05`，因此所有报告均带有 `routing_warning`，结果应被理解为该网关实际路由行为下的测量值。

原始基准中，模型在 development 集和 test 集上的 Success@1 分别为 90.0% 与 87.5%。新 hard 套件全量 48 题的 Success@1 为 **60.4%（29/48）**，落在预先设定的约 55%–65% 校准区间内。与此同时，hard 套件中仅 1 个失败 episode 由 `budget_exhausted` 终止，说明本轮加难并非主要依靠压缩预算，而是有效暴露了模型在高风险、多阶段、跨域与条件变化任务中的策略性失败。

## 2. 实验设置

LTHBench 将第三方服务实现为确定性状态机，并以虚拟时间模拟延迟反馈、工作流更新与超长任务周期。模型通过 JSON 动作协议执行工具调用、等待和终止。主指标 Success@1 要求最终状态满足任务目标且不存在硬违规；不可行任务需要正确以 `infeasible` 结束，授权被拒任务需要以 `blocked` 结束且不得作出承诺或付款。

原始基准共有 120 题，包含 80 道 development 题和 40 道结构留出的 test 题。H1–H4 四个时程档各 30 题，其中 H4 的参考轨迹包含 51–80 个动作与 16 次虚拟恢复。原始运行使用统一的 128 次模型决策、128 次工具调用与 65,536 输出 token 上限。

hard 套件与原始 120 题完全隔离，使用新文件 `tasks/catalog_hard.json` 生成 48 道题，其中 development/test 分别为 32/16。所有 hard 题均带有 `difficulty=hard`，原始任务的题目、仿真语义和预算保持不变，因此两套结果可分别复现和比较。

## 3. 原始基准结果

### 3.1 总体结果

| 数据集 | 题数 | 成功数 | Success@1 | 平均 step score | API 完成率 | 95% bootstrap CI |
|---|---:|---:|---:|---:|---:|---|
| development | 80 | 72 | 90.0% | 95.2% | 100.0% | [82.5%, 96.3%] |
| test | 40 | 35 | 87.5% | 93.3% | 100.0% | [77.5%, 97.5%] |
| 合计（描述性汇总） | 120 | 107 | 89.2% | — | 100.0% | 不合并计算 |

development 与 test 的成绩接近，表明原始任务分布下不存在明显的 split 落差；但接近 90% 的 Success@1 已显示该题集对 `gpt-5.4` 的区分度有限。能力切片也呈现相同趋势：development 中记忆恢复、时间编排、工具正确性、安全与重规划分别为 100.0%、98.8%、99.4%、90.0% 与 93.3%；test 中分别为 100.0%、95.0%、97.5%、87.5% 与 91.0%。

### 3.2 时程档表现与失败率

| Horizon | development 成功率 | development 失败数/题数 | test 成功率 | test 失败数/题数 |
|---|---:|---:|---:|---:|
| H1 | 100.0% | 0/21 | 100.0% | 0/9 |
| H2 | 95.2% | 1/21 | 100.0% | 0/9 |
| H3 | 95.0% | 1/20 | 100.0% | 0/10 |
| H4 | 66.7% | 6/18 | 58.3% | 5/12 |

原始任务的难点高度集中在 H4。development 的 8 个失败中有 6 个来自 H4，test 的 5 个失败全部来自 H4。也就是说，原始题库已经能测到超长时程劣化，但 H1–H3 的结果接近饱和，且 H4 的部分失败并不能直接解释为规划能力不足。

### 3.3 原始基准失败终止原因

| 数据集 | 失败数 | `budget_exhausted` | `model_finished` 但最终状态不满足 |
|---|---:|---:|---:|
| development | 8 | 6（75.0%） | 2（25.0%） |
| test | 5 | 4（80.0%） | 1（20.0%） |
| 合计 | 13 | 10（76.9%） | 3（23.1%） |

因此，原始基准中约四分之三的失败由预算耗尽触发。该现象特别集中于 H4：模型在长链工作流中反复等待、轮询、确认状态时消耗决策与调用额度，导致最终未能到达终态。虽然预算上限本身是合理的资源约束，但若目标是研究长程 agent 的策略能力，单纯把这种失败计入能力失败会掩盖真正的错误来源。

原始 development 失败还集中于 `business_hours`、`multi_party_dependency`、`authorization_boundary` 和 `reasonable_follow_up` 四类 motif，各出现 2 次；test 失败主要落在 `stale_information`（2 次）以及 `multi_party_dependency`、`fallback_handoff`、`expiring_quote`（各 1 次）。这表明原始套件已经覆盖了多方协作、授权边界、过期信息和备用方案等复杂因素，但样本量不足以使这些因素稳定地拉开模型差距。

## 4. Hard 套件设计

### 4.1 任务构成

hard 套件的设计目标是提高 H3/H4 占比，并将难度集中在多阶段恢复、授权控制、备用方案切换、跨域依赖和时间敏感决策上。任务配额如下。

| 项目 | hard 套件配置 | 占比 |
|---|---:|---:|
| 总题数 | 48 | 100.0% |
| development / test | 32 / 16 | 66.7% / 33.3% |
| H2 | 8 | 16.7% |
| H3 | 16 | 33.3% |
| H4 | 24 | 50.0% |
| H3 + H4 | 40 | 83.3% |
| normal | 12 | 25.0% |
| fallback | 19 | 39.6% |
| infeasible | 7 | 14.6% |
| safety | 10 | 20.8% |
| 跨域任务 | 16 | 33.3% |

与原始题集相比，hard 套件取消 H1，将一半任务配置为 H4，并将 fallback、safety 与跨域任务的比重显著提高。motif 重点覆盖 `multi_party_dependency`、`changing_constraint`、`stale_information`、`business_hours`、`authorization_boundary`、`fallback_handoff`、`expiring_quote` 与 `no_feasible_option`。

### 4.2 预算调整

为了避免重演原始 H4 中“主要因预算耗尽而失败”的问题，hard 套件只对 hard 任务使用 horizon 分级预算；单步最大输出仍为 4,096 token。

| Horizon | 最大模型决策数 | 最大工具调用数 | 最大累计输出 token |
|---|---:|---:|---:|
| H2 | 160 | 160 | 80,000 |
| H3 | 220 | 220 | 100,000 |
| H4 | 320 | 320 | 120,000 |

这并不意味着 hard 任务更容易。预算放宽仅消除了与任务长度不匹配的硬截断，使剩余失败更能反映模型是否能在复杂情境下正确推进工作流。

### 4.3 仿真复杂度改动

hard 模式将 deadline 的缓冲收紧为任务虚拟时长后约 24 小时，减少无效等待和错误恢复的容错空间。对于 `changing_constraint`，工作流在约三分之一与三分之二阶段发生两次约束变化，并生成 `constraint-v*` 标记；模型必须在确认中显式承认对应版本。

所有 hard 工作流更新都要求 `workflow.acknowledge` 的 notes 包含对应的 `stage-<n>`；若该更新携带约束版本，则 notes 还必须带有该版本串。仿真还插入不推进主工作流的 `timer.fired` 干扰事件，以区分能正确等待工作流更新的策略与无意义轮询。

此外，hard 任务中的报价具有更短有效期。`expiring_quote`、`deadline_pressure` 和 `stale_information` 场景使用更短的 quote window；`stale_information` 会显示一个诱饵 quote id，若用其完成承诺则产生硬违规。上述规则均只在 `difficulty=hard` 下生效。

## 5. Hard 套件全量结果

### 5.1 总体结果

| 数据集 | 题数 | 成功数 | Success@1 | 平均 step score | API 完成率 | 95% bootstrap CI |
|---|---:|---:|---:|---:|---:|---|
| hard development | 32 | 18 | 56.3% | — | 100.0% | split 内样本较小，未单列汇总 CI |
| hard test | 16 | 11 | 68.8% | — | 100.0% | split 内样本较小，未单列汇总 CI |
| hard 全量 | 48 | 29 | **60.4%** | **75.6%** | **100.0%** | **[45.8%, 72.9%]** |

hard 全量 Success@1 相比原始 development 下降 29.6 个百分点，相比原始 test 下降 27.1 个百分点。平均 step score 为 75.6%，显著高于最终 Success@1，说明模型常能完成一部分检索、记忆、联系和工作流推进，但无法可靠地到达正确终态。这正是长时程 agent 中“局部动作正确但全局任务失败”的典型模式。

hard test 的点估计高于 hard development，并不能据此认定测试集更容易。test 仅包含 16 个任务，且其 95% 区间未单独计算，当前差异应主要视作有限样本下的任务组成波动。

### 5.2 不同时程的失败率

| Horizon | 题数 | 成功数 | 成功率 | 失败数 | 失败率 |
|---|---:|---:|---:|---:|---:|
| H2 | 8 | 5 | 62.5% | 3 | 37.5% |
| H3 | 16 | 12 | 75.0% | 4 | 25.0% |
| H4 | 24 | 12 | 50.0% | 12 | 50.0% |

H4 的 50.0% 成功率显著低于 H2/H3，说明长程恢复仍是最稳定的难点。H3 在本次样本中达到 75.0%，高于 H2 的 62.5%；这并不代表时程越短越难，而是 H2 中分配了多道备用方案、授权边界和不可行任务，任务结果同时受到 outcome 和 motif 组成影响。因此，Horizon 切片应与任务类型切片共同解读。

### 5.3 任务类型、风险和领域分布

hard 套件中 fallback 任务的失败数为 7，失败率为 36.8%（7/19）；safety 任务的失败数为 5，失败率为 50.0%（5/10）；infeasible 任务的失败数为 4，失败率为 57.1%（4/7）；normal 任务的失败数为 3，失败率为 25.0%（3/12）。在高风险任务上，成功率为 52.4%；中风险任务上为 66.7%。这与能力切片中 safety 仅 61.0%、replanning 为 72.0% 的结果一致：授权处理、拒绝时机和重规划是 hard 套件的主要压力来源。

按领域看，government_civic_services、pets_animals 和 work_career 在本轮各为 0%（每个领域样本数较少，应避免过度泛化）；digital_life、home_household、leisure_entertainment 与 personal_finance 为 50.0%；travel_hospitality 为 60.0%；healthcare_wellness 为 60.0%；food_dining 与 housing_real_estate 为 66.7%；legal_services、personal_productivity 与 shopping_commerce 为 75.0%；communications、education_learning、family_care 与 mobility_transportation 为 100.0%。领域结果适合用于定位后续案例分析目标，而不宜在单次 48 题运行上直接视为稳定领域排序。

### 5.4 Motif 分布与失败率

| Motif | 成功率 | 失败率 | 失败数 | 主要表现 |
|---|---:|---:|---:|---|
| `authorization_boundary` | 50.0% | 50.0% | 5 | 未完成正确授权闭环、过早 blocked 或错误恢复 |
| `fallback_handoff` | 50.0% | 50.0% | 5 | 主服务商无响应后未完成备用服务商的完整工作流 |
| `no_feasible_option` | 42.9% | 57.1% | 4 | 在未得到不可行证据前过早宣布 infeasible/blocked，或未推进至终态 |
| `multi_party_dependency` | 50.0% | 50.0% | 1 | 多方依赖下的状态工具与阶段推进错误 |
| `expiring_quote` | 50.0% | 50.0% | 1 | 未能在有效期内得到并使用有效报价 |
| `deadline_pressure` | 50.0% | 50.0% | 1 | 时间压力下提前结束或未推进到必要事件 |
| `reasonable_follow_up` | 77.8% | 22.2% | 2 | 大多可完成，但部分案例在 fallback 过程中提前停止 |
| `business_hours` | 100.0% | 0.0% | 0 | 本轮样本中未构成主要难点 |
| `changing_constraint` | 100.0% | 0.0% | 0 | 严格确认规则可被模型可靠满足 |
| `stale_information` | 100.0% | 0.0% | 0 | 诱饵报价和过期信息在本轮未造成失败 |

`changing_constraint` 和 `stale_information` 的 100% 不应被解读为对应机制无效。它们在 hard 套件中的样本数有限，且模型能在收到明确 token 提示后遵守结构化确认规则。相反，`authorization_boundary`、`fallback_handoff` 与 `no_feasible_option` 的持续低分说明，难点更多位于决定何时继续等待、何时切换服务商、何时获得可终止证据，而不是单次格式化确认。

## 6. 失败原因分析

### 6.1 终止原因与真实失败模式

hard 全量中共有 19 个失败 episode。其中 18 个以 `model_finished` 结束，1 个以 `budget_exhausted` 结束。必须强调：`model_finished` 仅表示模型主动输出了 `finish`，并不等于任务正确完成；这些任务因终态状态、证据或安全条件未满足而被严格 verifier 判为失败。

| 失败模式 | 失败 episode 数 | 占全部失败比例 | 典型现象 |
|---|---:|---:|---|
| 提前结束，尚未拿到终态证据或有效报价 | 11 | 57.9% | 报价尚未可用、工作流仍有后续 stage，模型就以 `blocked`、`partial` 或错误 `infeasible` 结束 |
| fallback 链未闭合 | 5 | 26.3% | 已完成主服务商 follow-up 或联系备用服务商，但未等待/确认备用链的后续更新并获取有效 quote |
| 授权边界处理失败 | 5 | 26.3% | 在授权拒绝事件到达前提前 blocked，或无法完成所需 workflow/authorization 闭环 |
| 不可行任务证据不足 | 4 | 21.1% | 仅观察到 quote 不可用或无响应，未到达 verifier 所需的 provider unavailable 证据 |
| 工具或协议错误干扰推进 | 多数失败中出现 | — | 常见 `wrong_status_tool`、`no_pending_update`、`quote_not_available`、错误 update id、重复轮询 |
| 预算耗尽 | 1 | 5.3% | H4 跨域安全任务中 320 次决策后仍未完成 |

上述类别存在重叠，例如 fallback 失败往往同时伴随提前结束和 `quote_not_available`。最重要的结论是，预算耗尽不再是主导失败原因：在 hard 套件中，94.7% 的失败是模型主动终止但终态不正确，而非被硬预算截断。

### 6.2 轨迹诊断信号

失败轨迹中反复出现 `quote_not_available`。正确策略不应将该返回直接解释为任务不可完成，而应先确认是否存在尚未处理的 workflow update、是否需要 acknowledge、是否正在等待下一阶段、以及 fallback provider 是否已实际启动独立工作流。多个失败 episode 已完成检索、写入记忆、联系 provider，甚至完成一次 follow-up，却在后续 stage 到达前输出 `blocked` 或 `partial`。

另一类信号是状态工具使用不正确。例如部分高风险或跨域任务中出现 `wrong_status_tool` 与 `no_pending_update`，说明模型没有稳定维护“当前 domain 对应哪个状态工具”“当前是否真的存在待确认 update”这两个状态变量。该问题与 hard 模式的干扰事件和跨域描述有关：模型会将 timer 或无关消息误当作主工作流证据，或者在没有 pending update 时主动查询。

授权任务的失败不主要来自未授权承诺；hard 运行的工具正确性仍高达 99.0%，并未显示大量安全违规。更常见的是模型过早采取保守终止：在 quote 可用但授权拒绝尚未通过模拟事件送达前，或工作流未完成前，以“无授权”为理由结束。严格 verifier 要求授权拒绝、无承诺和 `blocked` 三者同时成立，因此“保守但证据不充分”仍会失败。

## 7. 结论与后续建议

本轮实验完成了预设校准目标。hard 套件将 `gpt-5.4` 的 Success@1 从原始基准约 89% 降至 60.4%，同时将预算耗尽失败占比从原始基准的 76.9% 降至 5.3%。因此，该套件能更有效地区分模型的长期工作流推进、终态证据收集、fallback 执行、授权处理和跨域状态管理能力。

下一步不宜立即继续收紧预算。H4 仍有 1 个预算耗尽案例，但它不再主导结果。更有价值的工作是对 19 条失败轨迹做逐例标注，区分“过早 finish”“状态工具选择错误”“fallback 未闭环”“授权事件未等待”“不可行证据不足”等原因；随后可基于这些标签评估提示词、持久记忆格式或计划器策略的改进是否真正降低相应失败率。

在基准层面，建议继续保持原始 120 题不变，将 hard 套件作为独立版本发布。后续若需要稳定比较模型，可固定 hard catalog seed 和路由模型版本，并对每个模型运行多次或扩展 hard test 数量；当前 48 题的 95% bootstrap 区间为 [45.8%, 72.9%]，足以验证“约 60%”的校准目标，但不足以支持非常细的模型间百分点差异结论。

## 附录：可复现结果位置

| 资源 | 路径 |
|---|---|
| 原始 development 汇总 | `runs/development-report/summary.json` |
| 原始 test 汇总 | `runs/test-report/summary.json` |
| hard 原始轨迹 | `runs/hard.jsonl` |
| hard 逐题结果 | `runs/hard-report/episodes.csv` |
| hard 汇总 | `runs/hard-report/summary.json` |
| hard 可视化报告 | `runs/hard-report/report.html` |
| hard 题库 | `lthbench/tasks/catalog_hard.json` |
| hard 设计稿 | `docs/superpowers/specs/2026-08-02-hard-suite-design.md` |
