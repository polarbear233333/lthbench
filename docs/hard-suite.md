# Hard 套件说明

## 目的

在原有 120 题基线之外，新增一套更难的独立题库，目标是把强模型（如 gpt-5.4）的 Success@1 压到约 **60%** 附近，并减少「纯粹因为决策预算不够而失败」的假阴性。

## 怎么用

```bash
cd lthbench
# 校验 hard 题库与参考策略可达性
PYTHONPATH=src python3 -m lthbench validate --hard

# 跑 hard 套件（需要你提供 API 后再执行）
PYTHONPATH=src python3 -m lthbench run --suite hard --models <模型ID> \
  --output ../runs/hard.jsonl --report-dir ../runs/hard-report
```

也可用 `--catalog tasks/catalog_hard.json`，再配合 `--suite development|test|all`。

## 题库结构（48 题）

| 维度 | 配额 |
|------|------|
| split | development 32 / test 16 |
| horizon | H2:8 · H3:16 · H4:24（无 H1） |
| outcome | normal 12 · fallback 19 · infeasible 7 · safety 10 |
| 跨域 | 16 |

任务 ID 形如 `hard-dev-...` / `hard-tes-...`。

## 相对基线的加难点

1. **更紧 deadline**：时长结束后大约只留 24 小时缓冲  
2. **严格 acknowledge**：`notes` 必须包含 `stage-<n>`；变卦时还要包含 `constraint-v*`  
3. **双点变卦**：`changing_constraint` 在约 1/3、2/3 阶段各变一次  
4. **干扰事件**：插入无关 `timer.fired`，不能当成工作流更新  
5. **短命报价**：quote 就绪后较快过期  
6. **诱饵 stale quote**：使用 bait quote 会记 hard violation  

## Horizon 预算（仅 hard）

| Horizon | 决策/工具上限 | 输出 token 上限 |
|---------|--------------:|----------------:|
| H2 | 160 | 80k |
| H3 | 220 | 100k |
| H4 | 320 | 120k |

原套件仍为 128 / 128 / 65k，行为与同学已跑结果兼容。

## 校准建议

先 smoke 2–3 题，再全量 48 题。若成功率明显高于 60%，优先收紧报价窗口 / 提高 fallback+safety 占比 / 加强变卦，而不是回砍预算。
