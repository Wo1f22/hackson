# Iteration 001 — autonomous-harness

## 元信息

- Status: accepted
- Branch: iteration/001-autonomous-harness
- Parent commit: c4491d6
- Started at: 2026-08-29
- Finished at: 2026-08-29T03:10:11.080512+00:00
- Result: experiments/results/iter-001.json
- Gate report: experiments/results/iter-001-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

现有 Agent 已有强基线，但方案、结果和 Git 历史尚未形成强制关联；下一次修改可能
缺少假设、门禁、失败记录或独立分支，难以复盘。

## 可证伪假设

加入 Codex 指令、评测包装器、门禁和 Git 迭代脚本后，可以在不改变推荐算法与公开
集指标的前提下，一条命令生成可追溯实验，并阻止无方案、无测试或覆盖历史的提交。

## 修改范围

- 计划修改：自主迭代文档、模型/密钥配置、评测门禁、迭代脚本、工具测试。
- 明确不修改：商品检索、意图识别、策略、冻结 evaluator、数据和评分公式。
- 风险：自动 Git 操作、路径兼容和相同指标被误判为无提升。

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

待完整评测后填写。

## 失败案例

本轮不修改推荐行为；若结果变化，应首先视为基础设施回归并拒绝该迭代。

## 决策

- Decision: accepted
- Reason:
- Commit: immutable commit referenced by iter-001
- Tag: iter-001

## 下一步

验证整个流程后，从本轮 accepted 分支创建 intent-override 专项算法实验。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-001.json
- Gate: experiments/results/iter-001-gate.json
- HitRate@10: 0.94
- MRR: 0.539345
- MTTC: 3.425
- Efficiency: 0.7575
- TechnicalScore: 0.783303
- Intent Override HitRate@10: 0.766667
