# Iteration 017 — recalibrated-shortlist

## 元信息

- Status: accepted
- Branch: iteration/017-recalibrated-shortlist
- Parent commit: bea6f6c912f83b0e0b43e255b9fcd6badbfa6618
- Started at: 2026-08-29T10:39:53.641217+00:00
- Finished at: 2026-08-29T10:44:08.497340+00:00
- Result: experiments/results/iter-017.json
- Gate report: experiments/results/iter-017-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-016 的 popularity 校准把 198 个命中中的 rank 1 提高到 170，原先根据较弱排序
校准的 shortlist `1,1,2,4,10` 不再是最佳权衡。剩余 28 个非 rank-1 命中仍可能
通过多一轮回答前移。内存完整诊断把日程平滑延后一档为 `1,1,1,2,4,10` 后，
HitRate 仍为 0.99，MRR 从 0.908417 升到 0.917542，MTTC 从 2.64 增到 2.735，
TechnicalScore 从 0.934725 升到 0.935563；所有场景 MRR 均改善。

## 可证伪假设

如果依据新的强排序把前 5 轮宽度校准为 1/1/1/2/4、第 6 轮恢复 Top 10，则少量
尾部候选获得一次额外澄清，MRR 增益仍超过 Efficiency 损失。预计复现诊断：
HitRate 0.99、MRR≥0.917、MTTC≤2.8、TechnicalScore≥0.9355，所有普通门禁通过；
否则拒绝。

## 修改范围

- 计划修改：仅修改 `_recommendation_width` 的固定单调日程并同步单元测试。
- 明确不修改：候选排序、所有 popularity/override 路由、意图/记忆/提问、门禁和
  冻结资产。
- 风险：增量仅约 0.0008，隐藏集可能不复现；日程仍场景无关、单调且第 6 轮恢复
  Top 10。本轮之后停止公开集日程细调，避免超参数过拟合。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.990 |
| MRR | 0.908417 |
| MTTC | 2.640 |
| Efficiency | 0.8360 |
| TechnicalScore | 0.934725 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.990 | 0.990 | 0.000 |
| MRR | 0.908417 | 0.917542 | +0.009125 |
| MTTC | 2.640 | 2.735 | +0.095 |
| Efficiency | 0.8360 | 0.8265 | -0.0095 |
| TechnicalScore | 0.934725 | 0.935563 | +0.000838 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 保护组：2 个现有 miss、全部场景 HitRate；预期 miss 集与 iter-016 相同。
- 内存全量诊断 rank 1 从 170 增至 175，所有场景 MRR 提高；实现不读取任何标签。
- 实际正式结果精确复现诊断；miss 保持 2，Boundary/Buying/Browsing/Override MRR
  均提高，reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 普通门禁通过；MRR +0.009125 的收益超过 MTTC +0.095 的 Efficiency
  代价，主分净增 0.000838，HitRate 和 Override HitRate 不回退。
- Commit: immutable commit referenced by iter-017
- Tag: iter-017

## 下一步

停止公开集超参数迭代。最佳为本分支；未达到 0.95 的剩余差距主要来自两个 miss 与
25 个非 rank-1 命中，继续细调固定日程/权重的隐藏集过拟合风险高于公开集边际收益。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-017.json
- Gate: experiments/results/iter-017-gate.json
- HitRate@10: 0.99
- MRR: 0.917542
- MTTC: 2.735
- Efficiency: 0.8265
- TechnicalScore: 0.935563
- Intent Override HitRate@10: 0.966667
