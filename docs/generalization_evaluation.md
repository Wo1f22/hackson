# 泛化评测与复现说明

## 结论与选择

本轮不再以已经分析过的公开 200、旧 390、comparison 900 或 stress 400
单独调参。模块选择在预注册的 B0–B4 嵌套消融上完成，最终锁定 **B2**：
状态解析修复、基础多路召回、带安全出口的渐进 shortlist，以及按候选覆盖率和拆分
能力选择属性的动态提问。B3 和 B4 代码作为关闭的实验开关保留，但不进入默认路径。

```text
B0 基础召回、状态解析修复、固定提问、每轮 Top10
B1 B0 + 1/1/1/2/4/10 shortlist 与安全出口
B2 B1 + 候选分裂/覆盖率驱动的动态提问（默认）
B3 B2 + 类别切换与 override 缓存恢复增强
B4 B3 + 仅语义近似平局时的 log1p(popularity) tie-break
```

默认配置是 `SHOPPING_ABLATION=B2`；`B3`/`B4` 的单模块增益置信区间跨过
0，因此没有被纳入默认组合。

## 状态审计

动态评测逐轮写出两个完全分离的对象：

- `intended_state`：模拟用户在当前轮应该表达出的状态；
- `agent_state`：Agent 实际得到的 category、must、prefer、exclude、override、
  no-preference 以及事件约束。

每条约束保存 `attribute/value/polarity/source_turn/category_scope`，改口时按属性
选择性撤销，历史事件进入 `superseded_constraints`。Trace 仅用于离线审计；Agent
调用过程中不会收到 target ID、场景标签或 intended state。

在 comparison v2 上，旧版本的 category/must/prefer recall 分别只有
0.335021/0.066374/0.269096。锁定 B2 的对应 F1 为
1.000000/0.750851/0.700465；这解释了增益主要来自状态正确性，而不是商品热度。
全新 final comparison v3 的逐字段审计如下：

| 字段 | Precision | Recall | F1 | 逐轮完全一致率 |
|---|---:|---:|---:|---:|
| category | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| must | 0.802956 | 0.709081 | 0.753104 | 0.749221 |
| prefer | 0.649614 | 0.776322 | 0.707339 | 0.637072 |
| exclude | 1.000000 | 0.892241 | 0.943052 | 0.980530 |
| override | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| no-preference | 1.000000 | 0.848210 | 0.917872 | 0.893692 |

## 逐模块消融

comparison v2 使用官方比例 900 条；stress v2 使用四场景均衡 400 条。表中每行都
是一次完整离线评测，LLM 关闭且 token 为 0。

| 数据集 | 版本 | Hit@10 | MRR | MTTC | TechnicalScore | Override Hit@10 |
|---|---|---:|---:|---:|---:|---:|
| comparison v2 | 旧基线 | 0.782222 | 0.527388 | 6.363333 | 0.642061 | 0.400000 |
| comparison v2 | B0 | 0.987778 | 0.546950 | 3.786667 | 0.802241 | 0.985185 |
| comparison v2 | B1 | 0.987778 | 0.548240 | 3.805556 | 0.802250 | 0.985185 |
| comparison v2 | B2（消融） | 0.991111 | 0.585630 | 3.147778 | 0.828289 | 0.992593 |
| comparison v2 | B3 | 0.991111 | 0.584545 | 3.156667 | 0.827786 | 0.992593 |
| comparison v2 | B4 | 0.992222 | 0.584133 | 3.143333 | 0.828484 | 0.992593 |
| stress v2 | 旧基线 | 0.725000 | 0.457071 | 7.027500 | 0.579071 | 0.420000 |
| stress v2 | B0 | 0.997500 | 0.550280 | 4.097500 | 0.801884 | 1.000000 |
| stress v2 | B1 | 0.997500 | 0.550280 | 4.097500 | 0.801884 | 1.000000 |
| stress v2 | B2（消融） | 0.997500 | 0.595161 | 3.440000 | 0.828498 | 1.000000 |
| stress v2 | B3 | 0.997500 | 0.604239 | 3.487500 | 0.830272 | 1.000000 |
| stress v2 | B4 | 0.997500 | 0.605064 | 3.490000 | 0.830469 | 1.000000 |

