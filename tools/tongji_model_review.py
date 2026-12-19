#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
同济大学 AGI 网关（OpenAI 兼容接口）双模型（DeepSeek + Qwen）平行审稿工具。

特点：
- 仅依赖 Python 3 标准库（无需 pip install）。
- 密钥仅从环境变量 TONGJI_AGI_API_KEY 或交互式隐藏输入（getpass）读取，
  绝不打印、记录或写入任何输出文件。
- 支持 --check 自动探测模型、--step 1|2|3 / --all 评审、自动递增轮次、
  自动附带上一轮评审结论（--prev-review）以及 Step 2 自动附带 summary.json。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import getpass
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "https://agi.tongji.edu.cn/v1"
DEFAULT_REPORT_DIR = "report"
DEFAULT_OUT_DIR = "report/reviews"
DEFAULT_TIMEOUT = 180
DEFAULT_MAX_TOKENS = 2500
DEFAULT_TEMPERATURE = 0.2
DEFAULT_SUMMARY_RELPATH = Path("experiments") / "results" / "summary.json"
API_KEY_ENV = "TONGJI_AGI_API_KEY"
MAX_CONTEXT_CHARS = 12000
MAX_PREV_REVIEW_CHARS = 12000
RETRY_BACKOFF_SECONDS = 1.5
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = (
    "你是一位严谨的《人工智能导论》课程报告评审专家。"
    "请完全依据所提供的待审材料与参考上下文进行独立、客观的学术审稿，不要客套，不要虚构未提供的数据或引用。\n"
    "输出格式硬性要求：\n"
    "1. 回复的第一行必须严格为 `VERDICT: AGREE` 或 `VERDICT: REVISE`（不要在第一行前加导语或附加解释）。\n"
    "2. 若判定为 `VERDICT: AGREE`，随后用 2–4 句简明说明核验要点与通过理由。\n"
    "3. 若判定为 `VERDICT: REVISE`，随后给出编号的具体修改建议，指明问题位置、原因及可执行改法，区分关键问题与可选优化。"
)

STEPS: dict[int, dict[str, str]] = {
    1: {
        "key": "step1",
        "title": "Step 1：学习原理与课件 PDF 引用",
        "relpath": "steps/step1_principles.md",
        "focus": (
            "请重点核查以下维度：\n"
            "1. 课件 PDF 引用、讲次标题与页码是否准确、可核对，有无张冠李戴或过度解读；\n"
            "2. 从《人工智能导论》课程概念到实际代码/算法/公式的映射是否严谨准确；\n"
            "3. 未采用/省略讲次（omitted lectures）的说明是否清晰、客观、合乎逻辑；\n"
            "4. 是否存在夸大表述（例如不得将启发式评分或规则策略错误称为“深度强化学习”）。"
        ),
    },
    2: {
        "key": "step2",
        "title": "Step 2：基线对照与 auto_player.py 实验",
        "relpath": "steps/step2_experiments.md",
        "focus": (
            "请重点核查以下维度：\n"
            "1. 受控基线对照（controlled baselines）的实验设计是否公平、变量控制是否明确；\n"
            "2. 正文与表格中的所有数值、差值、均值与百分比是否与附带的 `summary.json` 算术完全一致；\n"
            "3. 消融实验（ablation）与局限性声明（caveats）是否诚实充分，尤其是是否清晰区分 "
            "`total_chain_rows` 与 `player_moves`、固定词表模拟与真实人类学习的差异；\n"
            "4. 反应延迟 `< 0.5 s`（500 ms）的测量口径与证明是否充分（纯反应耗时与主动等待间隔是否分开）。"
        ),
    },
    3: {
        "key": "step3",
        "title": "Step 3：课堂汇报 PPT 结构、口播稿与 Q&A",
        "relpath": "steps/step3_presentation.md",
        "focus": (
            "请重点核查以下维度：\n"
            "1. 课堂节奏与总时长安排是否合理（目标 8–10 分钟，各页时间分配是否均衡）；\n"
            "2. 每页 PPT 的视觉结构、信息密度与图表表达是否清晰，是否适合投影展示；\n"
            "3. 核心结论、数据与限定条件是否与 Step 1、Step 2 严格一致，无前后矛盾；\n"
            "4. Q&A 预案是否兼具说服力与学术诚实性，正面回应方法局限且不夸大效果。"
        ),
    },
}

