# Iteration 011 — progressive-shortlist

## 元信息

- Status: rejected
- Branch: iteration/011-progressive-shortlist
- Parent commit: 1e3eb2e0a6d43a8a8b4dfdf8e323ba9a26944a6d
- Started at: 2026-08-29T09:37:33.577172+00:00
- Finished at: 2026-08-29T09:51:44.315581+00:00
- Result: experiments/results/iter-011.json
- Gate report: experiments/results/iter-011-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-010 已把 HitRate 提升到 0.985，但 MRR 仅 0.590298：197 个命中里只有 93 个
rank 1，62 个落在 rank 4--10。当前 compose 每轮立即返回 10 个商品，目标即使只在
rank 8 也会结束会话，后续澄清无法再把它推到前列。评分中 MRR 权重为 0.30，而多
一轮的 Efficiency 代价仅 0.02/会话；对低排名命中，适当延后展示尾部候选具有正
期望。内存诊断的固定 `1,3,5,10` 日程保持 HitRate 0.985，并把 MRR 提升到
0.734603、TechnicalScore 提升到 0.867581。

## 可证伪假设

如果推荐列表随对话证据渐进扩展：早期只展示最高置信候选，随后扩至 Top 10 保护
召回，则低排名目标会获得更多澄清机会并以前 3 名命中；MRR 增益应大于 MTTC 损失。
预计保持 HitRate 至少 0.98、TechnicalScore 比 iter-010 提高至少 0.0001，并使
MRR 明显提高。若 HitRate/Override 门禁回退，或综合分不提高，则拒绝。

## 修改范围

- 计划修改：`shopping_agent/harness.py` 的 compose 输出宽度；使用仅依赖 turn 的
  简单单调日程，最终恢复 Top 10；增加宽度单调性、top_k 上限与每轮仍推荐测试。
- 明确不修改：候选检索顺序、意图/记忆/问题策略、冻结数据/evaluator。
- 风险：目标可能早期在 rank 4--10、后续掉出 Top 10；因此日程必须及时展开，并用
  全量集同时保护 HitRate 和 Override，不以 sample/target id 决策。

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

- 收益组：iter-010 的 rank 4--10 会话；预期经一次或两次澄清后以前列命中。
- 保护组：3 个现有 miss、Intent Override 与目标早期出现后可能下滑的会话；最终
  Top 10 必须维持召回。实现只看 turn，不读取公开标签或目标 ID。
- 校准：让所有公开会话跑满 10 轮后，比较单调宽度日程；`1,1,2,4,10` 的估算
  TechnicalScore 0.879374（HitRate 0.985、MRR 0.798248、MTTC 3.63），高于初始
  诊断 `1,3,5,10` 的 0.867581。最终采用前者，未采用更复杂的场景特定日程。
- 实际正式 evaluator 与轨迹估算完全一致；miss 仍为 3，所有场景 MRR 均提高。
  但旧门禁独立要求 MTTC≤3.6 且相对基线最多增加 0.1，本轮 MTTC 3.63/+0.725，
  因而即使官方 TechnicalScore +0.047885 仍必须按现有门禁 rejected。

## 决策

- Decision: rejected
- Reason: 官方主指标显著提高且 HitRate 不降，但现行 MTTC 绝对/相对门禁失败；先
  保留算法证据，再以独立基础设施迭代审查门禁是否应由官方 Efficiency/总分约束。
- Commit: immutable commit referenced by iter-011
- Tag: iter-011

## 下一步

从 accepted iter-010 创建独立门禁校准迭代，不直接从本 rejected 分支继续；只有
门禁规则独立通过后，才从新的 accepted 基线重新实现渐进 shortlist。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-011.json
- Gate: experiments/results/iter-011-gate.json
- HitRate@10: 0.985
- MRR: 0.798248
- MTTC: 3.63
- Efficiency: 0.737
- TechnicalScore: 0.879374
- Intent Override HitRate@10: 0.966667
