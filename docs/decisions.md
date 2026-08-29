# 架构与实验决策日志

## ADR-001：确定性评测是唯一排名真值

- 状态：accepted
- 决策：HitRate、MRR、MTTC 和 TechnicalScore 只使用本地 evaluator 计算。
- 原因：比赛按精确 `parent_asin`、排名和轮次评分，LLM judge 不能替代确定性指标。

## ADR-002：规则优先、LLM 低置信度回退

- 状态：accepted
- 决策：默认 `SHOPPING_LLM_MODE=off`；API 实验在独立结果中验证。
- 原因：保持低成本、低延迟和可复现性，避免 API 故障造成 miss。

## ADR-003：方案、结果和 Git 分支组成一个实验单元

- 状态：accepted
- 决策：每轮使用 `iteration/NNN-*`、`docs/iterations/iter-NNN.md`、
  `experiments/results/iter-NNN.json` 和 `iter-NNN` 标签。
- 原因：accepted 与 rejected 都能完整复盘，后续修改不会覆盖证据。

## ADR-004：密钥与模型配置分离

- 状态：accepted
- 决策：模型用途提交到 `config/models.yaml`，密钥只读 `OPENAI_API_KEY`。
- 原因：模型选择需要可复现，密钥必须保持本地且不可进入 Git。

## ADR-005：当前优化重点

- 状态：accepted
- 决策：优先调查 intent override 的旧约束退休、重写查询和重排时机。
- 证据：现有公开集 intent_override HitRate@10 为 0.766667，明显低于 buying 和
  browsing。
- 限制：不得针对具体 sample id 或目标商品写特例。
