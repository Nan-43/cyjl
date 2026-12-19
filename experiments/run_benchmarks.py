#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并行调用独立验证工具 tools/auto_player.py（真实无头 Chrome DOM 自动化），
在 3 组固定个人词库 × 4 个受控本地 file:// HTML 程序上执行全量基准实验。

输出结果至：experiments/results/<vocab_tag>__<program>.json
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "experiments"
RESULTS_DIR = EXP_DIR / "results"
AUTO_PLAYER = ROOT / "tools" / "auto_player.py"

PROGRAMS = {
    "ours": ROOT / "dist" / "index.html",
    "static_freq": EXP_DIR / "baseline_static_freq.html",
    "prob_weighted": EXP_DIR / "baseline_prob_weighted.html",
    "prob_greedy": EXP_DIR / "baseline_prob_greedy.html",
}

VOCAB_SETS = [
    ("vocab_600_s42", EXP_DIR / "vocab_600_s42.txt", 50),
    ("vocab_600_s101", EXP_DIR / "vocab_600_s101.txt", 50),
    ("vocab_1000_s42", EXP_DIR / "vocab_1000_s42.txt", 50),
]


@dataclass(frozen=True)
class Job:
    vocab_tag: str
    vocab_path: Path
    rounds: int
    program: str
    html_path: Path
    account: str
    out_json: Path
    log_txt: Path


def run_job(job: Job, seed: int, max_steps: int, round_delay: float, fast_timers: bool) -> dict:
    url = job.html_path.resolve().as_uri()
    assert url.startswith("file://"), f"禁止连接非本地 URL: {url}"
    cmd = [
        sys.executable,
        str(AUTO_PLAYER),
        "--vocab", str(job.vocab_path),
        "--url", url,
        "--rounds", str(job.rounds),
        "--account", job.account,
        "--mode", "study",
        "--allow-tone",
        "--interval", "0",
        "--round-delay", str(round_delay),
        "--on-stuck", "giveup",
        "--headless",
        "--max-steps", str(max_steps),
        "--seed", str(seed),
        "--log-json", str(job.out_json),
    ]
    if fast_timers:
        cmd.append("--fast-timers")
    t0 = time.perf_counter()
    print(f"[启动] {job.vocab_tag}__{job.program} -> {url} ({job.rounds} 局, account={job.account})", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=str(ROOT))
    elapsed = time.perf_counter() - t0
    job.log_txt.write_text(
        f"CMD: {' '.join(cmd)}\nRETURN: {proc.returncode}\nELAPSED_S: {elapsed:.2f}\n\n"
        f"=== STDOUT ===\n{proc.stdout}\n\n=== STDERR ===\n{proc.stderr}\n",
        encoding="utf-8",
    )
    if proc.returncode != 0 or not job.out_json.exists():
        raise RuntimeError(
            f"任务失败: {job.vocab_tag}__{job.program} (rc={proc.returncode}, elapsed={elapsed:.1f}s)\n"
            f"STDERR:\n{proc.stderr[-1000:]}\nSTDOUT:\n{proc.stdout[-1000:]}"
        )
    data = json.loads(job.out_json.read_text(encoding="utf-8"))
    chains = [r["total_chain_rows"] for r in data["rounds"]]
    moves = [r["player_moves"] for r in data["rounds"]]
    mean_chain = sum(chains) / len(chains) if chains else 0.0
    mean_moves = sum(moves) / len(moves) if moves else 0.0
    print(
        f"[完成] {job.vocab_tag}__{job.program} | {elapsed:.1f}s | "
        f"{data['rounds_completed']} 局 | avg_chain={mean_chain:.2f} avg_moves={mean_moves:.2f} | "
        f"react avg={data['avg_react_ms']:.1f}ms p95={data['p95_react_ms']:.1f}ms max={data['max_react_ms']:.1f}ms",
        flush=True,
    )
    return {
        "vocab_tag": job.vocab_tag,
        "program": job.program,
        "account": job.account,
        "url": url,
        "rounds": data["rounds_completed"],
        "elapsed_s": round(elapsed, 2),
        "mean_chain_rows": round(mean_chain, 2),
        "mean_player_moves": round(mean_moves, 2),
        "avg_react_ms": data["avg_react_ms"],
        "p95_react_ms": data["p95_react_ms"],
        "max_react_ms": data["max_react_ms"],
        "out_json": str(job.out_json),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="运行 3 词库 × 4 程序 受控接龙基准测试")
    ap.add_argument("--workers", type=int, default=4, help="并发 Chrome 数量（默认 4）")
    ap.add_argument("--seed", type=int, default=2026, help="auto_player 随机种子（默认 2026）")
    ap.add_argument("--max-steps", type=int, default=200, help="单局最大玩家手数（默认 200）")
    ap.add_argument("--round-delay", type=float, default=0.05, help="局间延迟（默认 0.05）")
    ap.add_argument("--only", nargs="*", help="仅运行指定 <vocab_tag>__<program> 任务")
    ap.add_argument("--fast-timers", action="store_true", help="传递 --fast-timers 给 auto_player.py")
    args = ap.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    logs_dir = RESULTS_DIR / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    prog_short = {
        "ours": "ours",
        "static_freq": "sf",
        "prob_weighted": "pw",
        "prob_greedy": "pg",
    }
    vocab_short = {
        "vocab_600_s42": "600s42",
        "vocab_600_s101": "600s101",
        "vocab_1000_s42": "1ks42",
    }

    jobs: List[Job] = []
    for vocab_tag, vocab_path, rounds in VOCAB_SETS:
        assert vocab_path.exists(), f"缺少词库: {vocab_path}"
        for program, html_path in PROGRAMS.items():
            assert html_path.exists(), f"缺少 HTML: {html_path}"
            key = f"{vocab_tag}__{program}"
            if args.only and key not in args.only:
                continue
            account = f"b_{vocab_short[vocab_tag]}_{prog_short[program]}"
            assert len(account) <= 20, f"账号名超过 20 字符: {account}"
            jobs.append(
                Job(
                    vocab_tag=vocab_tag,
                    vocab_path=vocab_path,
                    rounds=rounds,
                    program=program,
                    html_path=html_path,
                    account=account,
                    out_json=RESULTS_DIR / f"{key}.json",
                    log_txt=logs_dir / f"{key}.log",
                )
            )

    t_all = time.perf_counter()
    summaries = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(run_job, j, args.seed, args.max_steps, args.round_delay, args.fast_timers) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            summaries.append(fut.result())

    total_s = time.perf_counter() - t_all
    summaries.sort(key=lambda x: (x["vocab_tag"], x["program"]))
    manifest = {
        "seed": args.seed,
        "max_steps": args.max_steps,
        "round_delay": args.round_delay,
        "workers": args.workers,
        "total_elapsed_s": round(total_s, 2),
        "jobs": summaries,
    }
    (RESULTS_DIR / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[全部完成] 共 {len(summaries)} 组任务，总耗时 {total_s:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
