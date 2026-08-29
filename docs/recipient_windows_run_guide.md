# 商品推荐 Agent：Windows 交付与运行说明

这份说明供第一次接触本项目的成员使用。按照顺序执行后，可以在 Windows 电脑上
运行固定演示、单元测试和完整公开集评测。

## 先看这三条

1. PowerShell 命令要**一行一行执行**。
2. 不要复制窗口左侧的 `PS C:\...>`，也不要输入 PowerShell 自动显示的 `>>`。
3. 商品目录 `data/catalog.jsonl` 没有存进 Git；只有代码仓库还不能运行，必须另外
   获取这个文件。

当前推荐复现版本：

```text
分支：iteration/017-recalibrated-shortlist
标签：iter-017
提交：d0882d7bbfa6c495b6aeb4c1174dae521bd7f50d
```

## 一、项目提供者需要准备什么

请向接收者提供以下内容：

- GitHub 仓库地址：`https://github.com/Wo1f22/hackson.git`
- 商品目录：`catalog.jsonl`，或压缩后的 `catalog.jsonl.gz`
- 本说明文件

`catalog.jsonl` 大约 60 MB，并且已被 `.gitignore` 排除。不要强行把它提交到普通
Git 历史。可以在确认比赛数据分发规则允许后，将压缩包上传到 GitHub Release，或
通过团队网盘发送。

如果仓库是私有仓库，还需要在 GitHub 仓库的 `Settings → Collaborators` 中邀请
接收者。对方必须使用获得权限的 GitHub 账号登录。

## 二、接收者需要安装的软件

在接收者的电脑上安装：

- Git for Windows
- Python 3.10 或更高版本；安装时勾选 `Add Python to PATH`
- 7-Zip；仅在收到的是 `.gz` 压缩文件时需要

安装完成后关闭并重新打开 PowerShell，然后逐行检查：

```powershell
git --version
```

```powershell
py --version
```

两条命令都显示版本号才能继续。如果提示“无法将 git 识别为命令”，需要重新安装
Git，或在安装后重启 PowerShell。

## 三、下载指定版本的代码

下面使用 `C:\Projects\hackson` 作为安装目录。如果需要其他目录，可把所有命令中的
`C:\Projects` 换成自己的路径。

创建并进入工作目录：

```powershell
New-Item -ItemType Directory -Force -Path "C:\Projects"
```

```powershell
Set-Location -LiteralPath "C:\Projects"
```

克隆仓库：

```powershell
git clone "https://github.com/Wo1f22/hackson.git"
```

进入仓库：

```powershell
Set-Location -LiteralPath "C:\Projects\hackson"
```

切换到推荐版本：

```powershell
git switch iteration/017-recalibrated-shortlist
```

检查当前位置和版本：

```powershell
Get-Location
```

```powershell
git branch --show-current
```

正常情况下，当前位置以 `C:\Projects\hackson` 结尾，分支显示
`iteration/017-recalibrated-shortlist`。

> 不要复制形如 `[https://...](https://...)` 的 Markdown 链接，不要输入
> `<你的仓库地址>`。`git clone` 后面只能使用上方命令中引号里的真实网址。

## 四、放置并校验商品目录

如果收到的是 `catalog.jsonl`，直接把它复制到：

```text
C:\Projects\hackson\data\catalog.jsonl
```

如果收到的是 `catalog.jsonl.gz`：

1. 右键压缩包。
2. 选择 `7-Zip → 解压到当前位置`。
3. 把解压得到的 `catalog.jsonl` 移动到上面的 `data` 文件夹。

回到项目根目录后检查文件：

```powershell
Test-Path -LiteralPath ".\data\catalog.jsonl"
```

必须返回：

```text
True
```

校验 SHA256：

```powershell
(Get-FileHash -LiteralPath ".\data\catalog.jsonl" -Algorithm SHA256).Hash
```

正确结果为：

```text
DA979B05A68AF864CB0DCF9EE6A81C010C7E66A57978AD286C7A2E005FC69A67
```

如果哈希不同，不要继续评分；重新下载商品目录，避免文件不完整或版本错误。

