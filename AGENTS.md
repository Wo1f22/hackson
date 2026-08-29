# 商品推荐 Agent：Codex 自主迭代协议

## 任务目标

在最多 10 轮对话内找到隐藏目标商品，并尽可能把目标排在 Top 10 前列。
主指标严格使用比赛定义：HitRate@10、MRR、MTTC、Efficiency 和
`recommended_technical_score`。

当前可复现基线位于 `final-results.json`：HitRate@10 0.94、MRR 0.539345、
MTTC 3.425、TechnicalScore 0.783303。当前最明显的薄弱场景是
`intent_override`，但每个改动都必须用完整公开集验证，不能只优化单个样例。

## 每次开始工作前

按顺序阅读：

1. `docs/competition_specification.md`
2. `docs/agent_harness_architecture.md`
3. `docs/autonomous_iteration.md`
4. `config/evaluation_gate.json`
5. 最近一份 `docs/iterations/iter-*.md`

`data/public_set.jsonl`、`evaluator/local_evaluator.py`、
`docs/evaluation_config.json` 和比赛规范属于冻结评测资产。不得为了提高分数修改
标签、目标商品、模拟用户逻辑或评分公式。

## 强制迭代顺序

1. 从最近一个 accepted 版本开始，不从 rejected 分支继续。
2. 运行 `python scripts/iteration.py start --slug <hypothesis>` 创建新分支和方案文档。
3. 修改代码前，补全新建文档里的问题、假设、基线、范围和预期结果。
4. 每轮只验证一个主要假设；优先最小、可归因的改动。
5. 运行 `python -m unittest discover -v`。
6. 运行 `python scripts/run_eval.py --iteration NNN --mode off`。
7. 运行 `python scripts/check_gate.py --result experiments/results/iter-NNN.json --baseline <最近 accepted 结果>`。
8. 将指标、失败样例、模型、数据哈希和 accepted/rejected 结论写入迭代文档。
9. 使用 `python scripts/iteration.py finish --iteration NNN --baseline <最近 accepted 结果>`
   保存提交和不可变标签；配置远程后追加 `--push`。
10. accepted 和 rejected 分支都保留。下一轮只从最近 accepted 分支创建。

基础设施改动预期不改变推荐指标时，门禁和 finish 可使用 `--allow-equal`；算法或
Prompt 优化不得使用该选项掩盖“没有提升”。

## 停止条件

满足 `config/evaluation_gate.json` 中的 target，或出现以下任一情况时停止并总结：

- 总迭代达到 8 次；
- 连续 3 次算法迭代没有提升综合分；
- 预计 API 费用超过 `EVAL_BUDGET_USD`；
- 缺少必要数据、密钥、网络或远程仓库，且本地替代方案已用尽。

停止时报告最佳分支、commit、标签、结果文件、各场景指标、失败样例和下一步。

## Git 保护规则

- `main` 只保存稳定基线，不直接在 main 开发或 push。
- 分支名固定为 `iteration/NNN-description`。
- 禁止 `commit --amend`、`push --force`、`reset --hard`、删除已发布分支或标签。
- 不覆盖 `final-results.json`；新的原始结果写入 `experiments/results/`。
- 若没有 `origin`，完成本地 commit/tag 并明确报告，不伪造“已推送”。

## API 与密钥

- 模型用途记录在 `config/models.yaml`；运行时模型从环境变量读取。
- 密钥只能来自 `OPENAI_API_KEY`，绝不写入源码、文档、结果或 Git。
- 不读取、打印、回显或提交 `.env`；只提交 `.env.example`。
- 默认先用 `SHOPPING_LLM_MODE=off` 建立确定性可复现结果，再单独评估 API 增量。
- 任何 LLM 路径失败都必须回退到确定性路径，不能让一次 API 失败造成整场 miss。

## 完成定义

一个迭代只有在方案文档、代码、单元测试、完整评测、门禁报告、Git commit 和标签
都存在时才算完成。若配置了远程仓库，还必须成功推送迭代分支和标签。
