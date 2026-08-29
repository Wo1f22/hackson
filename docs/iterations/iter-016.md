# Iteration 016 — post-override-popularity

## 元信息

- Status: accepted
- Branch: iteration/016-post-override-popularity
- Parent commit: ca121c41c50d3d5ac82af5da02eeff6145165efd
- Started at: 2026-08-29T10:33:22.259196+00:00
- Finished at: 2026-08-29T10:37:41.851922+00:00
- Result: experiments/results/iter-016.json
- Gate report: experiments/results/iter-016-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-015 的普通 Buying/Browsing 排序已较强，但为保护披露顺序，popularity 在整个
Intent Override 会话中为 0；该场景 MRR 0.655595、MTTC 5.0，显著低于其他场景。
此前全局启用 popularity 会在 override 发生前改变问题/披露并造成回退；但真正的
override 事件到达后，新方向已经明确，可以只从该时点启用先验。固定普通权重 4.0
时，post-override 灵敏度为：1.0 得 MRR 0.724206，4.0 得 0.827778，8.0 得
0.845000 且 HitRate 0.966667 不变；16.0 降至 MRR 0.709444 并新增 miss。

## 可证伪假设

如果疑似 override 前态继续使用 weight 0，而 `intent_history` 已记录真实
`intent_override` 后使用已测拐点前的 weight 8.0，则可改善新方向候选排名而不改变
提前披露。预计总体 HitRate 0.99、Override HitRate 0.966667、总体 MRR≥0.90、
MTTC≤2.7、TechnicalScore≥0.93；任一门禁失败则拒绝。

## 修改范围

- 计划修改：仅调整 `ShoppingAgentHarness._popularity_weight` 的事件历史分支，并
  更新路由单元测试。
- 明确不修改：普通 safe-start weight 4.0、流行度公式/封顶、问题/记忆/检索文本
  评分、shortlist、门禁和冻结资产。
- 风险：极热门旧方向商品可能污染新方向；事件记忆已先退休旧约束，先验只重排新
  候选池，且 16.0 的回退证据限制本轮选择 8.0。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.990 |
| MRR | 0.880006 |
| MTTC | 2.765 |
| Efficiency | 0.8235 |
| TechnicalScore | 0.923702 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.990 | 0.990 | 0.000 |
| MRR | 0.880006 | 0.908417 | +0.028411 |
| MTTC | 2.765 | 2.640 | -0.125 |
| Efficiency | 0.8235 | 0.8360 | +0.0125 |
| TechnicalScore | 0.923702 | 0.934725 | +0.011023 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 保护组：override 前所有轮次及现有 miss；预期披露/问题顺序与 iter-015 相同。
- 30 条 Override-only 诊断 weight 8.0：HitRate 0.966667、MRR 0.845、MTTC
  4.166667；weight 16.0 新增 miss，只作为风险证据，不编码样例特例。
- 实际正式结果精确复现：普通三类场景与 iter-015 完全一致，Override MRR 从
  0.655595 升至 0.845、MTTC 从 5.0 降至 4.166667；miss 仍为 2，token usage 0。

## 决策

- Decision: accepted
- Reason: TechnicalScore +0.011023、MRR 与 MTTC 同时改善、HitRate/Override
  HitRate 不回退；pre/post override 状态隔离和 1/4/8/16 拐点均有完整证据。
- Commit: immutable commit referenced by iter-016
- Tag: iter-016

## 下一步

下一轮若继续，从本 accepted 版本重新校准 progressive shortlist；不再增加
popularity weight，因为普通 8.0 与 post-override 16.0 均已有明确回退证据。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-016.json
- Gate: experiments/results/iter-016-gate.json
- HitRate@10: 0.99
- MRR: 0.908417
- MTTC: 2.64
- Efficiency: 0.836
- TechnicalScore: 0.934725
- Intent Override HitRate@10: 0.966667
