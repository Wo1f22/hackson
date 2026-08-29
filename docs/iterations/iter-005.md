# Iteration 005 — evidence-anchored-brand

## 元信息

- Status: accepted
- Branch: iteration/005-evidence-anchored-brand
- Parent commit: 7672565e5e356dccd8c6888fb9635885aa2f628c
- Started at: 2026-08-29T07:13:31.006623+00:00
- Finished at: 2026-08-29T07:19:04.900419+00:00
- Result: experiments/results/iter-005.json
- Gate report: experiments/results/iter-005-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

失败轨迹显示当前 `IntentAnalyzer` 会把消息中任意 1--4 token 短语与约 1.97 万个
catalog store 名匹配，而不要求品牌语境。目录 store 集合恰好包含 `key`、`hand`、
`jackets`、`style` 和 `other` 等通用词，导致 `A key requirement is`、`Hand Wash
Only`、`no preference for style/other` 被抽成虚假 brand prefer。虚假品牌进入检索
query 和重排；剩余 miss 中 `public_0020`、`public_0084`、`public_0178`、
`public_0183` 的轨迹都出现此问题，部分目标已在 rank 11--18 附近。

## 可证伪假设

如果品牌抽取要求可解释的品牌证据（显式 `brand`、`made by`、`from`、`prefer/like`
语境，或整条极短消息就是已知品牌），并屏蔽需求模板/边界模板中的碰撞，则虚假
brand 不再污染检索，同时 `I prefer Nike` 和 `Nike` 仍可识别。预计至少 MRR 或
HitRate 改善且 TechnicalScore 比 iter-004 提高 0.0001；若门禁失败则拒绝。

## 修改范围

- 计划修改：`shopping_agent/intent.py` 的品牌候选证据门控；增加显式品牌、裸品牌
  和通用 store 名误报测试。
- 明确不修改：材质/颜色/类别抽取、检索权重、问题策略、冻结数据和 evaluator。
- 风险：用户省略品牌提示并把品牌嵌入长句时召回可能下降；保留整条短消息品牌支持，
  并把显式上下文覆盖常见自然表达。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.965 |
| MRR | 0.587810 |
| MTTC | 3.010 |
| Efficiency | 0.7990 |
| TechnicalScore | 0.818643 |
| Intent Override HitRate@10 | 0.900000 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.965 | 0.980 | +0.015 |
| MRR | 0.587810 | 0.586534 | -0.001276 |
| MTTC | 3.010 | 2.930 | -0.080 |
| Efficiency | 0.7990 | 0.8070 | +0.0080 |
| TechnicalScore | 0.818643 | 0.827360 | +0.008717 |
| Intent Override HitRate@10 | 0.900000 | 0.933333 | +0.033333 |

## 失败案例

- 保护用例：`Nike`、`I prefer Nike`、`brand: Nike` 必须识别为 brand。
- 误报用例：当 known stores 包含 `Key`、`Hand`、`Style` 时，比赛模板和 boundary
  回答不得产生 brand 约束。
- 完整评测后记录剩余失败和各场景指标；实现不读取 sample/target id。
- 实际：miss 从 7 降至 4；`public_0084`、`public_0178`、`public_0180`
  转为命中。剩余为 `public_0020`、`public_0087`、`public_0144`、
  `public_0183`。HitRate 与 MTTC 已达到最终 target，intent_override HitRate 提升
  到 0.933333。MRR 小幅下降 0.001276，但未超过门禁容忍，综合分提高 0.008717；
  reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 完整门禁通过；品牌误报清洗带来 3 个新增命中和更早收敛，综合分显著
  提升，且 MRR 回退在预设容忍范围内。
- Commit: immutable commit referenced by iter-005
- Tag: iter-005

## 下一步

如果 accepted，记录下一项最高价值假设；如果 rejected，说明下一轮从哪个 accepted
分支重新开始。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-005.json
- Gate: experiments/results/iter-005-gate.json
- HitRate@10: 0.98
- MRR: 0.586534
- MTTC: 2.93
- Efficiency: 0.807
- TechnicalScore: 0.82736
- Intent Override HitRate@10: 0.933333
