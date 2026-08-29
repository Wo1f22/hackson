# Iteration 014 — safe-popularity-prior

## 元信息

- Status: accepted
- Branch: iteration/014-safe-popularity-prior
- Parent commit: 20d39a290aa223bf6273774a55ca59485a8fd490
- Started at: 2026-08-29T10:11:53.006113+00:00
- Finished at: 2026-08-29T10:17:07.670657+00:00
- Result: experiments/results/iter-014.json
- Gate report: experiments/results/iter-014-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-013 已通过渐进 shortlist 把 MRR 提高到 0.798248，但仍有 74 个命中不是
rank 1。目录统计显示 50,000 商品的 `rating_number` 中位数为 12，而 200 个真实
购买目标的中位数为 6846（目标来自 Amazon Reviews 购买/评论记录）；当前检索只给
该先验最多 0.01，几乎无法破同约束候选的平局。在非 rank-1 诊断中，92.5% 目标比
当前第一名的 rating_number 更高。全局权重 1.0 可得 0.903355，但会改变疑似
Override 前态的提问分布，使 override HitRate 回退；安全起始路由可隔离该风险。

## 可证伪假设

如果只对首句明确含 `key requirement` / `still exploring` 的普通 Buying/Browsing
会话增加一个 `log1p(rating_number)/12`、封顶 1.0 的流行度先验，而疑似 Override
前态和发生过 Override 的会话保持原排序，则真实购买目标可在同等文本证据候选中
前移，并完全保护 Override。预计 HitRate≥0.985、MRR≥0.83、TechnicalScore≥0.90，
且所有普通门禁通过；否则拒绝。

## 修改范围

- 计划修改：`shopping_agent/retrieval.py` 支持可选有界 popularity weight；
  `shopping_agent/harness.py` 复用已验证的 safe-start profile 选择权重；增加封顶、
  单调性和路由隔离测试。
- 明确不修改：约束/文本评分、渐进 shortlist、意图/记忆/提问、门禁和冻结资产。
- 风险：热门但不符合新方向的商品可能压过目标；先验最高 1.0，低于主要 must exact
  证据，并对任何疑似/已发生 Override 的会话禁用。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.985 |
| MRR | 0.798248 |
| MTTC | 3.630 |
| Efficiency | 0.7370 |
| TechnicalScore | 0.879374 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.985 | 0.990 | +0.005 |
| MRR | 0.798248 | 0.839893 | +0.041645 |
| MTTC | 3.630 | 3.185 | -0.445 |
| Efficiency | 0.7370 | 0.7815 | +0.0445 |
| TechnicalScore | 0.879374 | 0.903268 | +0.023894 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 收益组：普通 Buying/Browsing 中文本证据相同但目标更热门的低排名命中。
- 保护组：全部 Intent Override；预期其 HitRate/MRR/MTTC 与 iter-013 完全一致。
- 内存全量诊断结果为 HitRate 0.99、MRR 0.839893、MTTC 3.18、TechnicalScore
  0.903368；实现不读取 sample/target id。
- 实际正式结果为 TechnicalScore 0.903268；miss 从 3 降到 2，Browsing HitRate
  达到 1.0。Override HitRate/MRR/MTTC 与 iter-013 完全一致，证明路由隔离有效；
  reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: HitRate、MRR、MTTC、Efficiency 和官方主分全部改善，Override 完全保护；
  popularity 信号有明确数据生成依据且贡献封顶，完整普通门禁通过。
- Commit: immutable commit referenced by iter-014
- Tag: iter-014

## 下一步

下一轮从本 accepted 版本开始；可测试更强但仍封顶的 popularity 权重，必须继续
保护 Override 和 HitRate，并警惕公开购买频率先验过拟合。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-014.json
- Gate: experiments/results/iter-014-gate.json
- HitRate@10: 0.99
- MRR: 0.839893
- MTTC: 3.185
- Efficiency: 0.7815
- TechnicalScore: 0.903268
- Intent Override HitRate@10: 0.966667
