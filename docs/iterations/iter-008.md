# Iteration 008 — rarity-aware-exact-evidence

## 元信息

- Status: rejected
- Branch: iteration/008-rarity-aware-exact-evidence
- Parent commit: f89f29862f692f756362374f2af2c1c5ced253f4
- Started at: 2026-08-29T07:32:19.084198+00:00
- Finished at: 2026-08-29T07:37:54.996122+00:00
- Result: experiments/results/iter-008.json
- Gate report: experiments/results/iter-008-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

最佳 accepted iter-005 已达到 HitRate 0.98、MTTC 2.93 和 override HitRate
0.933333，但 MRR 0.586534/TechnicalScore 0.827360 未达到最终 target。Iter-006
扩大完整证据定义、iter-007 降低部分匹配分都失败，说明不能改动既有召回/匹配边界。
当前连续 exact phrase 对所有短语给相似奖励，没有区分 `Imported`/`100% Cotton` 等
高频证据与目录中罕见的完整功能或组成描述；后者对目标排名更有辨识度。

## 可证伪假设

如果只在现有连续 exact phrase 已成立时，根据组成 token 在 50,000 商品中的平均
归一化 IDF 增加小幅封顶奖励，则稀有、完整、可解释证据能打破同分，常见短语几乎
不变。预计 MRR/TechnicalScore 比 iter-005 提高至少 0.0001，并保护 HitRate/MTTC/
override 门禁。若不提高则 rejected，并因达到第 8 轮停止。

## 修改范围

- 计划修改：索引构建时统计 token 文档频率；`search` 预计算每个 active constraint
  的平均归一化 IDF；仅在 `_constraint_score` 的现有 exact phrase 分支追加 must/
  prefer 有界奖励；增加稀有度和非 exact 零增量测试。
- 明确不修改：FTS/RRF、现有基础分与 exact 奖励、意图/记忆/问题策略、冻结资产。
- 风险：罕见噪声 token 可能权重高；使用全部 constraint token 的平均 IDF（不是
  最大值），至少两个 token，且必须先满足连续短语，限制单个噪声影响。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.980 |
| MRR | 0.586534 |
| MTTC | 2.930 |
| Efficiency | 0.8070 |
| TechnicalScore | 0.827360 |
| Intent Override HitRate@10 | 0.933333 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.980 | 0.980 | 0.000 |
| MRR | 0.586534 | 0.584490 | -0.002044 |
| MTTC | 2.930 | 2.925 | -0.005 |
| Efficiency | 0.8070 | 0.8075 | +0.0005 |
| TechnicalScore | 0.827360 | 0.826847 | -0.000513 |
| Intent Override HitRate@10 | 0.933333 | 0.933333 | 0.000000 |

## 失败案例

- 收益组：多个候选都满足类别/材质，但目标还满足罕见连续 feature/组成短语。
- 保护组：常见 exact phrase 与非连续全覆盖不得获得高稀有奖励；没有 exact phrase
  时新增分必须为 0。
- 本轮是协议最大第 8 轮；无论 accepted/rejected 都完整保存并停止。
- 实际：HitRate 与 override 保持，MTTC 改善 0.005；但 buying MRR 下降使总体 MRR
  下降 0.002044，TechnicalScore 下降 0.000513。剩余 miss 与 iter-005 相同：
  `public_0020`、`public_0087`、`public_0144`、`public_0183`。主改进门禁失败，
  reported token usage 为 0。

## 决策

- Decision: rejected
- Reason: 新信号没有产生正向综合分，未满足最小 +0.0001 提升。达到总 8 轮和
  连续三轮无提升停止条件，最佳保持 iter-005。
- Commit: immutable commit referenced by iter-008
- Tag: iter-008

## 下一步

停止自动算法迭代。最佳分支 `iteration/005-evidence-anchored-brand`，commit
`8998bfc04fdc91988204df235aaa9171c2c4f70c`，tag `iter-005`。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-008.json
- Gate: experiments/results/iter-008-gate.json
- HitRate@10: 0.98
- MRR: 0.58449
- MTTC: 2.925
- Efficiency: 0.8075
- TechnicalScore: 0.826847
- Intent Override HitRate@10: 0.933333
