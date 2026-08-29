# Iteration 006 — complete-constraint-coverage

## 元信息

- Status: rejected
- Branch: iteration/006-complete-constraint-coverage
- Parent commit: f89f29862f692f756362374f2af2c1c5ced253f4
- Started at: 2026-08-29T07:20:11.154835+00:00
- Finished at: 2026-08-29T07:25:37.756877+00:00
- Result: experiments/results/iter-006.json
- Gate report: experiments/results/iter-006-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-005 已达到 HitRate/MTTC/override target，但 MRR 0.586534 仍是主要差距。聚合
显示 rank 6--10 最大簇为 material+material（browsing 13、buying 9、override 6）。
用户回复会把两个同属性答案合并为 `cotton; 100% Cotton`；当前 exact phrase 规范化
为 `cotton 100 cotton`，而商品文本通常只有 `100 cotton`，虽然全部唯一证据都存在，
仍得不到完整证据奖励。这是通用的重复 token/顺序问题，而非某个 target 特例。

## 可证伪假设

如果多词约束除了连续短语外，还在“全部唯一 token 均存在”时获得有界完整覆盖奖励，
则 semicolon 合并和轻微词序变化不再丢失精确信号，material+material 的尾部排名应
前移。预计 MRR 提高并使 TechnicalScore 比 iter-005 提高至少 0.0001，同时已达到
的 HitRate 0.98、override HitRate 0.933333 和 MTTC 2.93 不越过门禁。否则拒绝。

## 修改范围

- 计划修改：`shopping_agent/retrieval.py` 将完整唯一 token 覆盖纳入 exact evidence；
  增加重复 token、乱序全覆盖和部分覆盖的排序测试。
- 明确不修改：意图解析、事件记忆、问题策略、品牌门控、冻结数据/evaluator。
- 风险：全是常见词的长约束可能在多个商品上获得同等奖励；继续要求至少两个唯一
  token，并保持奖励有上限，部分覆盖不升级为完整证据。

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
| HitRate@10 | 0.980 | 0.950 | -0.030 |
| MRR | 0.586534 | 0.545710 | -0.040824 |
| MTTC | 2.930 | 3.330 | +0.400 |
| Efficiency | 0.8070 | 0.7670 | -0.0400 |
| TechnicalScore | 0.827360 | 0.792113 | -0.035247 |
| Intent Override HitRate@10 | 0.933333 | 0.800000 | -0.133333 |

## 失败案例

- 收益组：material+material 的 semicolon 合并约束和长组成说明。
- 保护组：只共享 `cotton`、`polyester` 等单词但缺少数字/其余 token 的商品，不得
  获得完整覆盖奖励。
- 完整结果与剩余失败待评测填写；实现不读取 sample/target id。
- 实际：完整 token 集覆盖过于宽松；常见数字/材质词在同类商品中产生大量同等奖励，
  连续短语的辨识度反而被稀释。miss 从 4 增至 10，新增多个 iter-002 曾恢复的
  material+material 会话；所有比较门禁均失败，reported token usage 为 0。

## 决策

- Decision: rejected
- Reason: TechnicalScore 下降 0.035247，HitRate/MRR/MTTC/override 均超过允许
  回退。下一轮必须从 iter-005 开始，并保留连续短语判定。
- Commit: immutable commit referenced by iter-006
- Tag: iter-006

## 下一步

从 accepted 的 `iter-005`/commit `8998bfc` 重新开始；不再把无序 token 全覆盖
等同于连续短语。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-006.json
- Gate: experiments/results/iter-006-gate.json
- HitRate@10: 0.95
- MRR: 0.54571
- MTTC: 3.33
- Efficiency: 0.767
- TechnicalScore: 0.792113
- Intent Override HitRate@10: 0.8
