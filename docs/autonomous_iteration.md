# Codex 自主迭代操作手册

这套流程把“想法、实现、证据和 Git 历史”绑定成一个不可覆盖的实验单元。
`AGENTS.md` 是 Codex 自动读取的入口，本文件解释人工操作和失败恢复。

## 一次性准备

### Python

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 密钥

默认 `SHOPPING_LLM_MODE=off` 不需要 API Key。启用 API 路径时，优先在 Windows
用户环境变量中设置 `OPENAI_API_KEY`，然后完全重启 Codex。真实值不得写入本仓库。

`.env.example` 只说明所需变量。若团队选择本地 `.env`，该文件已经被
`.gitignore` 排除；不要把它添加到 Worktree 或分享给队友，除非明确接受本地副本
中也包含密钥。

### Codex 权限

在桌面端 Settings > General > Permissions 启用 Auto-review，然后在本任务选择
Approve for me。保持工作区边界为本仓库，不建议使用 Full access。

项目的 `.codex/rules/default.rules` 只允许精确的本地 Git 读写前缀，并明确禁止
force push、hard reset 和删除实验分支。首次打开项目时需要信任项目级 `.codex`
配置。网络访问和 push 仍交给 Auto-review。

### Git 远程

本地流程不依赖远程。需要备份时配置：

```powershell
git remote add origin <repository-url>
git remote -v
```

给远程 `main` 开启分支保护。Codex 只推送 `iteration/*` 和对应标签。

## 标准实验流程

### 查看状态

```powershell
.\.venv\Scripts\python.exe scripts\iteration.py status
```

确认当前版本是最近 accepted 版本，工作区没有未记录修改。

### 创建实验

```powershell
.\.venv\Scripts\python.exe scripts\iteration.py start --slug override-memory
```

脚本创建 `iteration/NNN-override-memory` 分支和
`docs/iterations/iter-NNN.md` 方案文档。先补全方案，再改代码。每次只验证一个
可证伪假设。

### 测试和完整公开集评测

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe scripts\run_eval.py --iteration NNN --mode off
```

结果写入 `experiments/results/iter-NNN.json`，包含 Git、模型、数据哈希、耗时和
完整 session 指标。不要覆盖 `final-results.json`。

如果验证 LLM 增量，另跑一个带后缀的结果，不要替代确定性基线：

```powershell
$env:SHOPPING_LLM_MODE='auto'
.\.venv\Scripts\python.exe scripts\run_eval.py --iteration NNN --mode auto --suffix llm
```

### 评测门禁

```powershell
.\.venv\Scripts\python.exe scripts\check_gate.py --result experiments\results\iter-NNN.json --baseline <最近-accepted-结果> --report experiments\results\iter-NNN-gate.json
```

算法迭代需要主分提高，并且关键指标不能超过允许回退。只修改基础设施、预期分数
完全相同时才可加 `--allow-equal`。

### 结束并保存

```powershell
.\.venv\Scripts\python.exe scripts\iteration.py finish --iteration NNN --baseline <最近-accepted-结果>
```

配置 `origin` 后加 `--push`。finish 会再次运行单元测试和完整评测、更新文档、
创建 commit 和不可变标签。门禁失败的版本标记为 rejected，但仍然提交保存。

若预先注册的泛化实验明确要求用未消费动态集的配对置信区间作最终门禁，可在仍然
运行并保存公开集回归的同时指定：

```powershell
.\.venv\Scripts\python.exe scripts\iteration.py finish --iteration NNN `
  --baseline <最近-accepted-公开集结果> `
  --decision-report experiments\results\<paired-generalization-gate>.json
```

`--decision-report` 不跳过单元测试、公开集评测或旧门禁；它只明确哪一份已生成的
门禁报告拥有本轮决策权。两份报告都必须提交，避免掩盖公开集回退。

## 分支规则

```text
main
└─ iteration/001-autonomous-harness   accepted
   ├─ iteration/002-hypothesis-a      rejected
   └─ iteration/003-hypothesis-b      accepted
```

若 002 rejected，003 必须从 001 而不是 002 创建。

## 测试集纪律

- 公开集用于开发，但不能按单个 target ID 写特例。
- 冻结模拟器、标签和评分公式。
- 每轮保存全部失败 sample id，并按 scenario 汇总。
- 优先修复成组失败模式，例如 intent override 后旧约束没有退休。
- 最终提交前至少重新跑一次全量公开集和演示对话。
- LLM judge 只能评估自然度或解释质量；目标命中、排名和轮数由确定性代码计算。

## API 预算

`EVAL_BUDGET_USD` 是停止预算，不是允许脚本输出密钥的理由。每次 API 实验记录：

- 精确模型名；
- LLM 模式和阈值；
- prompt/completion tokens；
- 总耗时；
- 失败与回退次数；
- 与纯规则结果的真实增量。

如果 API 不可用，继续完成 off 模式评测并把 API 验证标记为 blocked，不伪造结果。

## 恢复失败

- 没有远程：保留本地 commit/tag，在总结中报告“未推送：缺少 origin”。
- API Key 缺失：使用 off 模式，API 实验单独标记 blocked。
- 单元测试失败：迭代标为 rejected，但保留证据。
- 门禁失败：保留 rejected 分支，从最近 accepted 分支开始下一轮。
- 脚本中断：运行 `python scripts/iteration.py status` 检查分支、文档和结果。
