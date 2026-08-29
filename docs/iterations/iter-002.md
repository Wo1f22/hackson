# Iteration 002 — override-exact-constraint

## 元信息

- Status: accepted
- Branch: iteration/002-override-exact-constraint
- Parent commit: 24251670b31bd3519880c12c21a5b60b75a9b35c
- Started at: 2026-08-29T14:50:47.8632725+08:00
- Finished at: 2026-08-29T06:57:19.889271+00:00
- Result: experiments/results/iter-002.json
- Gate report: experiments/results/iter-002-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-001 的 12 个 miss 中有 7 个属于 `intent_override`。这些失败具有相同的可重复
模式：改口消息先披露通用材质（例如 `cotton`、`polyester` 或 `leather`），同属性
追问随后披露目标商品中的精确组成短语（例如 `90% Cotton, 10% Others`）。当前
`_constraint_score` 将“完整短语命中”与“任意一个查询词命中”都视为普通 matched，
因此精确证据不能把目标从大量同材质候选中推到 Top 10。

公开集中的对应失败簇为 `public_0002`、`public_0071`、`public_0084`、
`public_0096`、`public_0144`、`public_0177` 和 `public_0183`。这些 ID 只用于
失败分析和回归验证；实现不得读取 sample id 或目标 ID。

## 可证伪假设

如果重排器区分完整规范化短语命中、较高 token 覆盖率和仅单词碰撞，并只对用户
明确给出的多词约束增加有界奖励，那么同材质候选中的目标排名会提高，至少使完整
公开集的 `recommended_technical_score` 提高 0.0001，且 intent override 的
HitRate@10 高于 0.766667。若综合分不提高、任一门禁指标越界，或提升依赖 sample/
target 特例，则该假设被否证并拒绝本轮。

## 修改范围

- 计划修改：`shopping_agent/retrieval.py` 的通用约束匹配质量函数，以及覆盖精确
  短语、部分词重叠和模糊单词约束的单元测试。
- 明确不修改：冻结数据、评测器、意图卡、模拟用户、评分公式、对话策略和目标 ID。
- 风险：过强的精确短语奖励可能让冗长噪声压过类别相关性，降低 buying/browsing
  的 MRR；因此奖励必须有上限，单词约束保持原有高召回行为。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.94 |
| MRR | 0.539345 |
| MTTC | 3.425 |
| Efficiency | 0.7575 |
| TechnicalScore | 0.783303 |
| Intent Override HitRate@10 | 0.766667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.94 | 0.965 | +0.025 |
| MRR | 0.539345 | 0.578560 | +0.039215 |
| MTTC | 3.425 | 3.040 | -0.385 |
| Efficiency | 0.7575 | 0.7960 | +0.0385 |
| TechnicalScore | 0.783303 | 0.815268 | +0.031965 |
| Intent Override HitRate@10 | 0.766667 | 0.900000 | +0.133333 |

## 失败案例

- 主要簇：同一类别内大量商品共享通用材质；第二个精确材质组成已经披露，但现有
  匹配函数没有利用完整短语证据。
- 预期：精确组成与目标商品文本一致时获得有界增益；仅包含一个材质词的商品仍被
  保留但排位靠后。
- 实际：原 intent-override 失败簇中的 `public_0002`、`public_0071`、
  `public_0096` 和 `public_0177` 转为命中；`public_0161` buying 也从 miss 转为
  第 8 轮 rank 5 命中。剩余 miss 为 `public_0020`、`public_0084`、
  `public_0087`、`public_0144`、`public_0178`、`public_0180`、`public_0183`。
  场景 HitRate 分别为 boundary 0.9、browsing 0.9875、buying 0.975、
  intent_override 0.9。完整门禁通过，reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 完整公开集 TechnicalScore 提高 0.031965，所有 acceptance/comparison
  门禁通过，intent_override HitRate 达到目标 0.9；没有使用 API 或目标 ID 特例。
- Commit: immutable commit referenced by iter-002
- Tag: iter-002

## 下一步

若 accepted，继续从本分支选择新的成组失败模式；若 rejected，从 iter-001 的
accepted commit 重新创建下一轮。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-002.json
- Gate: experiments/results/iter-002-gate.json
- HitRate@10: 0.965
- MRR: 0.57856
- MTTC: 3.04
- Efficiency: 0.796
- TechnicalScore: 0.815268
- Intent Override HitRate@10: 0.9