_VERDICT_RE = re.compile(
    r"^\s*(?:[*_`#>~]+\s*)*VERDICT(?:\s*[*_`~]+)*\s*[:：]\s*"
    r"(?:[*_`~]+\s*)*(AGREE|REVISE)(?:\s*[*_`~]+)*\s*$",
    re.IGNORECASE,
)
_ROUND_FILE_RE = re.compile(r"^review_round(\d+)\.(?:json|md)$")
_PARAM_SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)b\b", re.IGNORECASE)
_VERSION_NUM_RE = re.compile(r"qwen(\d+(?:\.\d+)?)", re.IGNORECASE)
_DS_VERSION_RE = re.compile(r"deepseek[-_ ]?v(\d+(?:\.\d+)?)", re.IGNORECASE)

_NON_CHAT_TOKENS = (
    "embed",
    "rerank",
    "bge",
    "whisper",
    "tts",
    "asr",
    "ocr",
    "image",
    "video",
    "wanx",
    "diffusion",
    "vl",
    "vision",
    "audio",
    "omni",
    "guard",
    "moderation",
    "safety",
    "realtime",
)


def scrub_secret(text: str, secret: str) -> str:
    """Redact the API key from any diagnostic string before display or persistence."""
    if not text:
        return ""
    cleaned = text
    if secret and len(secret) >= 4:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def resolve_api_key(interactive_prompt: bool = True) -> str:
    """Read API key from env var or hidden interactive prompt (never printed/saved)."""
    key = os.environ.get(API_KEY_ENV, "").strip()
    if key:
        return key
    if interactive_prompt and sys.stdin.isatty():
        key = getpass.getpass("请输入同济 AGI API Key（输入不回显）：").strip()
        if key:
            return key
    raise SystemExit(
        f"错误：未检测到环境变量 {API_KEY_ENV}，且当前不是可交互终端。\n"
        f"请先设置 {API_KEY_ENV} 后重试（用法见 tools/REVIEW_GUIDE.md）。"
    )


def normalize_base_url(base_url: str) -> str:
    return base_url.strip().rstrip("/")


def build_http_hint(status_code: int, body_text: str) -> str:
    lower = body_text.lower()
    if status_code == 403:
        if (
            "网络环境" in body_text
            or "校园网" in body_text
            or "校内" in body_text
            or "不支持" in body_text
            or "vpn" in lower
            or "ip" in lower
        ):
            return (
                "提示：HTTP 403 —— 当前网络环境不支持访问该接口。"
                "请确认已接入同济大学校园网或已连接同济 VPN 后重试。"
            )
        return (
            "提示：HTTP 403 —— 访问被拒绝。若涉及网络限制，请切换至同济大学校园网或 VPN；"
            "同时请检查该 API Key 是否拥有对应模型访问权限。"
        )
    if status_code == 401:
        return (
            f"提示：HTTP 401 —— API Key 无效、已过期或未授权。"
            f"请检查环境变量 {API_KEY_ENV} 或重新输入正确的 Key。"
        )
    if status_code == 404:
        return (
            "提示：HTTP 404 —— 接口地址或模型名不存在。"
            "请核对 --base-url，或运行 --check 查看可用模型并通过 --deepseek-model / --qwen-model 指定。"
        )
    if status_code == 429:
        return "提示：HTTP 429 —— 请求频率受限或配额不足，已自动重试一次仍失败，请稍后再试。"
    if status_code >= 500:
        return f"提示：HTTP {status_code} —— 服务端临时异常，已自动重试一次仍失败，请稍后重试。"
    return f"提示：HTTP {status_code} —— 请求未成功，请结合错误摘要排查。"


def extract_error_message(body_text: str, secret: str) -> str:
    """Extract a concise, secret-scrubbed error summary from an HTTP response body."""
    raw = scrub_secret(body_text.strip(), secret)
    if not raw:
        return "(空响应体)"
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or err.get("detail") or err.get("code")
                if msg:
                    return scrub_secret(str(msg), secret)[:600]
            msg = parsed.get("message") or parsed.get("detail")
            if msg:
                return scrub_secret(str(msg), secret)[:600]
    except json.JSONDecodeError:
        pass
    return raw[:600]


