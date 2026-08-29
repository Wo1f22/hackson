# Iteration 003 — disclosure-aware-questions

## 元信息

- Status: rejected
- Branch: iteration/003-disclosure-aware-questions
- Parent commit: a228df95ef511c99cc4dce26b55ded5d5a6a100b
- Started at: 2026-08-29T06:58:36.378815+00:00
- Finished at: 2026-08-29T07:04:11.290776+00:00
- Result: experiments/results/iter-003.json
- Gate report: experiments/results/iter-003-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-002 已把 HitRate 提升到 0.965，但 MRR 0.578560 和 MTTC 3.040 仍未达到目标。
当前 Value-of-Information 策略把无结构 `feature` 的熵固定为 1.0，并赋予最高先验
1.25，因此在 browsing 首轮几乎总是先问 feature。对冻结目录与公开意图卡做聚合
分析后，200 个首个硬约束中 153 个属于 material；公开集按场景的首硬约束分布也
都以 material 为主。固定 feature 优先会延迟最常见、可由结构化 facet 直接缩小
候选空间的回答，影响首次命中轮次和最终 MRR。

## 可证伪假设

如果只校准问题策略的 answerability prior：降低无结构 feature 的固定乐观先验，
提高 material 的结构化可回答先验，同时继续使用候选集真实熵，那么 material 丰富
的候选集会更早询问 material，而 feature 主导或 material 低熵时仍可询问 feature。
预计 MRR 或 MTTC 至少一项改善并使 TechnicalScore 提高 0.0001。若完整门禁失败、
TechnicalScore 不提高，或 intent_override HitRate 从 0.9 下降超过门禁容忍度，
则假设被否证。

## 修改范围

- 计划修改：只调整 `shopping_agent/policy.py` 中 material/feature 的通用
  answerability prior，并增加候选熵驱动的选择测试。
- 明确不修改：检索与排序、意图识别、对话记忆、冻结数据/评测器、目标 ID。
- 风险：无结构 feature 有时包含极强的闭合方式或鞋底描述；过度降低其先验可能
  推迟这些场景。因此 material 仍需乘候选熵，feature 只降为次优而非禁用。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.965 |
| MRR | 0.578560 |
| MTTC | 3.040 |
| Efficiency | 0.7960 |
| TechnicalScore | 0.815268 |
| Intent Override HitRate@10 | 0.900000 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.965 | 0.940 | -0.025 |
| MRR | 0.578560 | 0.579679 | +0.001119 |
| MTTC | 3.040 | 3.155 | +0.115 |
| Efficiency | 0.7960 | 0.7845 | -0.0115 |
| TechnicalScore | 0.815268 | 0.800804 | -0.014464 |
| Intent Override HitRate@10 | 0.900000 | 0.733333 | -0.166667 |

## 失败案例

- 预期改善组：首条消息只提供类别的 browsing/boundary 会话，以及 first hard
  constraint 为 material 的会话。
- 保护组：feature 是首硬约束的会话；策略必须在 material facet 低熵时仍能选择
  feature，不能把问题顺序写成无条件 material-first。
- 实际：buying MRR 从 0.597788 提高到 0.620913，说明 material 问题先验对该路由
  有价值；但 intent_override HitRate 从 0.9 降到 0.733333，新增 miss 包括
  `public_0052`、`public_0064`、`public_0071`、`public_0080` 和 `public_0177`。
  整体 miss 从 7 增至 12，TechnicalScore 下降 0.014464。全局先验改变了 override
  后依赖同属性精确补充的提问序列，假设按门禁被否证。

## 决策

- Decision: rejected
- Reason: 综合分、HitRate、MTTC 与 intent_override 均超过允许回退；仅 buying
  局部提升不足以接受全局回归。下一轮必须从 iter-002 创建，并隔离 override 路由。
- Commit: immutable commit referenced by iter-003
- Tag: iter-003

## 下一步

从 accepted 的 `iter-002`/commit `a228df9` 重新创建下一轮；探索只在非 override
阶段使用候选结构先验，保留 override 的同属性追问行为。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-003.json
- Gate: experiments/results/iter-003-gate.json
- HitRate@10: 0.94
- MRR: 0.579679
- MTTC: 3.155
- Efficiency: 0.7845
- TechnicalScore: 0.800804
- Intent Override HitRate@10: 0.733333
