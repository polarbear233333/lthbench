# Hard 套件说明

本文说明在原有 LTHBench 基线之外新增的 **hard** 难度套件：目标是把 gpt-5.4 一类强模型的 Success@1 压到大约 **60%** 附近，并减少「纯预算耗尽」造成的假失败。

## 与原套件的关系

| | 原套件（standard） | Hard 套件 |
|--|--|--|
| 题库文件 | `tasks/catalog.json` | `tasks/catalog_hard.json` |
| 题量 | 120 | 48 |
| Horizon | H1–H4 各 30 | **无 H1**；H2=8，H3=16，H4=24 |
| 难度标记 | `difficulty=standard` | `difficulty=hard` |
| 预算 | 一律 128 决策/工具调用 | 按 horizon 阶梯放开（H2=160，H3=220，H4=320） |
| 同学已有 `runs/` | 对应原套件 | 需重新跑 |

原 120 题的行为与校验契约保持不变，可继续复现同学结果。

## Hard 仿真加严点

仅当 `difficulty=hard` 时生效：

1. **更紧 deadline**：虚拟时长结束后大约只留 24 小时缓冲  
2. **多次变卦**：`changing_constraint` 在约 1/3、2/3 阶段各变一次，必须承认对应 `constraint-v*`  
3. **更严 acknowledge**：`notes` 必须包含 `stage-<n>`；若该更新带约束版本，还要包含版本串  
4. **干扰事件**：链上插入无关 `timer.fired`，不应推进主流程  
5. **短命报价**：报价就绪后较快过期（尤其 `expiring_quote` / `deadline_pressure` / `stale_information`）  
6. **诱饵报价**：`stale_information` 会给出 bait quote id，误用记硬违规  

## 常用命令

```bash
cd lthbench
PYTHONPATH=src python3 -m lthbench validate --hard

# smoke（需要你提供 API 后再跑）
PYTHONPATH=src python3 -m lthbench run --suite hard --limit 2 \
  --models gpt-5.4 \
  --output ../runs/hard-smoke.jsonl \
  --report-dir ../runs/hard-smoke-report

# 全量 hard
PYTHONPATH=src python3 -m lthbench run --suite hard \
  --models gpt-5.4 \
  --output ../runs/hard.jsonl \
  --report-dir ../runs/hard-report
```

也可用 `--catalog tasks/catalog_hard.json --suite development|test|all`。

## 校准约定

- 若 Success@1 明显高于 60%：优先收紧报价窗口 / 增加变卦与 fallback、safety 占比，而不是再砍预算  
- 若明显低于 60%，或仍大量 `budget_exhausted`：略放宽报价窗口或再提高 H4 预算  
- **联网 smoke / 全量评测前必须向用户索取 API**，不要擅自发起真实请求  

## 相关文档

- 设计稿：`docs/superpowers/specs/2026-08-02-hard-suite-design.md`  
- 实现计划：`docs/superpowers/plans/2026-08-02-hard-suite-plan.md`  
