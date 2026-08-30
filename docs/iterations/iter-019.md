# Iteration 019 — state-audit-dynamic-v2

## 元信息

- Status: accepted
- Branch: iteration/019-state-audit-dynamic-v2
- Parent commit: 1de273c453fa4253fd0283b5bd7eedd234cd7d3b
- Started at: 2026-08-30T04:30:49.320073+00:00
- Finished at: 2026-08-30T05:09:48.090935+00:00
- Result: experiments/results/iter-019.json
- Gate report: experiments/results/iter-019-gate.json
- Agent mode: `off`
- Agent model: none (deterministic path)
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

当前 0.935563 分只由已经反复分析的公开 200 会话支持，无法说明对未消费目标和新
措辞的泛化能力。现有评测只记录最终 hit/rank/turn，不记录每轮模拟用户本想表达的
`intended_state` 与 Agent 实际写入的 `agent_state`，因此 category、must、prefer、
exclude、override、no-preference 的解析错误会被最终召回结果掩盖。仓库也没有官方
比例的 comparison v2 或四场景均衡压力集。

## 可证伪假设

如果新增与冻结公开评测器隔离的动态集生成器、逐轮状态审计器和工程指标采集器，
就能在不改推荐算法的前提下量化未消费数据上的真实基线，并定位解析字段的系统性
缺口。公开 200 指标应与 Iteration 018 完全相同；若发生变化，说明基础设施污染了
冻结资产。动态集必须排除公开 target，并保持 40/40/15/5 与四场景均衡两种分布。

## 修改范围

- 计划修改：新增动态数据生成、动态模拟评测、逐轮状态 trace、解析统计、p95 延迟/
  异常/token 报告和相应单元测试；生成 comparison v2 与 balanced stress v2。
- 明确不修改：`data/public_set.jsonl`、`evaluator/local_evaluator.py`、
  `docs/evaluation_config.json`、Agent/检索/排序/提问实现和评分公式。
- 风险：合成模板不能代表所有私有措辞；因此本轮只建立诊断基线，不依据单一样例
  调整算法，也不把动态 target 或场景字段传给 Agent。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.990000 |
| MRR | 0.917542 |
| MTTC | 2.735000 |
| Efficiency | 0.826500 |
| TechnicalScore | 0.935563 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.990000 | 0.990000 | 0.000000 |
| MRR | 0.917542 | 0.917542 | 0.000000 |
| MTTC | 2.735000 | 2.735000 | 0.000000 |
| Efficiency | 0.826500 | 0.826500 | 0.000000 |
| TechnicalScore | 0.935563 | 0.935563 | 0.000000 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 未消费动态集基线

数据生成 seed 为 `dynamic-comparison-v2-2026-08-30`。comparison v2 的 900 个
目标与 stress v2 的 400 个目标彼此不重叠，并且都排除了公开 200 的目标。

| 数据集 | Hit@10 | MRR | MTTC | TechnicalScore | Override Hit@10 | p95 ms | 异常率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| comparison v2 (900, 40/40/15/5) | 0.782222 | 0.527388 | 6.363333 | 0.642061 | 0.400000 | 268.3954 | 0 |
| stress v2 (400, 四场景均衡) | 0.725000 | 0.457071 | 7.027500 | 0.579071 | 0.420000 | 279.7555 | 0 |

comparison v2 状态解析审计：

| 字段 | Precision | Recall | F1 | Exact-turn rate |
|---|---:|---:|---:|---:|
| category | 0.836569 | 0.335021 | 0.478440 | 0.335021 |
| must | 0.300221 | 0.066374 | 0.108713 | 0.277527 |
| prefer | 0.303397 | 0.269096 | 0.285219 | 0.122582 |
| exclude | 0.988455 | 0.963636 | 0.975888 | 0.990056 |
| override | 1.000000 | 0.622222 | 0.767123 | 0.990779 |
| no-preference | 1.000000 | 0.538441 | 0.699982 | 0.681613 |

正式动态结果：

- `experiments/results/iter-019-comparison-v2-baseline.json`
- `experiments/results/iter-019-stress-v2-baseline.json`
- `experiments/datasets/dynamic_v2_manifest.json`

`iter-019-comparison-v2-current.json` 是发现并修复重复偏好措辞前的调试运行，仅作为
模板 QA 证据，不进入后续配对门禁。

## 失败案例

公开失败仍为 `public_0020`（buying）和 `public_0144`（intent_override）。动态集的
成组失败模式为：

- `Help me find`、`I'm comparing`、`Could you recommend`、`Show me` 等类别模板没有
  稳定写入 category；
- `required`、`prioritize` 等表达常被降级为 prefer，must recall 只有 0.066374；
- `replace`、`update preference` 改口模板漏检，且当前实现一旦识别 override 会清空
  所有非 category 约束；
- popularity 最高可加接近 8 分，远超小型语义/质量特征，存在分布外主导风险。

没有按 sample id 或 target id 编写规则。

## 决策

- Decision: accepted
- Reason: 26 项测试通过；冻结公开集指标逐项相同并通过 `--allow-equal` 基础设施
  门禁；动态集、逐轮 trace、状态审计、p95/异常/token 与哈希记录均已建立。Agent
  输入中不包含 target、场景或历史评测结果。
- Commit: immutable commit referenced by iter-019
- Tag: iter-019

## 下一步

从本 accepted 分支开始 B0–B4 算法迭代。第一优先级是模板级 category/must/prefer
解析和选择性 Override；随后才逐项加入 shortlist、安全出口、信息增益提问和受限
热度 tie-break。验收同时使用 comparison v2、均衡 stress v2 和冻结公开集。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-019.json
- Gate: experiments/results/iter-019-gate.json
- HitRate@10: 0.99
- MRR: 0.917542
- MTTC: 2.735
- Efficiency: 0.8265
- TechnicalScore: 0.935563
- Intent Override HitRate@10: 0.966667