完成通用 feature facet 后又完整重跑了锁定 B2：comparison v2 为
Hit@10 0.991111、MRR 0.551496、MTTC 3.152222、TechnicalScore 0.817960；
stress v2 为 0.997500/0.578517/3.472500/0.822855。相对 B1 的配对
TechnicalScore 增益分别为 0.01570992，95% CI
`[0.00933587, 0.02224026]`，以及 0.02097113，95% CI
`[0.01212029, 0.02983661]`，均通过场景和工程保护。B2→B3 和 B3→B4
的预注册消融区间跨过 0，按门禁撤回。B4 的热度开/关结果由上表 B3/B4
单独报告。

## 锁定后测试集

算法锁定后生成 v3，排除 public、comparison v2 和 stress v2 中已经消费的 target，
然后只运行一次默认 B2。此结果不再反馈到算法修改。

| 数据集 | 样本 | Hit@10 | MRR | MTTC | Efficiency | TechnicalScore | p95 ms | 异常率 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| final comparison v3 | 800 | 0.988750 | 0.566373 | 3.221250 | 0.777875 | 0.819862 | 311.7702 | 0.000000 |
| final stress v3 | 400 | 0.995000 | 0.574637 | 3.402500 | 0.759750 | 0.821841 | 332.5471 | 0.000000 |

final comparison v3 的四场景 Hit@10 为 Boundary 1.00、Browsing 0.99375、
Buying 0.98750、Intent Override 0.97500；final stress v3 为
1.00/0.99/1.00/0.99。全程 API token 为 0。未命中样例保留在原始结果中，
没有添加 sample/target 特例，也没有根据 v3 修改算法。

## 数据与哈希

| 资产 | SHA-256 |
|---|---|
| `data/catalog.jsonl` | `da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67` |
| `data/public_set.jsonl` | `857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579` |
| `comparison_v2.jsonl` | `30121422b2d2fbf182f387d90833e733fa66da954c0fedde5660f337a28b6ea7` |
| `stress_v2.jsonl` | `1d69b327f8d5c2a1d7988bee1e9bccb98ccaa1afdcb9c784a5779c19aaf8c3e5` |
| `final_comparison_v3.jsonl` | `f96a2414f92b0a648358a9f6eff6954556f106e2926403597f5284d7ce18eb3e` |
| `final_stress_v3.jsonl` | `8d95811d9b3ad518b0d5ad25962b52de63ff79d455d81d050a332d6e0b70f77a` |

精确场景数、seed、排除集哈希及结果 trace 哈希见
`experiments/datasets/*manifest.json` 和每份结果的 `run_metadata`。

## 复现命令

```powershell
$env:SHOPPING_LLM_MODE='off'
$env:SHOPPING_ABLATION='B2'
.\.venv\Scripts\python.exe -m unittest discover -v

.\.venv\Scripts\python.exe scripts\run_dynamic_eval.py `
  --dataset experiments\datasets\comparison_v2.jsonl `
  --output experiments\results\reproduced-comparison-v2.json `
  --trace experiments\traces\reproduced-comparison-v2.jsonl `
  --mode off --ablation B2

.\.venv\Scripts\python.exe scripts\compare_dynamic_results.py `
  --baseline experiments\results\iter-020-comparison-v2-B1.json `
  --candidate experiments\results\reproduced-comparison-v2.json `
  --output experiments\results\reproduced-generalization-gate.json `
  --config config\generalization_gate.json
```

依赖固定在 `requirements.txt`。`scripts/run_dynamic_eval.py` 会把 Git 分支、commit、
dirty 状态、模型模式、数据/catalog/trace SHA-256、延迟、异常和 token 写进结果 JSON。
冻结 evaluator 和数据资产未被修改。
