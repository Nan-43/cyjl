#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/tongji_model_review.py 的离线单元测试与本地 Mock OpenAI 网关端到端测试。
使用临时端口（port=0）的多线程 http.server 模拟同济 AGI 网关，绝不发起外网请求或使用真实密钥。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "tongji_model_review.py"
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import tongji_model_review as tmr  # noqa: E402

FAKE_API_KEY = "sk-tongji-fake-test-key-DO-NOT-LEAK-987654"


class MockGatewayState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.models: list[str] = [
            "text-embedding-v3",
            "deepseek-r1-distill-qwen-1.5b",
            "deepseek-v3",
            "deepseek-r1",
            "qwen-turbo",
            "qwen2.5-vl-7b-instruct",
            "qwen-max",
        ]
        self.mode: str = "round1"  # round1 | round2 | forbidden403 | retry500 | length_retry_ok | length_retry_400 | partial_length_retry_ok
        self.requests_seen: list[dict[str, Any]] = []
        self.active_chat = 0
        self.max_active_chat = 0
        self.retry_counter = 0
        self.length_attempts: dict[str, int] = {}

    def reset_metrics(self) -> None:
        with self.lock:
            self.requests_seen.clear()
            self.active_chat = 0
            self.max_active_chat = 0
            self.retry_counter = 0
            self.length_attempts.clear()


def make_handler(state: MockGatewayState):
    class MockOpenAIHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if state.mode == "forbidden403":
                self._send_json(
                    403,
                    {
                        "error": {
                            "message": f"当前网络环境不支持访问该接口（echo={FAKE_API_KEY}）",
                            "type": "access_denied",
                        }
                    },
                )
                return

            if self.path.rstrip("/") == "/v1/models":
                self._send_json(
                    200,
                    {"object": "list", "data": [{"id": m, "object": "model"} for m in state.models]},
                )
                return

            self._send_json(404, {"error": {"message": f"Unknown path: {self.path}"}})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
            try:
                payload = json.loads(raw_body)
            except json.JSONDecodeError:
                self._send_json(400, {"error": {"message": "invalid json"}})
                return

            if self.path.rstrip("/") != "/v1/chat/completions":
                self._send_json(404, {"error": {"message": f"Unknown path: {self.path}"}})
                return

            if state.mode == "forbidden403":
                self._send_json(
                    403,
                    {
                        "error": {
                            "message": f"当前网络环境不支持访问（echo={FAKE_API_KEY}）",
                        }
                    },
                )
                return

            if state.mode == "retry500":
                with state.lock:
                    state.retry_counter += 1
                    attempt = state.retry_counter
                if attempt == 1:
                    self._send_json(500, {"error": {"message": "temporary upstream failure"}})
                    return
                self._send_json(
                    200,
                    {
                        "choices": [
                            {
                                "message": {"role": "assistant", "content": "VERDICT: AGREE\n重试成功。"},
                                "finish_reason": "stop",
                            }
                        ]
                    },
                )
                return

            model = payload.get("model", "")
            messages = payload.get("messages", [])
            user_text = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "user")
            max_tokens_req = payload.get("max_tokens")

            if state.mode in ("length_retry_ok", "length_retry_400", "partial_length_retry_ok"):
                with state.lock:
                    state.length_attempts[model] = state.length_attempts.get(model, 0) + 1
                    att = state.length_attempts[model]
                    state.requests_seen.append(
                        {
                            "model": model,
                            "user_text": user_text,
                            "max_tokens": max_tokens_req,
                            "auth_present": self.headers.get("Authorization") == f"Bearer {FAKE_API_KEY}",
                        }
                    )
                if att == 1:
                    partial_txt = "VERDICT: REVISE\n1. 半截内容被截断" if state.mode == "partial_length_retry_ok" else ""
                    self._send_json(
                        200,
                        {
                            "choices": [
                                {
                                    "message": {
                                        "role": "assistant",
                                        "content": partial_txt,
                                        "reasoning_content": "partial reasoning cut off by length",
                                    },
                                    "finish_reason": "length",
                                }
                            ],
                            "usage": {"prompt_tokens": 100, "completion_tokens": max_tokens_req or 0},
                        },
                    )
                    return
                if state.mode == "length_retry_400":
                    self._send_json(400, {"error": {"message": "max_tokens exceeds model limit"}})
                    return
                self._send_json(
                    200,
                    {
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": "<think>short final check</think>\nVERDICT: AGREE\n扩容重试后完成。",
                                },
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 100, "completion_tokens": 320},
                    },
                )
                return

            with state.lock:
                state.active_chat += 1
                if state.active_chat > state.max_active_chat:
                    state.max_active_chat = state.active_chat
                state.requests_seen.append(
                    {
                        "model": model,
                        "user_text": user_text,
                        "max_tokens": max_tokens_req,
                        "auth_present": self.headers.get("Authorization") == f"Bearer {FAKE_API_KEY}",
                    }
                )

            try:
                # Hold briefly so concurrent ThreadPoolExecutor calls overlap observably.
                time.sleep(0.12)
                if state.mode == "round1":
                    if "deepseek" in model.lower():
                        content = "VERDICT: REVISE\n1. 请补充 L05 课件准确页码并核对公式符号。"
                        reasoning = "先核对页码与公式，发现缺少 L05 对应页号。"
                    else:
                        content = "**VERDICT: AGREE**\n结构完整，概念映射与局限性说明清晰。"
                        reasoning = ""
                elif state.mode == "round2":
                    content = "VERDICT: AGREE\n上一轮提出的页码与表述问题均已妥善解决。"
                    reasoning = ""
                else:
                    content = "无前缀结论，用于边界测试"
                    reasoning = ""
            finally:
                with state.lock:
                    state.active_chat -= 1

            msg_obj: dict[str, Any] = {"role": "assistant", "content": content}
            if reasoning:
                msg_obj["reasoning_content"] = reasoning

            self._send_json(
                200,
                {
                    "id": "chatcmpl-mock",
                    "object": "chat.completion",
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "message": msg_obj,
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140},
                },
            )

    return MockOpenAIHandler


class TongjiReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.state = MockGatewayState()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.report_dir = self.tmp_path / "report"
        self.steps_dir = self.report_dir / "steps"
        self.out_dir = self.report_dir / "reviews"
        self.steps_dir.mkdir(parents=True, exist_ok=True)
        (self.steps_dir / "step1_principles.md").write_text("# Step 1\n引用 L01-L14 原理说明。", encoding="utf-8")
        (self.steps_dir / "step2_experiments.md").write_text("# Step 2\n受控基线与平均反应 42ms。", encoding="utf-8")
        (self.steps_dir / "step3_presentation.md").write_text("# Step 3\n9 分钟课堂汇报脚本与 Q&A。", encoding="utf-8")

        summary_dir = self.tmp_path / "experiments" / "results"
        summary_dir.mkdir(parents=True, exist_ok=True)
        (summary_dir / "summary.json").write_text(
            json.dumps({"mean_react_ms": 42.5, "marker": "SUMMARY_JSON_AUTO_ATTACHED"}, ensure_ascii=False),
            encoding="utf-8",
        )
        (self.tmp_path / "experiments" / "baseline_vm_check.json").write_text(
            json.dumps({"marker": "VM_CHECK_AUTO_ATTACHED"}, ensure_ascii=False),
            encoding="utf-8",
        )
        evidence_dir = self.report_dir / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        (evidence_dir / "step1_evidence.md").write_text(
            "# Step 1 Evidence\nSTEP1_EVIDENCE_AUTO_ATTACHED",
            encoding="utf-8",
        )
        (evidence_dir / "step2_code_evidence.md").write_text(
            "# Step 2 Code Evidence\nSTEP2_CODE_EVIDENCE_AUTO_ATTACHED",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmpdir.cleanup()

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["TONGJI_AGI_API_KEY"] = FAKE_API_KEY
        env["NO_PROXY"] = "127.0.0.1,localhost"
        env["no_proxy"] = "127.0.0.1,localhost"
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--base-url", self.base_url, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=30,
        )

    def _assert_no_secret_leak(self, *texts: str) -> None:
        for text in texts:
            self.assertNotIn(FAKE_API_KEY, text, "API key leaked into output or file!")

    def test_parse_verdict_strict(self) -> None:
        self.assertEqual(tmr.parse_verdict("VERDICT: AGREE\n理由充足。"), "AGREE")
        self.assertEqual(tmr.parse_verdict("  **VERDICT: AGREE**  \n通过"), "AGREE")
        self.assertEqual(tmr.parse_verdict("> __VERDICT: REVISE__\n1. 修改"), "REVISE")
        self.assertEqual(tmr.parse_verdict("VERDICT：AGREE\n通过"), "AGREE")
        # Ambiguous or non-first-line verdicts must NEVER falsely become AGREE.
        self.assertEqual(tmr.parse_verdict("总体不错，因此 VERDICT: AGREE"), "UNKNOWN")
        self.assertEqual(tmr.parse_verdict("分析如下：\nVERDICT: AGREE"), "UNKNOWN")
        self.assertEqual(tmr.parse_verdict("VERDICT: AGREE / REVISE"), "UNKNOWN")
        self.assertEqual(tmr.parse_verdict(""), "UNKNOWN")

    def test_check_model_discovery(self) -> None:
        proc = self._run_cli("--check")
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("deepseek-r1", proc.stdout)
        self.assertIn("qwen-max", proc.stdout)
        self.assertIn("DeepSeek（自动检测）：deepseek-r1", proc.stdout)
        self.assertIn("Qwen    （自动检测）：qwen-max", proc.stdout)
        self._assert_no_secret_leak(proc.stdout, proc.stderr)

    def test_round1_revise_then_round2_consensus(self) -> None:
        # Round 1: DeepSeek -> REVISE, Qwen -> AGREE (mixed -> NOT consensus)
        self.state.mode = "round1"
        self.state.reset_metrics()
        p1 = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(self.out_dir),
            "--all",
            "--round",
            "1",
        )
        self.assertEqual(p1.returncode, 1, p1.stdout + p1.stderr)
        self.assertIn("仍有待修改项", p1.stdout)
        self.assertGreaterEqual(self.state.max_active_chat, 2, "Expected parallel DeepSeek+Qwen calls")
        self.assertEqual(len(self.state.requests_seen), 6)
        self.assertTrue(all(r["auth_present"] for r in self.state.requests_seen))
        # Step 1 should auto-attach step1_evidence.md content.
        step1_prompts = [r["user_text"] for r in self.state.requests_seen if "【评审任务】Step 1：" in r["user_text"]]
        self.assertEqual(len(step1_prompts), 2)
        self.assertTrue(all("STEP1_EVIDENCE_AUTO_ATTACHED" in txt for txt in step1_prompts))
        # Step 2 should auto-attach summary.json, baseline_vm_check.json, and step2_code_evidence.md content.
        step2_prompts = [r["user_text"] for r in self.state.requests_seen if "【评审任务】Step 2：" in r["user_text"]]
        self.assertEqual(len(step2_prompts), 2)
        self.assertTrue(all("SUMMARY_JSON_AUTO_ATTACHED" in txt for txt in step2_prompts))
        self.assertTrue(all("VM_CHECK_AUTO_ATTACHED" in txt for txt in step2_prompts))
        self.assertTrue(all("STEP2_CODE_EVIDENCE_AUTO_ATTACHED" in txt for txt in step2_prompts))

        r1_md = self.out_dir / "review_round1.md"
        r1_json = self.out_dir / "review_round1.json"
        self.assertTrue(r1_md.is_file())
        self.assertTrue(r1_json.is_file())

        r1_data = json.loads(r1_json.read_text(encoding="utf-8"))
        r1_md_text = r1_md.read_text(encoding="utf-8")
        self.assertEqual(r1_data["round"], 1)
        self.assertEqual(r1_data["overall_status"], "REVISE")
        self.assertEqual(r1_data["models"]["deepseek"], "deepseek-r1")
        self.assertEqual(r1_data["models"]["qwen"], "qwen-max")
        for s in r1_data["steps"]:
            self.assertEqual(s["reviews"]["deepseek"]["verdict"], "REVISE")
            self.assertEqual(s["reviews"]["qwen"]["verdict"], "AGREE")
            self.assertEqual(s["consensus"], "REVISE")
            self.assertIn("L05", s["reviews"]["deepseek"]["reasoning_content"])
        step1_entry = next(s for s in r1_data["steps"] if s["step"] == 1)
        self.assertTrue(any("step1_evidence.md" in c for c in step1_entry["context_files"]))
        step2_entry = next(s for s in r1_data["steps"] if s["step"] == 2)
        self.assertTrue(any("summary.json" in c for c in step2_entry["context_files"]))
        self.assertTrue(any("baseline_vm_check.json" in c for c in step2_entry["context_files"]))
        self.assertTrue(any("step2_code_evidence.md" in c for c in step2_entry["context_files"]))
        self.assertIn("review_round1.md", r1_md_text)
        self._assert_no_secret_leak(p1.stdout, p1.stderr, r1_md_text, r1_json.read_text(encoding="utf-8"))

        # Round 2: omit --round and --prev-review -> auto-increment to 2 & auto-attach round 1 review
        self.state.mode = "round2"
        self.state.reset_metrics()
        p2 = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(self.out_dir),
            "--all",
        )
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        self.assertIn("全部达成一致（三方共识完成）", p2.stdout)
        self.assertTrue(
            all("请补充 L05 课件准确页码" in r["user_text"] for r in self.state.requests_seen),
            "Expected auto-detected review_round1.md content in Round 2 prompts",
        )

        r2_md = self.out_dir / "review_round2.md"
        r2_json = self.out_dir / "review_round2.json"
        self.assertTrue(r2_md.is_file())
        self.assertTrue(r2_json.is_file())

        r2_data = json.loads(r2_json.read_text(encoding="utf-8"))
        self.assertEqual(r2_data["round"], 2)
        self.assertEqual(r2_data["overall_status"], "CONSENSUS")
        self.assertIsNotNone(r2_data["prev_review_file"])
        self.assertTrue(r2_data["prev_review_file"].endswith("review_round1.md"))
        self.assertTrue(all(s["consensus"] == "AGREE" for s in r2_data["steps"]))
        self._assert_no_secret_leak(
            p2.stdout,
            p2.stderr,
            r2_md.read_text(encoding="utf-8"),
            r2_json.read_text(encoding="utf-8"),
        )

    def test_http_403_campus_network_hint_and_no_key_leak(self) -> None:
        self.state.mode = "forbidden403"
        out_403 = self.tmp_path / "reviews_403"

        p_check = self._run_cli("--check")
        self.assertEqual(p_check.returncode, 2)
        combined_check = p_check.stdout + p_check.stderr
        self.assertIn("校园网", combined_check)
        self.assertIn("VPN", combined_check)
        self._assert_no_secret_leak(p_check.stdout, p_check.stderr)

        p_review = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(out_403),
            "--deepseek-model",
            "deepseek-r1",
            "--qwen-model",
            "qwen-max",
            "--all",
            "--round",
            "1",
        )
        self.assertEqual(p_review.returncode, 2)
        combined_rev = p_review.stdout + p_review.stderr
        self.assertIn("校园网", combined_rev)
        self.assertIn("VPN", combined_rev)
        self.assertIn("部分调用失败", combined_rev)
        self._assert_no_secret_leak(
            p_review.stdout,
            p_review.stderr,
            (out_403 / "review_round1.md").read_text(encoding="utf-8"),
            (out_403 / "review_round1.json").read_text(encoding="utf-8"),
        )

    def test_transient_500_retry_once(self) -> None:
        self.state.mode = "retry500"
        self.state.reset_metrics()
        status, data = tmr.http_json_request(
            f"{self.base_url}/chat/completions",
            api_key=FAKE_API_KEY,
            timeout=10,
            method="POST",
            payload={"model": "deepseek-r1", "messages": [{"role": "user", "content": "ping"}]},
            retry_once=True,
            backoff_seconds=0.05,
        )
        self.assertEqual(status, 200)
        self.assertEqual(self.state.retry_counter, 2)
        self.assertIn("AGREE", data["choices"][0]["message"]["content"])

    def test_length_truncation_auto_retry_and_400_fallback(self) -> None:
        # Case A: finish_reason=length with empty content retries once at 2x max_tokens and recovers AGREE.
        self.state.mode = "length_retry_ok"
        self.state.reset_metrics()
        rev = tmr.call_model_review(
            provider_label="DeepSeek",
            model_id="deepseek-r1",
            base_url=self.base_url,
            api_key=FAKE_API_KEY,
            user_prompt="review please",
            timeout=10,
            max_tokens=16384,
            temperature=0.2,
        )
        self.assertEqual(rev["status"], "ok")
        self.assertEqual(rev["verdict"], "AGREE")
        self.assertTrue(rev["retried_for_length"])
        self.assertEqual(rev["max_tokens_used"], 32768)
        self.assertEqual(rev["finish_reason"], "stop")
        self.assertEqual([r["max_tokens"] for r in self.state.requests_seen], [16384, 32768])
        self.assertIn("short final check", rev["reasoning_content"])
        self.assertNotIn("<think>", rev["content"])
        meta = tmr._format_review_meta(rev)
        self.assertIn("finish=stop", meta)
        self.assertIn("out=320 tok", meta)
        self.assertIn("retried", meta)

        # Case B: retry rejected with HTTP 400 falls back cleanly to attempt 1 instead of ERROR.
        self.state.mode = "length_retry_400"
        self.state.reset_metrics()
        rev_fb = tmr.call_model_review(
            provider_label="Qwen",
            model_id="qwen-max",
            base_url=self.base_url,
            api_key=FAKE_API_KEY,
            user_prompt="review please",
            timeout=10,
            max_tokens=16384,
            temperature=0.2,
        )
        self.assertEqual(rev_fb["status"], "ok")
        self.assertEqual(rev_fb["verdict"], "UNKNOWN")
        self.assertFalse(rev_fb["retried_for_length"])
        self.assertEqual(rev_fb["max_tokens_used"], 16384)
        self.assertIn("partial reasoning cut off", rev_fb["reasoning_content"])

        # Case C: partial non-empty content truncated by finish_reason=length also retries once and replaces it.
        self.state.mode = "partial_length_retry_ok"
        self.state.reset_metrics()
        rev_p = tmr.call_model_review(
            provider_label="Qwen",
            model_id="qwen-max",
            base_url=self.base_url,
            api_key=FAKE_API_KEY,
            user_prompt="review please",
            timeout=10,
            max_tokens=32768,
            temperature=0.2,
        )
        self.assertEqual(rev_p["status"], "ok")
        self.assertEqual(rev_p["verdict"], "AGREE")
        self.assertTrue(rev_p["retried_for_length"])
        self.assertEqual(rev_p["max_tokens_used"], 65536)
        self.assertEqual([r["max_tokens"] for r in self.state.requests_seen], [32768, 65536])
        self.assertIn("扩容重试后完成", rev_p["content"])
        self.assertNotIn("半截内容被截断", rev_p["content"])

    def test_extract_content_and_reasoning_variants(self) -> None:
        # Inline <think>...</think> + message.reasoning field
        c1, r1 = tmr._extract_content_and_reasoning(
            {
                "content": f"<think>检查密钥 {FAKE_API_KEY}</think>\n\nVERDICT: REVISE\n1. 修改页码。",
                "reasoning": "前置思考",
            },
            FAKE_API_KEY,
        )
        self.assertEqual(tmr.parse_verdict(c1), "REVISE")
        self.assertNotIn("<think>", c1)
        self.assertIn("前置思考", r1)
        self.assertIn("[REDACTED]", r1)
        self._assert_no_secret_leak(c1, r1)

        # message.thinking field + unclosed <think>
        c2, r2 = tmr._extract_content_and_reasoning(
            {"content": "<think>还未思考结束", "thinking": "思维链片段"},
            FAKE_API_KEY,
        )
        self.assertEqual(c2, "")
        self.assertEqual(tmr.parse_verdict(c2), "UNKNOWN")
        self.assertIn("思维链片段", r2)
        self.assertIn("还未思考结束", r2)

    def test_read_context_file_lossless_real_summary_json(self) -> None:
        summary_path = ROOT / "experiments" / "results" / "summary.json"
        text, truncated, orig_len = tmr.read_context_file(summary_path, tmr.MAX_CONTEXT_CHARS)
        self.assertFalse(truncated)
        self.assertLess(orig_len, tmr.MAX_CONTEXT_CHARS)
        parsed = json.loads(text)
        for ds_key in ("vocab_600_s42", "vocab_600_s101", "vocab_1000_s42"):
            self.assertIn(ds_key, parsed["datasets"])
        self.assertIn("pooled_across_all_datasets", parsed)
        self.assertIn("overall_auto_player_perf", parsed)

    def test_step3_auto_attaches_steps_1_and_2(self) -> None:
        self.state.mode = "round2"
        self.state.reset_metrics()
        proc = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(self.out_dir),
            "--step",
            "3",
            "--round",
            "1",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(len(self.state.requests_seen), 2)
        for req in self.state.requests_seen:
            self.assertIn("引用 L01-L14 原理说明。", req["user_text"])
            self.assertIn("受控基线与平均反应 42ms。", req["user_text"])
        data = json.loads((self.out_dir / "review_round1.json").read_text(encoding="utf-8"))
        ctx_files = data["steps"][0]["context_files"]
        self.assertTrue(any("step1_principles.md" in c for c in ctx_files))
        self.assertTrue(any("step2_experiments.md" in c for c in ctx_files))

    def test_skip_all_unknown_prior_review_on_auto_detect(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        bad_md = self.out_dir / "review_round1.md"
        bad_json = self.out_dir / "review_round1.json"
        bad_md.write_text("# Round 1\nUNUSABLE_PRIOR_MARKER\n", encoding="utf-8")
        bad_json.write_text(
            json.dumps(
                {
                    "round": 1,
                    "steps": [
                        {
                            "step": 1,
                            "reviews": {
                                "deepseek": {"verdict": "UNKNOWN", "content": ""},
                                "qwen": {"verdict": "UNKNOWN", "content": ""},
                            },
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.assertFalse(tmr.is_usable_prev_review(bad_md))

        # Auto-detect should skip the unusable prior review.
        self.state.mode = "round2"
        self.state.reset_metrics()
        p_auto = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(self.out_dir),
            "--step",
            "1",
        )
        self.assertEqual(p_auto.returncode, 0, p_auto.stdout + p_auto.stderr)
        self.assertIn("已自动跳过", p_auto.stdout)
        self.assertTrue(all("UNUSABLE_PRIOR_MARKER" not in r["user_text"] for r in self.state.requests_seen))
        r2_data = json.loads((self.out_dir / "review_round2.json").read_text(encoding="utf-8"))
        self.assertIsNone(r2_data["prev_review_file"])

        # Explicit --prev-review must still attach the specified file.
        self.state.reset_metrics()
        p_explicit = self._run_cli(
            "--report-dir",
            str(self.report_dir),
            "--out-dir",
            str(self.out_dir),
            "--step",
            "1",
            "--round",
            "3",
            "--prev-review",
            str(bad_md),
        )
        self.assertEqual(p_explicit.returncode, 0, p_explicit.stdout + p_explicit.stderr)
        self.assertTrue(all("UNUSABLE_PRIOR_MARKER" in r["user_text"] for r in self.state.requests_seen))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TongjiReviewTest)
    runner = unittest.TextTestRunner(verbosity=2)
    res = runner.run(suite)
    raise SystemExit(0 if res.wasSuccessful() else 1)