## 五、创建 Python 环境

以下命令都要在 `C:\Projects\hackson` 中执行。

创建项目独立的虚拟环境：

```powershell
py -m venv .venv
```

升级安装工具：

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

安装依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

这里直接调用虚拟环境里的 Python，不需要执行 `Activate.ps1`，因此不会遇到常见的
PowerShell 脚本执行策略问题。

## 六、运行项目

### 1. 设置确定性模式

```powershell
$env:SHOPPING_LLM_MODE = "off"
```

该设置只对当前 PowerShell 窗口有效。重新打开窗口后需要再次执行。`off` 模式不调用
外部模型，不需要 OpenAI API Key，也不会产生 API 费用。

### 2. 运行单元测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

命令最后应显示 `OK`。如果出现 `FAILED` 或 `ERROR`，先不要进行完整评分。

### 3. 运行固定三轮演示

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_agent
```

演示会自动运行三轮预设对话，并打印意图、当前约束、被替换约束、用户画像、提问
属性和推荐结果。它不是交互式聊天窗口，不需要手动输入消息。

### 4. 运行完整公开集评测

```powershell
.\.venv\Scripts\python.exe scripts\run_eval.py --iteration 017 --mode off --output results.json
```

完整评测包含 200 个会话，通常需要约两分钟，运行期间不要关闭窗口。结束后项目根
目录会生成 `results.json`。

## 七、查看评测结果

在 PowerShell 中读取结果：

```powershell
$result = Get-Content -Raw -LiteralPath ".\results.json" | ConvertFrom-Json
```

```powershell
$result | Select-Object hit_rate_at_10,mrr,mttc,efficiency,recommended_technical_score
```

相同代码、数据和确定性模式下，结果应接近：

| 指标 | 参考值 |
|---|---:|
| HitRate@10 | 0.990000 |
| MRR | 0.917542 |
| MTTC | 2.735000 |
| Efficiency | 0.826500 |
| TechnicalScore | 0.935563 |

如果结果有明显差异，依次检查分支、商品目录哈希和
`SHOPPING_LLM_MODE` 是否为 `off`。

## 八、以后再次运行

安装和创建虚拟环境只需做一次。以后重新打开 PowerShell，只需逐行运行：

```powershell
Set-Location -LiteralPath "C:\Projects\hackson"
```

```powershell
$env:SHOPPING_LLM_MODE = "off"
```

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_agent
```

需要重新评分时，将最后一条换成：

```powershell
.\.venv\Scripts\python.exe scripts\run_eval.py --iteration 017 --mode off --output results.json
```

## 九、常见错误

### `git` 无法识别

Git 未安装，或安装后 PowerShell 没有重启。安装 Git for Windows 后重新打开窗口。

### `py` 无法识别

Python 未安装，或安装时没有加入 PATH。重新运行 Python 安装程序并启用 PATH。

### `fatal: not a git repository`

当前不在项目目录。执行：

```powershell
Set-Location -LiteralPath "C:\Projects\hackson"
```

### `remote origin already exists`

接收者只需要执行 `git clone`，不需要执行 `git remote add origin`。

### 找不到 `data/catalog.jsonl`

商品目录没有下载、没有解压，或放错了目录。运行：

```powershell
Test-Path -LiteralPath ".\data\catalog.jsonl"
```

直到返回 `True` 再继续。

### 克隆私有仓库失败

确认项目提供者已经邀请当前 GitHub 账号，并在浏览器登录或完成 Git 凭据验证。

### 安装依赖失败

先确认网络正常，再执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果仍然失败，把 PowerShell 中从第一行红色错误开始的完整内容发给项目负责人，不要
只截取最后一行。

## 十、安全提醒

- 确定性模式不需要任何 API Key。
- 不要把 `OPENAI_API_KEY` 发到群聊、截图或提交到 GitHub。
- 不要修改 `data/public_set.jsonl`、评测器或评分配置来改变公开集分数。
- 不要把 `.venv` 文件夹打包给别人；每台电脑都应按本说明重新创建环境。
