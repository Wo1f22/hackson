# Iteration 007 — coverage-calibrated-partials

## 元信息

- Status: rejected
- Branch: iteration/007-coverage-calibrated-partials
- Parent commit: f89f29862f692f756362374f2af2c1c5ced253f4
- Started at: 2026-08-29T07:26:13.694691+00:00
- Finished at: 2026-08-29T07:31:45.007377+00:00
- Result: experiments/results/iter-007.json
- Gate report: experiments/results/iter-007-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-005 的主要差距是 MRR；material+material 与 material+color 的已命中目标中，
大量排名位于 6--10。当前 `_constraint_score` 对多词 must 只要命中任意一个 token
就给完整基础分 1.4，例如只含 `cotton` 的商品与包含 `100% Cotton` 全部证据的商品
基础分相同；prefer 也有同样问题。Iter-006 证明扩大完整证据定义会恶化结果，本轮
改为降低不完整碰撞，而保留 iter-005 的连续短语奖励。

## 可证伪假设

如果多词 must/prefer 的基础正分按 token 覆盖率缩放，单词约束保持原分，连续短语
奖励保持不变，则部分碰撞候选会后移，完整类别/组成/feature 的目标更靠前。预计 MRR
和 TechnicalScore 比 iter-005 分别提高且综合分至少 +0.0001；HitRate 0.98、MTTC
2.93、override 0.933333 不得越过门禁。否则拒绝。

## 修改范围

- 计划修改：`shopping_agent/retrieval.py` 对 must/prefer 的多词基础正分乘覆盖率；
  增加完整、半覆盖、单词和 missing 的单调性测试。
- 明确不修改：exact phrase 定义与奖励、意图/品牌/记忆/问题策略、冻结评测资产。
- 风险：同义改写只共享部分 token 时分数会下降；FTS 召回仍保留，且覆盖率缩放不把
  部分匹配直接当 miss，以降低语义召回风险。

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
| HitRate@10 | 0.980 | 0.975 | -0.005 |
| MRR | 0.586534 | 0.585853 | -0.000681 |
| MTTC | 2.930 | 2.920 | -0.010 |
| Efficiency | 0.8070 | 0.8080 | +0.0010 |
| TechnicalScore | 0.827360 | 0.824856 | -0.002504 |
| Intent Override HitRate@10 | 0.933333 | 0.933333 | 0.000000 |

## 失败案例

- 收益组：完整多词类别、组成和 feature 对比只共享一个通用 token 的候选。
- 保护组：`cotton` 等单词 must 的基础分必须与 iter-005 完全相同；多词部分匹配
  仍应高于完全 missing。
- 实际结果与失败样例待完整评测填写；不读取 sample/target id。
- 实际：MTTC 小幅改善 0.01，但 MRR 未提高，且 `public_0178` 从命中变为 miss；
  miss 从 4 增至 5。TechnicalScore 下降 0.002504，刚超过允许回退 0.002，正式
  门禁拒绝。reported token usage 为 0。

## 决策

- Decision: rejected
- Reason: 主要假设（MRR 改善）未成立，且 HitRate/TechnicalScore 门禁失败。最终
  一轮从 iter-005 开始，保留原部分匹配，只尝试增量稀有度信号。
- Commit: immutable commit referenced by iter-007
- Tag: iter-007

## 下一步

从 accepted 的 `iter-005`/commit `8998bfc` 创建 iter-008；若仍无提升，则达到
连续三次算法实验无提升和最大 8 轮的双重停止条件。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-007.json
- Gate: experiments/results/iter-007-gate.json
- HitRate@10: 0.975
- MRR: 0.585853
- MTTC: 2.92
- Efficiency: 0.808
- TechnicalScore: 0.824856
- Intent Override HitRate@10: 0.933333
