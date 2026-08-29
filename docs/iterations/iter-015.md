# Iteration 015 — calibrated-popularity-weight

## 元信息

- Status: accepted
- Branch: iteration/015-calibrated-popularity-weight
- Parent commit: bc8ff09ad237ed5b7b7570855c936ce79f2c6947
- Started at: 2026-08-29T10:23:19.860415+00:00
- Finished at: 2026-08-29T10:27:39.917425+00:00
- Result: experiments/results/iter-015.json
- Gate report: experiments/results/iter-015-gate.json
- Agent mode: off
- Agent model: deterministic rule path
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

Iter-014 的安全 popularity weight 1.0 已把 TechnicalScore 提升到 0.903268，但
仍有 43 个命中不在 rank 1。先前分差诊断显示非 rank-1 且目标更热门的比较中，
popularity 翻转阈值中位数 0.811、75 分位 1.828、90 分位 5.793。固定安全路由下的
全量灵敏度实验为：weight 2.0 得 0.915605，4.0 得 0.923702，8.0 回退到 0.912293
并新增 miss；因此性能在 4 到 8 之间出现明确拐点。

## 可证伪假设

如果把已隔离安全路由的 popularity weight 从 1.0 校准为 4.0，仍低于极端 8.0，
则更多同文本证据目标会升至 rank 1，同时不会让热门错误候选造成新 miss。预计
HitRate 维持 0.99、MRR≥0.87、MTTC≤3.0、TechnicalScore≥0.92，Override 与
iter-014 完全一致；任一门禁失败则拒绝。

## 修改范围

- 计划修改：仅将 `ShoppingAgentHarness._popularity_weight` 的 safe-route 返回值从
  1.0 调整为 4.0，并同步单元测试。
- 明确不修改：安全路由判定、流行度公式/封顶、所有文本评分、shortlist、冻结资产。
- 风险：目标少见而干扰项热门时排序会恶化；8.0 实验已证明该风险，本轮选择已测
  平台前的 4.0，保留 HitRate/场景门禁，不继续细调 5/6 以避免公开集过拟合。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.990 |
| MRR | 0.839893 |
| MTTC | 3.185 |
| Efficiency | 0.7815 |
| TechnicalScore | 0.903268 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.990 | 0.990 | 0.000 |
| MRR | 0.839893 | 0.880006 | +0.040113 |
| MTTC | 3.185 | 2.765 | -0.420 |
| Efficiency | 0.7815 | 0.8235 | +0.0420 |
| TechnicalScore | 0.903268 | 0.923702 | +0.020434 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

- 保护组：iter-014 两个 miss、所有 Override、低 popularity 目标；不允许新增 miss。
- 内存完整诊断 weight 4.0：HitRate 0.99、MRR 0.880006、MTTC 2.765、主分
  0.923702；weight 8.0 新增 `public_0076` miss，仅作风险证据，不编码特例。
- 实际正式结果精确复现 weight 4.0 诊断；miss 仍为 2，所有普通场景 MRR 提升，
  Override 指标完全不变，reported token usage 为 0。

## 决策

- Decision: accepted
- Reason: TechnicalScore +0.020434，MRR 与 MTTC 同时显著改善，HitRate/Override
  不回退；1/2/4/8 灵敏度曲线提供了明确拐点证据，普通门禁通过。
- Commit: immutable commit referenced by iter-015
- Tag: iter-015

## 下一步

下一轮从本 accepted 版本开始，最大剩余差距是 Intent Override 的 MRR 0.655595、
MTTC 5.0；只探索 override 真正发生后的排序/问题策略，不改变其前态。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-015.json
- Gate: experiments/results/iter-015-gate.json
- HitRate@10: 0.99
- MRR: 0.880006
- MTTC: 2.765
- Efficiency: 0.8235
- TechnicalScore: 0.923702
- Intent Override HitRate@10: 0.966667
