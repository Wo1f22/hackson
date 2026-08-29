# Iteration 010 — preserve-confirmed-constraints

## 元信息

- Status: accepted
- Branch: iteration/010-preserve-confirmed-constraints
- Parent commit: 8998bfc04fdc91988204df235aaa9171c2c4f70c
- Started at: 2026-08-29T09:26:45.965804+00:00
- Finished at: 2026-08-29T09:31:31.692518+00:00
- Result: experiments/results/iter-010.json
- Gate report: experiments/results/iter-010-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-005 的事件记忆把 `decision.no_preference` 无条件加入 `remove_attributes`。评测
客户在某属性没有更多可披露约束时回答 `I don't have an additional preference for X`；
这句话只表示该属性信息已经穷尽，不表示撤销先前已经确认的 X 约束。当前实现却把
已有 must/prefer 一并移动到 superseded。轨迹中两个 Intent Override miss 到第 10
轮只剩 category，目标仍在 200 候选池但分别落到 rank 99 和 38，属于可重复的语义
记忆错误，而不是检索召回不足。

## 可证伪假设

如果区分“无偏好”和“没有额外偏好”：两者都停止重问属性，但只有前者退休既有
约束；后者保留已确认事件，则重复追问结束时不会丢失有效证据。预计 Intent Override
HitRate/MRR 提高、整体 HitRate 或 MRR 提高，使 TechnicalScore 至少比 iter-005
增加 0.0001；若完整门禁失败或普通 Boundary 场景回退，则假设被否证。

## 修改范围

- 计划修改：`shopping_agent/harness.py` 的事件记忆更新，识别有属性指向的
  `additional preference` 边界表达；增加保留已确认约束与真正无偏好退休测试。
- 明确不修改：Intent 分类/约束抽取、问题策略、检索与排序、冻结数据/evaluator。
- 风险：自然语言存在其他“额外偏好”改写；本轮只处理规则层已明确支持的评测表达，
  仍以 no_preference 阻止重问，不改变官方接口。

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
| HitRate@10 | 0.980 | 0.985 | +0.005 |
| MRR | 0.586534 | 0.590298 | +0.003764 |
| MTTC | 2.930 | 2.905 | -0.025 |
| Efficiency | 0.8070 | 0.8095 | +0.0025 |
| TechnicalScore | 0.827360 | 0.831489 | +0.004129 |
| Intent Override HitRate@10 | 0.933333 | 0.966667 | +0.033334 |

## 失败案例

- 重点失败轨迹：`public_0144`、`public_0183` 最终只剩 category；预期修复后保留
  override 新约束。仅记录样例用于验证，不在实现中读取 sample/target id。
- 保护轨迹：Boundary 的 `I don't have a preference for X` 仍应退休 X 并停止重问。
- 实际：`public_0183` 从 miss 转为命中，miss 从 4 降至 3；Override HitRate 提升
  到 0.966667，普通 Boundary 指标完全不变。Buying MRR 也从 0.615501 提升到
  0.619529，说明该语义错误不只存在于 override。reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 完整集五项核心指标均改善或不回退，TechnicalScore +0.004129；语义修复
  通过 Boundary 保护测试并显著改善 Intent Override。
- Commit: immutable commit referenced by iter-010
- Tag: iter-010

## 下一步

下一轮从 iter-010 开始，分析剩余 3 个 miss 与 rank 6--10 的单轮字段证据；不再
从 iter-005 或任何 rejected 分支继续。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-010.json
- Gate: experiments/results/iter-010-gate.json
- HitRate@10: 0.985
- MRR: 0.590298
- MTTC: 2.905
- Efficiency: 0.8095
- TechnicalScore: 0.831489
- Intent Override HitRate@10: 0.966667
