# Iteration 009 — temporal-candidate-fusion

## 元信息

- Status: rejected
- Branch: iteration/009-temporal-candidate-fusion
- Parent commit: 8998bfc04fdc91988204df235aaa9171c2c4f70c
- Started at: 2026-08-29T09:17:03.810656+00:00
- Finished at: 2026-08-29T09:24:31.398312+00:00
- Result: experiments/results/iter-009.json
- Gate report: experiments/results/iter-009-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

最佳 iter-005 的 HitRate@10 已达 0.98，但 MRR 仅 0.586534，命中目标中仍有
103/196 个不在 rank 1；4 个 miss 以及大量 rank 6--10 表明单轮重排不稳定。普通
Buying/Browsing/Boundary 对话的有效约束随轮次单调增加，但当前 `_retrieve` 每轮完全
覆盖 `candidate_ids`，上一轮由类别和早期证据高排的候选没有任何稳定性信号。诊断中
把首问改成宽口径 `other` 虽将 MTTC 降至 2.73，却因排序不稳把 HitRate 降至 0.965，
证明单纯加快披露不足以改善综合分。Intent Override 则相反，旧候选必须立即失效。

## 可证伪假设

如果仅在非 Intent Override 对话中，用轻量 temporal RRF 将上一轮候选与当前候选
融合，并以当前轮排序为主；识别到 Override 时完全禁用旧候选，则跨轮持续满足证据
的目标会前移或避免掉出 Top 10，同时不会污染改变后的意图。预计 TechnicalScore
相对 iter-005 至少提高 0.0001，HitRate 维持 0.98，且 MRR 提高；若任一门禁失败或
Intent Override HitRate 下降，则假设被否证并拒绝。

## 修改范围

- 计划修改：`shopping_agent/harness.py` 在检索节点融合上一轮候选；只保留有界的
  前轮 RRF 贡献，当前轮候选与分数仍为主；新增普通累积与 Override 清空测试。
- 明确不修改：意图抽取、问题策略、单轮检索/约束评分、冻结数据与 evaluator。
- 风险：早期宽召回候选可能挤压新证据候选；因此前轮权重必须小、融合结果仍限制为
  200，并在 boundary/no-preference 或新证据出现时依赖当前排序主导。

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
| MRR | 0.586534 | 0.581298 | -0.005236 |
| MTTC | 2.930 | 2.930 | 0.000 |
| Efficiency | 0.8070 | 0.8070 | 0.0000 |
| TechnicalScore | 0.827360 | 0.825789 | -0.001571 |
| Intent Override HitRate@10 | 0.933333 | 0.933333 | 0.000000 |

## 失败案例

- 观察组：iter-005 的 rank 6--10 命中与 4 个 miss；目标应在多轮一致证据下前移。
- 保护组：全部 Intent Override 会话；旧方向候选不得参与 override 后排序。
- 实现不得读取 sample id、target id 或 ground truth，也不得修改公开集和评分器。
- 实际：初始 previous weight 0.20 把常见稳定干扰项放大，TechnicalScore 仅
  0.789301；将权重收缩到 0.03、只允许近邻破平后，HitRate/MTTC/override 恢复
  基线，但 MRR 仍下降 0.005236。两个权重均否定假设，剩余 miss 与 iter-005 相同。

## 决策

- Decision: rejected
- Reason: 轻量 temporal RRF 未提高 MRR，TechnicalScore 下降 0.001571；强弱两档
  权重方向一致，说明跨轮稳定性更偏向常见干扰项而非目标，不能通过门禁。
- Commit: immutable commit referenced by iter-009
- Tag: iter-009

## 下一步

下一轮从最佳 accepted `iter-005` 重新开始，不继承 temporal fusion。若继续第二
阶段，优先分析单轮排序中的字段证据，而不是延续旧候选。

## 自动收尾记录

- Unit test exit code: 0
- Decision: rejected
- Result: experiments/results/iter-009.json
- Gate: experiments/results/iter-009-gate.json
- HitRate@10: 0.98
- MRR: 0.581298
- MTTC: 2.93
- Efficiency: 0.807
- TechnicalScore: 0.825789
- Intent Override HitRate@10: 0.933333
