# Iteration 004 — route-conditioned-questions

## 元信息

- Status: accepted
- Branch: iteration/004-route-conditioned-questions
- Parent commit: 8a9ecc5a930297e654c8e54f726a30e686d18c36
- Started at: 2026-08-29T07:04:58.754327+00:00
- Finished at: 2026-08-29T07:11:14.801213+00:00
- Result: experiments/results/iter-004.json
- Gate report: experiments/results/iter-004-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-003 的全局 material-first 先验使 buying MRR 从 0.597788 提高到 0.620913，
但 intent_override HitRate 从 0.9 降至 0.733333。根因不是排序器，而是披露时序：
intent-override 的初始消息通常没有 `still exploring`，全局 material-first 会在真正
override 前披露目标材质细节；override 到来后事件记忆按设计清除旧材质，但模拟用户
不会再次披露已给出的细节，于是目标召回下降。Iter-003 已 rejected，本轮从 accepted
的 iter-002 创建。

## 可证伪假设

如果把 iter-003 的结构化问题先验只用于明确 browsing（消息含 `still exploring` /
`just browsing`）和普通 buying，并在疑似 override 前态及已经出现 override 的会话
保持 iter-002 的 legacy 先验，则可保留 buying/明确 browsing 的较早披露收益，同时
避免 override 约束被提前披露后清除。预计 TechnicalScore 比 iter-002 至少提高
0.0001，且 intent_override HitRate 保持 0.9。否则假设被否证。

## 修改范围

- 计划修改：为问题策略增加 `legacy`/`structured` 两套固定通用先验；harness 根据
  当前显式 browsing 标记、当前 intent 和历史是否出现 override 选择 profile；增加
  路由隔离与 override 保护测试。
- 明确不修改：iter-002 的检索/排序、意图抽取、约束退休规则、冻结数据和 evaluator。
- 风险：文本标记路由对未知改写较敏感；因此默认必须回退 legacy，绝不影响 override
  强制同属性追问分支。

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
| HitRate@10 | 0.965 | 0.965 | 0.000 |
| MRR | 0.578560 | 0.587810 | +0.009250 |
| MTTC | 3.040 | 3.010 | -0.030 |
| Efficiency | 0.7960 | 0.7990 | +0.0030 |
| TechnicalScore | 0.815268 | 0.818643 | +0.003375 |
| Intent Override HitRate@10 | 0.900000 | 0.900000 | 0.000000 |

## 失败案例

- iter-003 新增的 override miss 是本轮保护组；预期回到 iter-002 的 0.9 HitRate。
- 普通 buying 是收益组；预期保留 iter-003 的部分 MRR/MTTC 改善。
- 实现只基于对话状态和显式语言，不读取 sample/target id。
- 实际：buying MRR 达到 0.620913，intent_override 的 HitRate/MRR/MTTC 与
  iter-002 完全一致（0.9/0.553968/5.133333）；整体 MRR 提高 0.00925，MTTC
  降低 0.03。剩余 7 个 miss 与 iter-002 相同：`public_0020`、`public_0084`、
  `public_0087`、`public_0144`、`public_0178`、`public_0180`、`public_0183`。
  reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: 完整门禁通过，TechnicalScore 提高 0.003375，且没有牺牲 HitRate 或
  intent_override；路由隔离成功保留 buying 收益。
- Commit: immutable commit referenced by iter-004
- Tag: iter-004

## 下一步

如果 accepted，记录下一项最高价值假设；如果 rejected，说明下一轮从哪个 accepted
分支重新开始。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-004.json
- Gate: experiments/results/iter-004-gate.json
- HitRate@10: 0.965
- MRR: 0.58781
- MTTC: 3.01
- Efficiency: 0.799
- TechnicalScore: 0.818643
- Intent Override HitRate@10: 0.9
