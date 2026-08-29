# Iteration 013 — progressive-shortlist

## 元信息

- Status: accepted
- Branch: iteration/013-progressive-shortlist
- Parent commit: e97ea0668ff215fb513342a2582ac2c628d7b12a
- Started at: 2026-08-29T09:56:48.588233+00:00
- Finished at: 2026-08-29T10:02:17.367243+00:00
- Result: experiments/results/iter-013.json
- Gate report: experiments/results/iter-013-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-012 的 Agent 与 iter-010 相同：HitRate 0.985，但 MRR 0.590298，因为每轮固定
返回 Top 10，62 个 rank 4--10 的目标在更多约束到来前提前结束。独立 rejected
实验 iter-011 已证明 `1,1,2,4,10` 渐进宽度可保持 HitRate，并把 MRR 提升到
0.798248、官方 TechnicalScore 提升到 0.879374；iter-012 已独立完成官方公式对齐
的门禁校准，本轮需要在新门禁下复现实质算法增量。

## 可证伪假设

如果前两轮只展示 rank 1、第 3 轮展示 Top 2、第 4 轮 Top 4、第 5 轮起 Top 10，
则低置信尾部候选获得澄清机会，MRR 增益会超过 Efficiency 损失。预计完整结果复现
iter-011：HitRate≥0.98、MRR≥0.79、MTTC≤4.0、TechnicalScore≥0.87，且普通算法
门禁相对 iter-012 通过；否则拒绝。

## 修改范围

- 计划修改：`shopping_agent/harness.py` compose 的仅依赖 turn 的单调输出宽度；
  增加宽度、top_k 上限和每轮推荐测试。
- 明确不修改：候选排序、意图/记忆/提问、门禁配置、冻结数据/evaluator。
- 风险：早期 rank 4--10 目标后续可能掉出；第 5 轮恢复 Top 10，并以 HitRate 门禁
  保护召回。实现不读取场景、sample id 或 target id。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.985 |
| MRR | 0.590298 |
| MTTC | 2.905 |
| Efficiency | 0.8095 |
| TechnicalScore | 0.831489 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.985 | 0.985 | 0.000 |
| MRR | 0.590298 | 0.798248 | +0.207950 |
| MTTC | 2.905 | 3.630 | +0.725 |
| Efficiency | 0.8095 | 0.7370 | -0.0725 |
| TechnicalScore | 0.831489 | 0.879374 | +0.047885 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 收益组：rank 4--10 的 62 个命中；保护组：3 个 miss 和全部 Override 会话。
- 预期 miss 集保持不变，rank 1 数从 93 增至约 123；不编码公开样例特例。
- 实际：正式结果精确复现 iter-011；miss/HitRate/override 均保持，MRR +0.207950。
  Buying MRR 0.853681、Browsing 0.796925、Boundary 0.793333、Override 0.655595，
  改善跨越全部场景；reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 普通算法门禁通过；官方主分 +0.047885、HitRate 不降，MRR 大幅提高，
  MTTC 3.63 低于 score-aligned 绝对上限 4.0，且综合分已包含 Efficiency 代价。
- Commit: immutable commit referenced by iter-013
- Tag: iter-013

## 下一步

下一轮从本 accepted 版本开始；若继续冲击 0.95，优先提高剩余低排名候选的实际
排序/约束识别，不能仅继续拖延列表展开，因为 MRR 上限与 Efficiency 已接近平衡。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-013.json
- Gate: experiments/results/iter-013-gate.json
- HitRate@10: 0.985
- MRR: 0.798248
- MTTC: 3.63
- Efficiency: 0.737
- TechnicalScore: 0.879374
- Intent Override HitRate@10: 0.966667
