# Iteration 018 — recipient-run-guide

## 元信息

- Status: accepted
- Branch: iteration/018-recipient-run-guide
- Parent commit: d0882d7bbfa6c495b6aeb4c1174dae521bd7f50d
- Started at: 2026-08-29T12:19:08.725460+00:00
- Finished at: 2026-08-29T12:25:36.490303+00:00
- Result: experiments/results/iter-018.json
- Gate report: experiments/results/iter-018-gate.json
- Agent mode: `off`
- Agent model: none (deterministic path)
- Dataset SHA256: 857259f7a438e6188ac63e18995b6ff4489bfcfc4a716a798b9a2aa0ee8f7579
- Catalog SHA256: da979b05a68af864cb0dcf9ee6a81c010c7e66a57978ad286c7a2e005fc69a67

## 当前问题

仓库缺少一份面向非开发成员的 Windows 交付运行手册。现有 README 同时包含比赛
规范、开发迭代和 Linux 解压命令，接收者容易漏掉未纳入 Git 的大文件
`data/catalog.jsonl`，也容易把 Markdown 链接、PowerShell 提示符或占位符当作命令
粘贴，最终出现“不是 Git 仓库”“找不到 git”或“找不到 catalog”的错误。

## 可证伪假设

如果增加一份按角色拆分、逐行可复制并包含校验与故障排查的 Windows 手册，新的
接收者就可以从空电脑复现固定演示和完整公开集评分。该改动只涉及文档，推荐指标
应与 Iteration 017 完全相同；任何指标变化都表明本轮发生了非预期的代码或评测资产
变化。

## 修改范围

- 计划修改：新增 `docs/recipient_windows_run_guide.md`，并从 README 链接该手册。
- 明确不修改：Agent、检索与排序逻辑、Prompt、冻结数据、模拟用户和评分公式。
- 风险：商品目录未被 Git 跟踪；提供者若没有通过 Release 或其他受控渠道分发该
  文件，对方仅克隆仓库仍无法运行。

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
| HitRate@10 | 0.990000 | 0.990000 | 0.000000 |
| MRR | 0.917542 | 0.917542 | 0.000000 |
| MTTC | 2.735000 | 2.735000 | 0.000000 |
| Efficiency | 0.826500 | 0.826500 | 0.000000 |
| TechnicalScore | 0.935563 | 0.935563 | 0.000000 |
| Intent Override HitRate@10 | 0.966667 | 0.966667 | 0.000000 |

## 失败案例

本轮为交付文档改动，失败集与 Iteration 017 完全一致：

- `public_0020`：buying 场景未命中。
- `public_0144`：intent_override 场景未命中。

没有修改推荐算法，也没有针对 target id 增加规则。

## 决策

- Decision: accepted
- Reason: 21 项单元测试通过，200 会话完整评测与基线逐项相同；门禁使用仅限基础
  设施/文档改动的 `--allow-equal` 后通过。未调用 API，token 使用量为 0。
- Commit: immutable commit referenced by iter-018
- Tag: iter-018

## 下一步

后续算法优化从此 accepted 分支继续；优先研究在不损害 HitRate@10 的前提下降低
boundary 场景首命中轮次并提高剩余低排名会话的 MRR。

## 自动收尾记录

- Unit test exit code: 0
- Decision: accepted
- Result: experiments/results/iter-018.json
- Gate: experiments/results/iter-018-gate.json
- HitRate@10: 0.99
- MRR: 0.917542
- MTTC: 2.735
- Efficiency: 0.8265
- TechnicalScore: 0.935563
- Intent Override HitRate@10: 0.966667