def http_json_request(
    url: str,
    api_key: str,
    timeout: int,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    retry_once: bool = True,
    backoff_seconds: float = RETRY_BACKOFF_SECONDS,
) -> tuple[int, dict[str, Any] | list[Any]]:
    """Send an OpenAI-compatible JSON HTTP request with 1 retry on 429/5xx."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    body_bytes: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    max_attempts = 2 if retry_once else 1
    last_exc: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                raw = resp.read().decode("utf-8", errors="replace")
                if not raw.strip():
                    return status, {}
                return status, json.loads(raw)
        except urllib.error.HTTPError as exc:
            status = exc.code
            raw_body = ""
            try:
                raw_body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                raw_body = ""
            msg = extract_error_message(raw_body, api_key)
            hint = build_http_hint(status, raw_body)
            last_exc = ApiRequestError(
                message=f"HTTP {status}: {msg}",
                hint=hint,
                status_code=status,
            )
            if status in RETRYABLE_STATUS_CODES and attempt < max_attempts:
                time.sleep(backoff_seconds)
                continue
            raise last_exc from None
        except (TimeoutError, socket.timeout):
            raise ApiRequestError(
                message=f"请求超时（超过 {timeout} 秒）",
                hint="提示：可增大 --timeout（如 240 或 300），或确认校园网/VPN 连接稳定。",
                status_code=None,
            ) from None
        except urllib.error.URLError as exc:
            reason = scrub_secret(str(exc.reason), api_key)
            raise ApiRequestError(
                message=f"网络连接失败：{reason}",
                hint="提示：请检查网络连通性、--base-url，以及是否需要接入同济大学校园网/VPN。",
                status_code=None,
            ) from None
        except json.JSONDecodeError as exc:
            raise ApiRequestError(
                message=f"响应不是有效 JSON：{scrub_secret(str(exc), api_key)}",
                hint="提示：请检查 --base-url 是否指向兼容 OpenAI 的 /v1 接口（例如 https://agi.tongji.edu.cn/v1）。",
                status_code=None,
            ) from None

    assert last_exc is not None
    raise last_exc


class ApiRequestError(RuntimeError):
    def __init__(self, message: str, hint: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.status_code = status_code


def list_models(base_url: str, api_key: str, timeout: int) -> list[str]:
    """Call GET <base_url>/models and return sorted-or-original unique model IDs."""
    url = f"{normalize_base_url(base_url)}/models"
    _, data = http_json_request(url, api_key=api_key, timeout=timeout, method="GET")
    items: list[Any] = []
    if isinstance(data, dict):
        maybe_data = data.get("data")
        if isinstance(maybe_data, list):
            items = maybe_data
        elif isinstance(data.get("models"), list):
            items = data["models"]
    elif isinstance(data, list):
        items = data

    seen: set[str] = set()
    models: list[str] = []
    for item in items:
        mid = item.get("id") if isinstance(item, dict) else (item if isinstance(item, str) else None)
        if mid and isinstance(mid, str):
            mid = mid.strip()
            if mid and mid not in seen:
                seen.add(mid)
                models.append(mid)
    return models


def _score_model(model_id: str, family: str) -> tuple[float, str]:
    lower = model_id.lower()
    score = 0.0

    # Strongly penalize non-text-review modalities
    for tok in _NON_CHAT_TOKENS:
        if tok in lower:
            score -= 80.0
    if "coder" in lower or "code-" in lower:
        score -= 15.0

    # Common flagship indicators
    if "max" in lower:
        score += 40.0
    if "plus" in lower:
        score += 28.0
    if "pro" in lower:
        score += 18.0
    if "instruct" in lower:
        score += 20.0
    if "chat" in lower:
        score += 18.0
    if "thinking" in lower:
        score += 10.0

    if "turbo" in lower:
        score += 4.0
    if "mini" in lower or "lite" in lower or "nano" in lower:
        score -= 18.0
    if "flash" in lower:
        score -= 10.0
    if "preview" in lower or "exp" in lower:
        score -= 3.0
    if "free" in lower:
        score -= 4.0

    size_match = _PARAM_SIZE_RE.search(lower)
    if size_match:
        size_b = float(size_match.group(1))
        score += min(35.0, size_b / 7.0)

    if family == "deepseek":
        if re.search(r"(^|[-_/])r1($|[-_/])", lower) or "deepseek-r1" in lower:
            score += 45.0
        if "reasoner" in lower:
            score += 42.0
        ds_ver = _DS_VERSION_RE.search(lower)
        if ds_ver:
            score += 30.0 + float(ds_ver.group(1)) * 2.0
        if "distill" in lower:
            score -= 28.0
    elif family == "qwen":
        ver = _VERSION_NUM_RE.search(lower)
        if ver:
            score += float(ver.group(1)) * 4.0
        if "qwen-max" in lower or "qwen3-max" in lower or "qwen2.5-max" in lower:
            score += 15.0
        if "qwq" in lower:
            score += 12.0

    return (score, model_id)


def pick_best_model(models: list[str], family: str) -> str | None:
    """Auto-select a flagship DeepSeek or Qwen model ID from the /models list."""
    fam = family.lower()
    if fam == "deepseek":
        candidates = [m for m in models if "deepseek" in m.lower()]
    elif fam == "qwen":
        candidates = [m for m in models if "qwen" in m.lower() or "qwq" in m.lower()]
    else:
        candidates = [m for m in models if fam in m.lower()]

    if not candidates:
        return None
    return max(candidates, key=lambda m: _score_model(m, fam))


def parse_verdict(text: str) -> str:
    """Strictly parse VERDICT: AGREE / REVISE from the first non-empty line.

    Tolerates leading/trailing whitespace and simple markdown emphasis such as
    `**VERDICT: AGREE**`. Returns `UNKNOWN` if ambiguous or unparseable.
    """
    if not text:
        return "UNKNOWN"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = _VERDICT_RE.match(stripped)
        if match:
            return match.group(1).upper()
        break
    return "UNKNOWN"


def detect_next_round(out_dir: Path) -> int:
    if not out_dir.exists():
        return 1
    rounds: list[int] = []
    for entry in out_dir.iterdir():
        if not entry.is_file():
            continue
        m = _ROUND_FILE_RE.match(entry.name)
        if m:
            rounds.append(int(m.group(1)))
    return (max(rounds) + 1) if rounds else 1


def read_text_truncated(path: Path, max_chars: int) -> tuple[str, bool, int]:
    full = path.read_text(encoding="utf-8", errors="replace")
    orig_len = len(full)
    if orig_len <= max_chars:
        return full, False, orig_len
    cut = full[:max_chars]
    nl = cut.rfind("\n")
    if nl > int(max_chars * 0.7):
        cut = cut[:nl]
    notice = (
        f"\n\n... [内容过长已截断：原始 {orig_len} 字符，仅保留前 {len(cut)} 字符]"
    )
    return cut + notice, True, orig_len


def collect_step_context_files(
    step_num: int,
    report_dir: Path,
    extra_context_paths: list[Path],
) -> list[Path]:
    """Build deduplicated context file list; auto-attach summary.json for Step 2."""
    files: list[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        resolved = p.resolve()
        if resolved not in seen:
            seen.add(resolved)
            files.append(p)

    for p in extra_context_paths:
        _add(p)

    if step_num == 2:
        candidates = [
            report_dir.resolve().parent / DEFAULT_SUMMARY_RELPATH,
            Path.cwd() / DEFAULT_SUMMARY_RELPATH,
        ]
        for cand in candidates:
            if cand.is_file():
                _add(cand)
                break
    return files


def build_user_prompt(
    step_num: int,
    round_num: int,
    doc_path: Path,
    doc_text: str,
    context_items: list[tuple[Path, str]],
    prev_review_path: Path | None,
    prev_review_text: str | None,
) -> str:
    spec = STEPS[step_num]
    parts: list[str] = [
        f"【评审任务】{spec['title']}（第 {round_num} 轮评审）",
        "",
        "【评审重点】",
        spec["focus"],
    ]

    if prev_review_path is not None and prev_review_text is not None:
        parts.extend([
            "",
            f"【上一轮评审意见（{prev_review_path.name}）】",
            "本轮为复审：请逐项检查上一轮指出的问题是否已在新版稿件中彻底解决。"
            "若全部问题已妥善解决且无新的实质性缺陷，请给出 `VERDICT: AGREE`；"
            "若仍有未解决项或发现新问题，请给出 `VERDICT: REVISE` 并清晰列明剩余问题。",
            "```markdown",
            prev_review_text,
            "```",
        ])

    parts.extend([
        "",
        f"【待审稿件：{doc_path}】",
        doc_text,
    ])

    for ctx_path, ctx_text in context_items:
        parts.extend([
            "",
            f"【补充参考上下文：{ctx_path}】",
            ctx_text,
        ])

    parts.extend([
        "",
        "请再次确认：输出的第一行必须严格为 `VERDICT: AGREE` 或 `VERDICT: REVISE`。",
    ])
    return "\n".join(parts)


def call_model_review(
    provider_label: str,
    model_id: str,
    base_url: str,
    api_key: str,
    user_prompt: str,
    timeout: int,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    """Call POST <base_url>/chat/completions for one model and parse response safely."""
    url = f"{normalize_base_url(base_url)}/chat/completions"
    payload = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    t0 = time.monotonic()
    try:
        status, data = http_json_request(
            url,
            api_key=api_key,
            timeout=timeout,
            method="POST",
            payload=payload,
            retry_once=True,
        )
        elapsed = round(time.monotonic() - t0, 3)
        choices = data.get("choices") if isinstance(data, dict) else None
        if not isinstance(choices, list) or not choices:
            raise ApiRequestError(
                message="响应中缺少 choices 字段",
                hint="提示：请确认接口完全兼容 OpenAI /v1/chat/completions 格式。",
                status_code=status,
            )
        choice0 = choices[0] if isinstance(choices[0], dict) else {}
        message = choice0.get("message") if isinstance(choice0.get("message"), dict) else {}
        raw_content = message.get("content")
        if isinstance(raw_content, list):
            raw_content = "\n".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in raw_content
            )
        content = scrub_secret((raw_content or "").strip() if isinstance(raw_content, str) else "", api_key)
        raw_reasoning = message.get("reasoning_content")
        reasoning_content = scrub_secret(
            raw_reasoning.strip() if isinstance(raw_reasoning, str) else "",
            api_key,
        )
        verdict = parse_verdict(content)
        return {
            "provider_label": provider_label,
            "model": model_id,
            "status": "ok",
            "verdict": verdict,
            "content": content,
            "reasoning_content": reasoning_content,
            "finish_reason": choice0.get("finish_reason"),
            "usage": data.get("usage") if isinstance(data, dict) else None,
            "elapsed_sec": elapsed,
            "http_status": status,
            "error": None,
            "hint": None,
        }
    except ApiRequestError as exc:
        elapsed = round(time.monotonic() - t0, 3)
        return {
            "provider_label": provider_label,
            "model": model_id,
            "status": "error",
            "verdict": "ERROR",
            "content": "",
            "reasoning_content": "",
            "finish_reason": None,
            "usage": None,
            "elapsed_sec": elapsed,
            "http_status": exc.status_code,
            "error": scrub_secret(exc.message, api_key),
            "hint": scrub_secret(exc.hint, api_key),
        }
    except Exception as exc:
        elapsed = round(time.monotonic() - t0, 3)
        return {
            "provider_label": provider_label,
            "model": model_id,
            "status": "error",
            "verdict": "ERROR",
            "content": "",
            "reasoning_content": "",
            "finish_reason": None,
            "usage": None,
            "elapsed_sec": elapsed,
            "http_status": None,
            "error": scrub_secret(f"未预期异常：{type(exc).__name__}: {exc}", api_key),
            "hint": "提示：请检查返回内容格式或稍后重试。",
        }


def compute_step_consensus(reviews: dict[str, dict[str, Any]]) -> str:
    ds = reviews["deepseek"]
    qw = reviews["qwen"]
    if ds["status"] != "ok" or qw["status"] != "ok":
        return "ERROR"
    if ds["verdict"] == "AGREE" and qw["verdict"] == "AGREE":
        return "AGREE"
    if ds["verdict"] == "REVISE" or qw["verdict"] == "REVISE":
        return "REVISE"
    return "PENDING"


def _consensus_badge(consensus: str) -> str:
    return {
        "AGREE": "✅ 一致通过",
        "REVISE": "⚠️ 待修改",
        "PENDING": "⚠️ 待人工确认（UNKNOWN）",
        "ERROR": "❌ 调用失败",
    }.get(consensus, consensus)


def render_markdown_report(result: dict[str, Any], md_filename: str) -> str:
    lines: list[str] = [
        f"# 同济 AGI 双模型评审报告（Round {result['round']}）",
        "",
        f"- **生成时间**：`{result['generated_at']}`",
        f"- **接口地址**：`{result['base_url']}`",
        f"- **DeepSeek 模型**：`{result['models']['deepseek']}`",
        f"- **Qwen 模型**：`{result['models']['qwen']}`",
    ]
    if result.get("prev_review_file"):
        lines.append(f"- **上一轮参考**：`{result['prev_review_file']}`")
    lines.append(f"- **总体状态**：{result['overall_summary']}")
    lines.extend([
        "",
        "## 汇总表",
        "",
        "| 评审步骤 | DeepSeek 结论 | Qwen 结论 | 本步共识 |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for step_res in result["steps"]:
        ds_v = step_res["reviews"]["deepseek"]["verdict"]
        qw_v = step_res["reviews"]["qwen"]["verdict"]
        badge = _consensus_badge(step_res["consensus"])
        lines.append(f"| {step_res['title']} | `{ds_v}` | `{qw_v}` | {badge} |")

    lines.append("")
    if result["overall_status"] == "CONSENSUS":
        lines.append("> ✅ **全部达成一致（三方共识完成）**。本报告可归档作为最终评审记录。")
    elif result["overall_status"] == "ERROR":
        lines.append("> ❌ **部分调用失败**。请先按下方错误提示排查网络/VPN、API Key 或模型 ID，然后重跑本轮评审。")
    else:
        next_round = result["round"] + 1
        lines.append(
            f"> ⚠️ **仍有待修改项**。请将本文件 `{md_filename}` 直接上传回 Antigravity 对话，"
            f"以便逐项修订全部建议并准备 Round {next_round} 复审。"
        )

    for step_res in result["steps"]:
        lines.extend([
            "",
            "---",
            "",
            f"## {step_res['title']}",
            "",
            f"- **待审文件**：`{step_res['document']}`",
        ])
        if step_res["context_files"]:
            ctx_str = "、".join(f"`{p}`" for p in step_res["context_files"])
            lines.append(f"- **附加参考**：{ctx_str}")

        for key in ("deepseek", "qwen"):
            rev = step_res["reviews"][key]
            lines.extend([
                "",
                f"### {rev['provider_label']}（`{rev['model']}`）— `{rev['verdict']}`（{rev['elapsed_sec']}s）",
                "",
            ])
            if rev["status"] != "ok":
                lines.append(f"- **错误**：{rev['error']}")
                if rev.get("hint"):
                    lines.append(f"- **{rev['hint']}**")
                continue

            if rev["verdict"] == "UNKNOWN":
                lines.append("> ⚠️ 模型未严格以 `VERDICT: AGREE` 或 `VERDICT: REVISE` 开头，已保守标记为 `UNKNOWN`。")
                lines.append("")

            if rev["content"]:
                lines.append(rev["content"])
            else:
                lines.append("_（模型未返回正文 `content`。）_")

            if rev.get("reasoning_content") and len(rev["content"]) < 40:
                lines.extend([
                    "",
                    "<details>",
                    "<summary>模型思考过程（reasoning_content，未计入自动结论判定）</summary>",
                    "",
                    rev["reasoning_content"],
                    "",
                    "</details>",
                ])

    lines.append("")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="调用同济 AGI 网关（DeepSeek + Qwen）并行评审报告材料（纯 Python 3 标准库）。"
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"OpenAI 兼容接口地址（默认：{DEFAULT_BASE_URL}）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="调用 GET <base_url>/models 列出可用模型并展示自动匹配的 DeepSeek / Qwen ID。",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--step",
        type=int,
        choices=[1, 2, 3],
        help="仅评审指定步骤（1、2 或 3）。",
    )
    mode_group.add_argument(
        "--all",
        action="store_true",
        help="评审全部步骤 1–3（未指定 --step 时的默认行为）。",
    )
    parser.add_argument(
        "--round",
        type=int,
        default=None,
        help="指定评审轮次 N；省略时根据 --out-dir 中已有 review_round* 文件自动递增。",
    )
    parser.add_argument(
        "--report-dir",
        default=DEFAULT_REPORT_DIR,
        help=f"待审步骤目录根路径（默认：{DEFAULT_REPORT_DIR}）。",
    )
    parser.add_argument(
        "--out-dir",
        default=DEFAULT_OUT_DIR,
        help=f"评审结果输出目录（默认：{DEFAULT_OUT_DIR}）。",
    )
    parser.add_argument(
        "--deepseek-model",
        default=None,
        help="手动指定 DeepSeek 模型 ID（覆盖自动检测）。",
    )
    parser.add_argument(
        "--qwen-model",
        default=None,
        help="手动指定 Qwen 模型 ID（覆盖自动检测）。",
    )
    parser.add_argument(
        "--context-file",
        action="append",
        default=[],
        help="额外附带的参考上下文文件（可重复传入多次）。",
    )
    parser.add_argument(
        "--prev-review",
        default=None,
        help="手动指定上一轮评审 Markdown 路径；省略且 round > 1 时自动查找 review_round<N-1>.md。",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"单次请求超时秒数（默认：{DEFAULT_TIMEOUT}）。",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=DEFAULT_MAX_TOKENS,
        help=f"单次响应 max_tokens（默认：{DEFAULT_MAX_TOKENS}）。",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"采样温度（默认：{DEFAULT_TEMPERATURE}）。",
    )
    return parser


def resolve_models(
    base_url: str,
    api_key: str,
    timeout: int,
    deepseek_override: str | None,
    qwen_override: str | None,
) -> tuple[str | None, str | None, list[str], bool, bool]:
    """Return (deepseek_model, qwen_model, available_models, ds_manual, qw_manual)."""
    ds_manual = bool(deepseek_override)
    qw_manual = bool(qwen_override)
    models: list[str] = []
    if not (ds_manual and qw_manual):
        models = list_models(base_url, api_key, timeout)
    ds_model = deepseek_override.strip() if deepseek_override else pick_best_model(models, "deepseek")
    qw_model = qwen_override.strip() if qwen_override else pick_best_model(models, "qwen")
    return ds_model, qw_model, models, ds_manual, qw_manual


def run_check(args: argparse.Namespace, api_key: str) -> int:
    try:
        models = list_models(args.base_url, api_key, args.timeout)
    except ApiRequestError as exc:
        print(f"❌ 获取模型列表失败：{scrub_secret(exc.message, api_key)}", file=sys.stderr)
        print(scrub_secret(exc.hint, api_key), file=sys.stderr)
        return 2

    print(f"接口地址：{normalize_base_url(args.base_url)}")
    print(f"共检测到 {len(models)} 个可用模型：")
    for m in models:
        print(f"  - {m}")

    ds_model = args.deepseek_model.strip() if args.deepseek_model else pick_best_model(models, "deepseek")
    qw_model = args.qwen_model.strip() if args.qwen_model else pick_best_model(models, "qwen")
    ds_src = "手动指定" if args.deepseek_model else "自动检测"
    qw_src = "手动指定" if args.qwen_model else "自动检测"

    print("")
    print(f"DeepSeek（{ds_src}）：{ds_model or '未匹配到，请使用 --deepseek-model 手动指定'}")
    print(f"Qwen    （{qw_src}）：{qw_model or '未匹配到，请使用 --qwen-model 手动指定'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    base_url = normalize_base_url(args.base_url)
    api_key = resolve_api_key(interactive_prompt=True)

    if args.check:
        return run_check(args, api_key)

    report_dir = Path(args.report_dir)
    out_dir = Path(args.out_dir)
    selected_steps = [args.step] if args.step is not None else [1, 2, 3]

    # Validate round number
    if args.round is not None:
        if args.round < 1:
            print("错误：--round 必须为 >= 1 的整数。", file=sys.stderr)
            return 2
        round_num = args.round
    else:
        round_num = detect_next_round(out_dir)

    # Validate input documents before making any API requests
    missing_docs: list[Path] = []
    for s in selected_steps:
        p = report_dir / STEPS[s]["relpath"]
        if not p.is_file():
            missing_docs.append(p)
    if missing_docs:
        print("错误：以下待审稿件不存在：", file=sys.stderr)
        for p in missing_docs:
            print(f"  - {p}", file=sys.stderr)
        return 2

    extra_ctx_paths = [Path(c) for c in args.context_file]
    for p in extra_ctx_paths:
        if not p.is_file():
            print(f"错误：指定的 --context-file 不存在：{p}", file=sys.stderr)
            return 2

    prev_review_path: Path | None = None
    prev_review_text: str | None = None
    if args.prev_review:
        cand = Path(args.prev_review)
        if not cand.is_file():
            print(f"错误：指定的 --prev-review 文件不存在：{cand}", file=sys.stderr)
            return 2
        prev_review_path = cand
    elif round_num > 1:
        cand = out_dir / f"review_round{round_num - 1}.md"
        if cand.is_file():
            prev_review_path = cand

    if prev_review_path is not None:
        prev_review_text, truncated, orig_len = read_text_truncated(prev_review_path, MAX_PREV_REVIEW_CHARS)
        if truncated:
            print(f"提示：上一轮评审 {prev_review_path} 较长（{orig_len} 字符），已截断后附带。")

    try:
        ds_model, qw_model, _, _, _ = resolve_models(
            base_url=base_url,
            api_key=api_key,
            timeout=args.timeout,
            deepseek_override=args.deepseek_model,
            qwen_override=args.qwen_model,
        )
    except ApiRequestError as exc:
        print(f"❌ 探测模型失败：{scrub_secret(exc.message, api_key)}", file=sys.stderr)
        print(scrub_secret(exc.hint, api_key), file=sys.stderr)
        return 2

    if not ds_model or not qw_model:
        missing = []
        if not ds_model:
            missing.append("DeepSeek（--deepseek-model）")
        if not qw_model:
            missing.append("Qwen（--qwen-model）")
        print(
            f"❌ 未能自动识别以下模型：{', '.join(missing)}。请先运行 --check 查看列表并手动指定。",
            file=sys.stderr,
        )
        return 2

    print(
        f"开始第 {round_num} 轮双模型评审：步骤 {selected_steps}\n"
        f"  DeepSeek: {ds_model}\n"
        f"  Qwen    : {qw_model}"
    )
    if prev_review_path is not None:
        print(f"  参考上一轮: {prev_review_path}")

    step_results: list[dict[str, Any]] = []
    for s in selected_steps:
        spec = STEPS[s]
        doc_path = report_dir / spec["relpath"]
        doc_text = doc_path.read_text(encoding="utf-8", errors="replace")

        ctx_paths = collect_step_context_files(s, report_dir, extra_ctx_paths)
        ctx_items: list[tuple[Path, str]] = []
        for cp in ctx_paths:
            ctext, _, _ = read_text_truncated(cp, MAX_CONTEXT_CHARS)
            ctx_items.append((cp, ctext))

        prompt = build_user_prompt(
            step_num=s,
            round_num=round_num,
            doc_path=doc_path,
            doc_text=doc_text,
            context_items=ctx_items,
            prev_review_path=prev_review_path,
            prev_review_text=prev_review_text,
        )

        print(f"\n正在并行评审 {spec['title']} ...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut_ds = pool.submit(
                call_model_review,
                "DeepSeek",
                ds_model,
                base_url,
                api_key,
                prompt,
                args.timeout,
                args.max_tokens,
                args.temperature,
            )
            fut_qw = pool.submit(
                call_model_review,
                "Qwen",
                qw_model,
                base_url,
                api_key,
                prompt,
                args.timeout,
                args.max_tokens,
                args.temperature,
            )
            rev_ds = fut_ds.result()
            rev_qw = fut_qw.result()

        reviews = {"deepseek": rev_ds, "qwen": rev_qw}
        consensus = compute_step_consensus(reviews)
        print(
            f"  DeepSeek: {rev_ds['verdict']} ({rev_ds['elapsed_sec']}s) | "
            f"Qwen: {rev_qw['verdict']} ({rev_qw['elapsed_sec']}s) -> {_consensus_badge(consensus)}"
        )
        for rev in (rev_ds, rev_qw):
            if rev["status"] != "ok":
                print(f"    [{rev['provider_label']}] {rev['error']}", file=sys.stderr)
                if rev.get("hint"):
                    print(f"    {rev['hint']}", file=sys.stderr)

        step_results.append({
            "step": s,
            "key": spec["key"],
            "title": spec["title"],
            "document": str(doc_path),
            "context_files": [str(p) for p in ctx_paths],
            "reviews": reviews,
            "consensus": consensus,
        })

    if any(r["consensus"] == "ERROR" for r in step_results):
        overall_status = "ERROR"
        overall_summary = "❌ 部分调用失败"
        exit_code = 2
    elif all(r["consensus"] == "AGREE" for r in step_results):
        overall_status = "CONSENSUS"
        overall_summary = "✅ 全部达成一致（三方共识完成）"
        exit_code = 0
    else:
        overall_status = "REVISE"
        overall_summary = f"⚠️ 仍有待修改项，请将 review_round{round_num}.md 上传回对话继续迭代"
        exit_code = 1

    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"review_round{round_num}.md"
    json_path = out_dir / f"review_round{round_num}.json"

    result_obj: dict[str, Any] = {
        "schema_version": 1,
        "round": round_num,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "base_url": base_url,
        "report_dir": str(report_dir),
        "prev_review_file": str(prev_review_path) if prev_review_path else None,
        "models": {
            "deepseek": ds_model,
            "qwen": qw_model,
        },
        "requested_steps": selected_steps,
        "steps": step_results,
        "overall_status": overall_status,
        "overall_summary": overall_summary,
    }

    md_text = render_markdown_report(result_obj, md_path.name)
    md_path.write_text(scrub_secret(md_text, api_key), encoding="utf-8")
    json_text = json.dumps(result_obj, ensure_ascii=False, indent=2)
    json_path.write_text(scrub_secret(json_text, api_key), encoding="utf-8")

    print("")
    print(f"已写入：{md_path}")
    print(f"已写入：{json_path}")
    print(overall_summary)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
