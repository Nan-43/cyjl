# 同济 AGI 双模型（DeepSeek + Qwen）评审操作指南

`tools/tongji_model_review.py` 完全基于 **Python 3 标准库**实现，**无需执行 `pip install`**。  
只需在 **同济大学校园网** 或 **同济 VPN** 环境下，于项目根目录运行以下命令即可完成审稿。

> **安全说明**：API Key 仅从环境变量 `TONGJI_AGI_API_KEY` 读取（未设置时在终端通过隐藏输入提示录入，不回显），绝不会打印、记录或写入 `review_round*.md` / `review_round*.json`。

---

## 一、检查可用模型（`--check`）

先设置环境变量（仅在当前终端会话生效），再查看同济 AGI 网关返回的全部模型以及脚本自动匹配的 DeepSeek / Qwen 模型 ID。

### Windows PowerShell
```powershell
$env:TONGJI_AGI_API_KEY = "你的同济AGI_API_Key"
python tools/tongji_model_review.py --check
```

### macOS / Linux (bash / zsh)
```bash
export TONGJI_AGI_API_KEY="你的同济AGI_API_Key"
python3 tools/tongji_model_review.py --check
```

> 若不想在命令行粘贴 Key，也可直接省略 `export` / `$env:` 行，运行时按提示隐藏输入即可。

---

## 二、运行第 1 轮全量评审（`--all --round 1`）

脚本会并行调用 DeepSeek 与 Qwen 逐一审阅以下 3 份材料（**自动附带对应核验上下文**：评审 Step 1 时自动附带 `report/evidence/step1_evidence.md`；评审 Step 2 时自动无损附带完整 `experiments/results/summary.json`、`experiments/baseline_vm_check.json` 与 `report/evidence/step2_code_evidence.md`；评审 Step 3 时自动附带完整 `step1_principles.md` 与 `step2_experiments.md` 供交叉核对）：
- `report/steps/step1_principles.md`
- `report/steps/step2_experiments.md`
- `report/steps/step3_presentation.md`

> 默认已针对推理/思考型模型（如 `DeepSeek-V4.1-Flash`、`Qwen4-35B-A3B`）进一步放宽预算：`--max-tokens 32768`、`--timeout 420`；若任一模型触发 `finish_reason=length`（即使已输出部分正文）或因思考耗尽导致正文为空，脚本会自动翻倍重试一次（最高 `65536`，网关限制 HTTP 400 时平滑回退到第一次结果）。
>
> 若压缩包内已自带上一轮有效的 `report/reviews/review_round1.md`，直接运行不带 `--round` 的 `python tools/tongji_model_review.py --all` 即可自动递增为 **Round 2** 并附带该评审记录供双方逐项复核。

### Windows PowerShell
```powershell
python tools/tongji_model_review.py --all --round 1
```

### macOS / Linux (bash / zsh)
```bash
python3 tools/tongji_model_review.py --all --round 1
```

运行完成后将生成：
- `report/reviews/review_round<N>.md`（汇总表 + 双方完整意见）
- `report/reviews/review_round<N>.json`（结构化原始结果，不含密钥）

---

## 三、上传评审结果并迭代至三方共识

1. 打开最新生成的 `report/reviews/review_round<N>.md`，**直接上传回当前 Antigravity 对话**。
2. Antigravity 会逐条核对 DeepSeek 与 Qwen 提出的全部修改建议，修订对应稿件并通知你进行下一轮复审。
3. 修订后重新运行全量复审（省略 `--round` 会自动递增为下一轮，并自动附带上一轮有效的 `review_round<N-1>.md` 让两个模型逐项确认问题是否解决；若上一轮全部为 `UNKNOWN`/`ERROR` 且无正文，脚本会自动跳过该无效文件）：

### Windows PowerShell
```powershell
python tools/tongji_model_review.py --all
```

### macOS / Linux (bash / zsh)
```bash
python3 tools/tongji_model_review.py --all
```

重复“**上传 `review_round<N>.md` → 修订 → 复审**”，直到终端输出：
> `✅ 全部达成一致（三方共识完成）`（Antigravity + DeepSeek + Qwen 全部返回 `AGREE`）。

---

## 四、常用进阶命令

### 1. 仅复审单个步骤（例如 Step 2）

**Windows PowerShell**
```powershell
python tools/tongji_model_review.py --step 2
```

**macOS / Linux (bash / zsh)**
```bash
python3 tools/tongji_model_review.py --step 2
```

### 2. 手动指定模型名（覆盖自动检测）

若 `--check` 显示的自动匹配结果不是你希望使用的旗舰模型，可通过 `--deepseek-model` 和 `--qwen-model` 显式覆盖：

**Windows PowerShell**
```powershell
python tools/tongji_model_review.py --all --round 1 `
  --deepseek-model "deepseek-r1" `
  --qwen-model "qwen-max"
```

**macOS / Linux (bash / zsh)**
```bash
python3 tools/tongji_model_review.py --all --round 1 \
  --deepseek-model "deepseek-r1" \
  --qwen-model "qwen-max"
```

### 3. 附加额外上下文或调整超时 / token 上限

```bash
python3 tools/tongji_model_review.py --step 2 \
  --context-file experiments/results/summary.json \
  --timeout 420 --max-tokens 32768 --temperature 0.2
```

---

## 五、常见问题排查

| 现象 | 原因与处理 |
| :--- | :--- |
| `HTTP 403`（提示“网络环境不支持”等） | 当前不在同济校园网内，请接入校园网或开启同济 VPN 后重试。 |
| `HTTP 401` | `TONGJI_AGI_API_KEY` 无效或过期，请重新检查或录入正确的 Key。 |
| `HTTP 429` / `5xx` | 网关限流或临时波动；脚本已内置 1 次退避重试，若仍失败请稍后再试。 |
| 某步结论为 `UNKNOWN` 或 `finish=length` | 思考模型可能耗尽了 `max_tokens` 或未以 `VERDICT: AGREE` / `VERDICT: REVISE` 开头。脚本已默认 `32768` 并在 `finish=length`（含部分正文截断）或正文为空时自动翻倍重试一次（最高 `65536`），并剥离内联 `<think>...</think>`；若仍截断，可显式调大 `--max-tokens 49152` 或上传 `review_round<N>.md` 排查。 |
