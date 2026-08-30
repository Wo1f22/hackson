# Iteration 020 — modular-generalization-stack

## 元信息

- Status: accepted
- Branch: iteration/020-modular-generalization-stack
- Parent commit: 540dbd9f5a518c3cd0cb4d1d31e020748ad831aa
- Started at: 2026-08-30T05:10:06.071372+00:00
- Finished at: 2026-08-30T06:10:47.816532+00:00
- Result: experiments/results/iter-020.json
- Gate report: experiments/results/iter-020-generalization-gate-comparison-baseline-to-B2.json
- Agent mode: deterministic, SHOPPING_LLM_MODE=off, SHOPPING_ABLATION=B2
- Agent model: none
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

未消费 comparison v2 的 TechnicalScore 只有 0.642061，均衡 stress v2 只有
0.579071；Intent Override Hit@10 分别为 0.40/0.42。逐轮审计显示 category、must、
prefer recall 仅 0.335/0.066/0.269。当前 Override 识别后会删除全部非 category
约束，渐进 shortlist 没有安全出口，提问包含模板校准的 material 倾向，热度最高
可加接近 8 分而不是只做 tie-break。

## 可证伪假设

如果先修复模板级状态解析并把 shortlist、动态提问、Override 恢复和受限热度拆成
预先定义的 B0–B4 嵌套开关，那么 comparison v2 上每增加一个有效模块都应提高配对
TechnicalScore，且 95% bootstrap CI 下界大于 0；任何模块若使任一场景 Hit@10 相对
前一层下降超过 0.01，就撤回到前一层。最终候选还必须在均衡 stress v2 保持增益，
公开集不得出现超过现有门禁的回退。

## 修改范围

- 计划修改：扩展 Intent 模板级解析；为约束增加 `category_scope`；选择性撤销被替换
  属性；实现 B0–B4 配置、shortlist 安全出口、候选分裂提问和受限 popularity
  tie-break；新增配对 bootstrap/场景/工程门禁和单元测试。
- 明确不修改：冻结公开集、catalog、`evaluator/local_evaluator.py`、评分公式、动态
  dataset target/场景；不增加 target/sample 特例，不调用 LLM。
- 风险：更宽 Top10 会降低某些后续轮次的 rank-first MRR；更通用模板可能产生误
  抽取；因此按 B0–B4 逐层比较并保留前一层作为可回退版本。

## 基线

| 指标 | 数值 |
|---|---:|
| HitRate@10 | 0.990000 |
| MRR | 0.917542 |
| MTTC | 2.735000 |
| Efficiency | 0.826500 |
| TechnicalScore | 0.935563 |
| Intent Override HitRate@10 | 0.966667 |

## 测试结果

| 指标 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| HitRate@10 | 0.782222 | 0.991111 | +0.208889 |
| MRR | 0.527388 | 0.551496 | +0.024108 |
| MTTC | 6.363333 | 3.152222 | -3.211111 |
| Efficiency | 0.463667 | 0.784778 | +0.321111 |
| TechnicalScore | 0.642061 | 0.817960 | +0.175899 |
| Intent Override HitRate@10 | 0.400000 | 0.992593 | +0.592593 |

comparison v2 的配对 TechnicalScore 增益 95% CI 为
`[0.15184249, 0.19997210]`；相对 B1 的增益为 0.01570992，95% CI
`[0.00933587, 0.02224026]`。四个场景的 Hit@10 均未下降，p95 305.5082 ms、
异常率 0、API token 0。均衡 stress v2 相对旧基线增益 0.24378363，95% CI
`[0.20798420, 0.28020336]`。

算法锁定后一次性评测：final comparison v3（800）Hit@10 0.988750、MRR
0.566373、MTTC 3.221250、TechnicalScore 0.819862；final stress v3（400）
0.995000/0.574637/3.402500/0.821841。两者零异常、零 token，数据 SHA-256
分别为 `f96a2414f92b0a648358a9f6eff6954556f106e2926403597f5284d7ce18eb3e`
和 `8d95811d9b3ad518b0d5ad25962b52de63ff79d455d81d050a332d6e0b70f77a`。

## 失败案例

- final comparison v3 有 9/800 未命中，分布在
  `0168/0377/0385/0391/0413/0433/0463/0521/0732`；未增加 ID 特例。
- final stress v3 的 `0102` 暴露了 “instead of old, need new” 句式仍可能把旧材质
  重新抽成 prefer；`0279` 的状态解析基本正确，但硬约束商品未进入最终 Top10。
  这两个样例只记录为后续假设，算法在看到 v3 后保持锁定。
- final comparison v3 状态 F1：category 1.000000、must 0.753104、prefer
  0.707339、exclude 0.943052、override 1.000000、no-preference 0.917872。
- 旧公开集的标准回归为 Hit@10 0.935、MRR 0.575401、MTTC 3.725、
  TechnicalScore 0.785620，达到所有绝对门槛，但相对 Iter019 在该公开集上的
  0.935563 过拟合高分回退；失败报告保存在 `iter-020-gate.json`，未用于继续调参。

## 决策

- Decision: accepted
- Reason: 未消费动态集的配对 CI 下界大于 0，场景、延迟、异常和 token 门禁全部
  通过；B3/B4 增益区间跨 0，默认撤回到 B2。旧公开集相对门禁失败作为独立回归
  报告保留，不覆盖泛化决策。
- Commit: immutable commit referenced by iter-020
- Tag: iter-020

## 下一步

下一轮若继续，必须新建并预先冻结 v4；最高价值假设是处理 override 句式中旧值被
词典扫描重新激活，以及提升 no-preference 同义模板 recall。不得再用 v2/v3 调参。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-020.json
- Gate: experiments/results/iter-020-generalization-gate-comparison-baseline-to-B2.json
- HitRate@10: 0.935
- MRR: 0.575401
- MTTC: 3.725
- Efficiency: 0.7275
- TechnicalScore: 0.78562
- Intent Override HitRate@10: 0.766667
