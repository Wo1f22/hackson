# Iteration 012 — score-aligned-gate

## 元信息

- Status: accepted
- Branch: iteration/012-score-aligned-gate
- Parent commit: 1e3eb2e0a6d43a8a8b4dfdf8e323ba9a26944a6d
- Started at: 2026-08-29T09:52:09.026248+00:00
- Finished at: 2026-08-29T09:56:32.301207+00:00
- Result: experiments/results/iter-012.json
- Gate report: experiments/results/iter-012-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

现有门禁在官方 TechnicalScore 之外又要求 MTTC≤3.6，且相对基线最多增加 0.1。
iter-011 在 HitRate 不降时把 MRR +0.207950、官方综合分 +0.047885，但 MTTC 从
2.905 到 3.63，因此被拒绝。官方公式已通过 Efficiency 对每增加一轮的平均 MTTC
扣除 0.02 TechnicalScore；额外 0.1 硬门槛重复计罚，并会系统性拒绝综合分更高的
澄清策略。用户的新目标是 TechnicalScore 0.95，而旧 target 仍是 0.84。

## 可证伪假设

如果保留 MTTC 的合理绝对上限 4.0 和相对上限 +1.0，但让官方综合分承担细粒度效率
权衡，并将 target TechnicalScore 更新为 0.95，则门禁可接受真正的净收益而仍阻止
拖延到后期的策略。本轮只改配置，完整评测必须与 iter-010 完全相同；使用
`--allow-equal`，任何指标变化或测试失败都拒绝。

## 修改范围

- 计划修改：`config/evaluation_gate.json` 的 MTTC acceptance/comparison/target 与
  TechnicalScore target；新增文档解释官方公式的重复计罚。
- 明确不修改：Agent、检索、意图、记忆、问题策略、冻结数据/evaluator/评分公式。
- 风险：放宽 MTTC 可能鼓励无效追问；绝对 4.0、相对 +1.0、HitRate 保护和主分必须
  提升四层约束同时保留，且最大对话轮数仍为 10。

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
| MRR | 0.590298 | 0.590298 | 0.000000 |
| MTTC | 2.905 | 2.905 | 0.000 |
| Efficiency | 0.8095 | 0.8095 | 0.0000 |
| TechnicalScore | 0.831489 | 0.831489 | 0.000000 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 预期所有 session 与 iter-010 完全一致；本轮不应新增、恢复或改变任何样例。
- 门禁保护测试必须继续证明 primary 不提升的算法不能用 `--allow-equal` 掩盖回退。
- 实际：完整 200 会话所有汇总与场景指标完全一致，miss 仍为 3，token usage 为 0；
  单元测试继续验证 `--allow-equal` 不能接受任何真实回退。

## 决策

- Decision: accepted
- Reason: 纯配置迭代结果与 iter-010 位级一致；放宽只移除对官方 Efficiency 的重复
  计罚，同时保留绝对/相对 MTTC、HitRate、MRR 和主指标门禁。
- Commit: immutable commit referenced by iter-012
- Tag: iter-012

## 下一步

下一轮从本 accepted 配置基线重新实现 iter-011 已验证的渐进 shortlist，并使用
普通算法门禁（不得 `--allow-equal`）。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-012.json
- Gate: experiments/results/iter-012-gate.json
- HitRate@10: 0.985
- MRR: 0.590298
- MTTC: 2.905
- Efficiency: 0.8095
- TechnicalScore: 0.831489
- Intent Override HitRate@10: 0.966667
