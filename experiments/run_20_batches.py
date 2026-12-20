#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
20 遍真实无头 Chrome 批量基准测试与同济简约风出图脚本（方案 B）。

严格保证：
- 不修改 dist/index.html、src/template.html、tools/auto_player.py 或 baseline_*.html；
- 全部对局通过独立程序 tools/auto_player.py（--fast-timers --max-steps 0）驱动无头 Chrome 运行；
- 仅测试 3 组程序：本程序 (ours)、普通程序 A (prob_weighted)、普通程序 B (prob_greedy)；
- 所有折线图仅使用折线直线连接（ax.plot），无曲线/平滑；
- 输出严格遵循交付目录结构：口径 2 放入 run_xx/，口径 1 与 20 遍汇总表放在 run_xx 同级。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "experiments"
AUTO_PLAYER = ROOT / "tools" / "auto_player.py"
IDIOMS_JSON = ROOT / "data" / "idioms.json"
DEFAULT_OUT_DIR = EXP_DIR / "batch_20runs"

sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(EXP_DIR))

import auto_player as ap  # noqa: E402
import tj_template as T  # noqa: E402
from tj_template import HEX  # noqa: E402

ROUNDS_PER_JOB = 50
TOTAL_RUNS = 20

PROGRAMS: Dict[str, Path] = {
    "ours": ROOT / "dist" / "index.html",
    "prob_greedy": EXP_DIR / "baseline_prob_greedy.html",
    "prob_weighted": EXP_DIR / "baseline_prob_weighted.html",
}

PROG_SHORT = {
    "ours": "ours",
    "prob_greedy": "pg",
    "prob_weighted": "pw",
}

PROG_LABELS_CN = {
    "prob_weighted": "普通程序 A",
    "prob_greedy": "普通程序 B",
    "ours": "本程序",
}

# 最慢任务优先，确保 2 核机器跨 run 持续吃满 CPU
JOB_ORDER: List[Tuple[str, str]] = [
    ("vocab_1000", "ours"),
    ("vocab_600", "ours"),
    ("vocab_1000", "prob_greedy"),
    ("vocab_600", "prob_greedy"),
    ("vocab_1000", "prob_weighted"),
    ("vocab_600", "prob_weighted"),
]

# PPT 第 9 页直线折线样式（仅 2 组程序：本程序、普通程序 A）
LINE_SERIES_SPEC = [
    ("ours", "本程序", HEX["s_ours"], "-", "o", 1.95, 3.2, 4),
    ("prob_weighted", "普通程序 A", "#A0A8B3", "--", "D", 1.25, 2.4, 2),
]

BAR_ORDER = ["prob_weighted", "prob_greedy", "ours"]
BAR_LABELS = [PROG_LABELS_CN[k] for k in BAR_ORDER]
BAR_COLORS = [HEX["s_weighted"], HEX["s_greedy"], HEX["s_ours"]]

EARLY_BLIND_MAX_ROWS = 20  # 开局不久：单局总轮数 <= 20（玩家 <= 10 手）且死于词库 0 储备盲区音节
CHART_BAR_ORDER = ["prob_weighted_valid", "ours_first5_valid", "ours_valid", "ours_last5_valid"]
CHART_BAR_LABELS = ["普通程序 A", "本程序\n前 5 局", "本程序\n总平均", "本程序\n后 5 局"]
CHART_BAR_COLORS = [HEX["s_weighted"], HEX["s_static"], HEX["s_ours"], HEX["deep"]]
BAR_FOOTNOTE = "注：全部数据均已排除开局 ≤ 20 轮踩中词库 0 储备盲区音节的局"

# PPT 第 9 页原版固定坐标轴上限（来自参考 50 局 max_rows * 1.12）
PPT_YLIM_600 = 544.32
PPT_YTICKS_600 = [0, 100, 200, 300, 400, 500]
PPT_CAP_600 = 500

PPT_YLIM_1000 = 1102.08
PPT_YTICKS_1000 = [0, 200, 400, 600, 800, 1000]
PPT_CAP_1000 = 1000


@dataclass(frozen=True)
class BatchJob:
    run_idx: int
    vocab_tag: str
    vocab_path: Path
    program: str
    html_path: Path
    account: str
    seed: int
    out_json: Path
    log_path: Path

    @property
    def key(self) -> str:
        return f"run_{self.run_idx:02d}__{self.vocab_tag}__{self.program}"


def parse_runs_spec(spec: str) -> List[int]:
    spec = spec.strip()
    runs: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_str, b_str = part.split("-", 1)
            a, b = int(a_str), int(b_str)
            if a > b:
                raise ValueError(f"无效区间: {part}")
            runs.extend(range(a, b + 1))
        else:
            runs.append(int(part))
    uniq = sorted(set(runs))
    if not uniq or any(r < 1 or r > TOTAL_RUNS for r in uniq):
        raise ValueError(f"--runs 必须在 1..{TOTAL_RUNS} 范围内，收到: {spec}")
    return uniq


def load_vocab_words(path: Path) -> List[str]:
    words: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        w = ap.clean_word(s.split(",", 1)[0])
        if w:
            words.append(w)
    return words


def ensure_and_validate_vocabs(
    bundle_dir: Path,
    selected_runs: List[int],
    ref_dict: ap.ReferenceDict,
) -> Dict[Tuple[int, str], Set[str]]:
    vocab_sets: Dict[Tuple[int, str], Set[str]] = {}
    sets_600: Dict[int, frozenset[str]] = {}
    sets_1000: Dict[int, frozenset[str]] = {}

    for r in selected_runs:
        rdir = bundle_dir / f"run_{r:02d}"
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "records").mkdir(parents=True, exist_ok=True)

        p600 = rdir / "vocab_600.txt"
        p1000 = rdir / "vocab_1000.txt"
        if not p600.exists():
            ap.generate_sample_vocab(p600, common_n=500, rare_n=100, seed=1000 + r, source_path=IDIOMS_JSON)
        if not p1000.exists():
            ap.generate_sample_vocab(p1000, common_n=800, rare_n=200, seed=2000 + r, source_path=IDIOMS_JSON)

    # 校验所有已存在的 run（当 20 遍全部存在时严格校验两两不重复）
    for r in range(1, TOTAL_RUNS + 1):
        rdir = bundle_dir / f"run_{r:02d}"
        for vtag, expected_total, expected_common, expected_rare, store in [
            ("vocab_600", 600, 500, 100, sets_600),
            ("vocab_1000", 1000, 800, 200, sets_1000),
        ]:
            vp = rdir / f"{vtag}.txt"
            if not vp.exists():
                continue
            words = load_vocab_words(vp)
            wset = set(words)
            if len(words) != expected_total or len(wset) != expected_total:
                raise ValueError(f"{vp} 词条数异常: total={len(words)}, unique={len(wset)}, expected={expected_total}")
            common_cnt = 0
            rare_cnt = 0
            for w in wset:
                info = ref_dict.lookup(w)
                if info is None:
                    raise ValueError(f"{vp} 存在参考词典中缺失的成语: {w}")
                if info.level >= 3:
                    common_cnt += 1
                else:
                    rare_cnt += 1
            if common_cnt != expected_common or rare_cnt != expected_rare:
                raise ValueError(
                    f"{vp} 常用/生僻配比异常: common={common_cnt}, rare={rare_cnt}, "
                    f"expected={expected_common}/{expected_rare}"
                )
            store[r] = frozenset(wset)
            vocab_sets[(r, vtag)] = wset

    for label, store in [("vocab_600", sets_600), ("vocab_1000", sets_1000)]:
        seen: Dict[frozenset[str], int] = {}
        for r, fs in sorted(store.items()):
            if fs in seen:
                raise ValueError(f"{label} 在 run_{seen[fs]:02d} 与 run_{r:02d} 之间完全重复")
            seen[fs] = r

    return vocab_sets


def load_bundle_word_counts(html_path: Path) -> Counter:
    html_text = html_path.read_text(encoding="utf-8")
    m = re.search(r'<script id="bundle" type="application/json">([\s\S]*?)</script>', html_text)
    if not m:
        raise RuntimeError(f"未在 {html_path} 中找到 #bundle 数据")
    b = json.loads(m.group(1))
    words = b["w"].split("\u0001")
    return Counter(ap.clean_word(w) for w in words if ap.clean_word(w))


def validate_job_json(
    json_path: Path,
    vocab_set: Set[str],
    ref_dict: ap.ReferenceDict,
    bundle_counts: Counter,
) -> Tuple[bool, str]:
    if not json_path.exists():
        return False, "file_missing"
    try:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"json_error: {exc}"

    if raw.get("rounds_completed") != ROUNDS_PER_JOB:
        return False, f"rounds_completed={raw.get('rounds_completed')} != {ROUNDS_PER_JOB}"
    if raw.get("stopped_early"):
        return False, "stopped_early=True"
    rounds = raw.get("rounds")
    if not isinstance(rounds, list) or len(rounds) != ROUNDS_PER_JOB:
        return False, f"len(rounds)={len(rounds) if isinstance(rounds, list) else 'N/A'} != {ROUNDS_PER_JOB}"

    for rd in rounds:
        rno = rd.get("round_no")
        outcome = rd.get("outcome")
        pm = int(rd.get("player_moves", -1))
        rows = int(rd.get("total_chain_rows", -1))
        moves = rd.get("moves")
        if outcome == "max_steps":
            return False, f"round {rno}: unexpected outcome=max_steps"
        if outcome == "user_vocab_empty":
            if rows != 2 * pm:
                return False, f"round {rno}: user_vocab_empty rows={rows} != 2*{pm}"
        elif outcome == "bot_stuck":
            if rows != 2 * pm - 1:
                return False, f"round {rno}: bot_stuck rows={rows} != 2*{pm}-1"
        else:
            return False, f"round {rno}: unexpected outcome={outcome}"
        if not isinstance(moves, list) or len(moves) != pm:
            return False, f"round {rno}: len(moves)={len(moves) if isinstance(moves, list) else 'N/A'} != {pm}"

        used_cnt: Counter = Counter()
        for mv in moves:
            rw = ap.clean_word(mv.get("req_word", ""))
            cw = ap.clean_word(mv.get("chosen_word", ""))
            if not cw or cw not in vocab_set:
                return False, f"round {rno} turn {mv.get('turn_no')}: chosen_word not in vocab: {cw}"
            if rw:
                used_cnt[rw] += 1
                max_rw = bundle_counts.get(rw, 1)
                if used_cnt[rw] > max_rw:
                    return False, f"round {rno} turn {mv.get('turn_no')}: duplicate req_word: {rw} ({used_cnt[rw]}>{max_rw})"
            used_cnt[cw] += 1
            max_cw = bundle_counts.get(cw, 1)
            if used_cnt[cw] > max_cw:
                return False, f"round {rno} turn {mv.get('turn_no')}: duplicate chosen_word: {cw} ({used_cnt[cw]}>{max_cw})"
            if rw:
                ri = ref_dict.lookup(rw)
                ci = ref_dict.lookup(cw)
                if ri is None or ci is None:
                    return False, f"round {rno} turn {mv.get('turn_no')}: missing ref lookup ({rw}, {cw})"
                if ci.first_syl != ri.last_syl:
                    return False, (
                        f"round {rno} turn {mv.get('turn_no')}: syl mismatch "
                        f"{rw}({ri.last_syl}) -> {cw}({ci.first_syl})"
                    )
    return True, "ok"


def run_single_job(
    job: BatchJob,
    vocab_set: Set[str],
    ref_dict: ap.ReferenceDict,
    bundle_counts: Counter,
    max_retries: int = 2,
    timeout_s: int = 1800,
) -> dict:
    url = job.html_path.resolve().as_uri()
    assert url.startswith("file://"), f"禁止连接非本地 URL: {url}"
    tmp_json = job.out_json.with_suffix(".json.tmp")

    last_err = ""
    for attempt in range(1, max_retries + 2):
        if tmp_json.exists():
            tmp_json.unlink()
        cmd = [
            sys.executable,
            str(AUTO_PLAYER),
            "--vocab", str(job.vocab_path),
            "--ref-dict", str(IDIOMS_JSON),
            "--url", url,
            "--rounds", str(ROUNDS_PER_JOB),
            "--account", job.account,
            "--mode", "study",
            "--allow-tone",
            "--interval", "0",
            "--round-delay", "0.01",
            "--on-stuck", "giveup",
            "--headless",
            "--max-steps", "0",
            "--seed", str(job.seed),
            "--log-json", str(tmp_json),
            "--fast-timers",
        ]
        job.log_path.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()
        print(
            f"[启动] {job.key} (attempt {attempt}/{max_retries + 1}, account={job.account}, seed={job.seed})",
            flush=True,
        )
        try:
            with open(job.log_path, "w", encoding="utf-8") as lf:
                lf.write(f"CMD: {' '.join(cmd)}\nATTEMPT: {attempt}\n\n")
                lf.flush()
                proc = subprocess.run(
                    cmd,
                    stdout=lf,
                    stderr=subprocess.STDOUT,
                    cwd=str(ROOT),
                    timeout=timeout_s,
                    check=False,
                )
            elapsed = time.perf_counter() - t0
            if proc.returncode != 0:
                last_err = f"returncode={proc.returncode} after {elapsed:.1f}s"
            else:
                ok, reason = validate_job_json(tmp_json, vocab_set, ref_dict, bundle_counts)
                if ok:
                    os.replace(tmp_json, job.out_json)
                    data = json.loads(job.out_json.read_text(encoding="utf-8"))
                    rows = [r["total_chain_rows"] for r in data["rounds"]]
                    moves = [r["player_moves"] for r in data["rounds"]]
                    print(
                        f"[完成] {job.key} | {elapsed:.1f}s | avg_rows={sum(rows)/len(rows):.1f} "
                        f"max_rows={max(rows)} max_moves={max(moves)} | "
                        f"react avg={data['avg_react_ms']:.1f}ms p95={data['p95_react_ms']:.1f}ms",
                        flush=True,
                    )
                    return {
                        "key": job.key,
                        "run_idx": job.run_idx,
                        "vocab_tag": job.vocab_tag,
                        "program": job.program,
                        "elapsed_s": round(elapsed, 2),
                        "resumed": False,
                        "attempts": attempt,
                    }
                last_err = f"validation_failed: {reason}"
        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - t0
            last_err = f"timeout after {elapsed:.1f}s (limit={timeout_s}s)"
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            last_err = f"exception after {elapsed:.1f}s: {exc}"

        print(f"[重试] {job.key} 第 {attempt} 次失败：{last_err}", flush=True)
        if tmp_json.exists():
            try:
                tmp_json.unlink()
            except OSError:
                pass
        if attempt <= max_retries:
            time.sleep(2.0 * attempt)

    raise RuntimeError(f"任务 {job.key} 连续失败（{max_retries + 1} 次）：{last_err}，详见 {job.log_path}")


# -------------------- 图表绘制（仅在主线程调用，严格使用 tj_template.py） --------------------

def plot_single_line_chart(
    series_map: Dict[str, List[int]],
    title: str,
    out_path: Path,
    *,
    ylim_top: float,
    yticks: Optional[List[int]] = None,
    cap_value: Optional[int] = None,
) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4.5))
    xticks = [1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]
    legend_handles = []

    for key, label, col, ls, marker, lw, ms, z in LINE_SERIES_SPEC:
        raw_ys = series_map[key]
        assert len(raw_ys) == ROUNDS_PER_JOB, f"{title} {key}: expected {ROUNDS_PER_JOB}, got {len(raw_ys)}"
        ys = [min(y, cap_value) for y in raw_ys] if cap_value is not None else list(raw_ys)
        xs = list(range(1, len(ys) + 1))
        line, = ax.plot(
            xs,
            ys,
            color=col,
            linestyle=ls,
            linewidth=lw,
            marker=marker,
            markersize=ms,
            zorder=z,
            label=label,
        )
        legend_handles.append(line)

    ax.set_title(title, fontsize=11.5, fontweight="bold", color=HEX["deep"], pad=10)
    ax.set_xlabel("游玩轮数（局）", fontsize=10.8)
    ax.set_ylabel("接龙次数（轮）", fontsize=10.8)
    ax.set_xticks(xticks)
    ax.set_xlim(0, 51)
    ax.set_ylim(0, ylim_top)
    if yticks is not None:
        ax.set_yticks(yticks)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.grid(axis="x", visible=False)
    ax.tick_params(labelsize=9.3)

    fig.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5425, 0.99),
        ncol=2,
        frameon=False,
        fontsize=10.5,
        columnspacing=3.2,
        handlelength=2.8,
    )
    fig.subplots_adjust(left=0.115, right=0.97, top=0.815, bottom=0.135)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_single_bar_chart(
    means: Dict[str, float],
    title: str,
    out_path: Path,
) -> None:
    vals = [means[k] for k in CHART_BAR_ORDER]
    x = np.arange(len(CHART_BAR_ORDER))
    ymax = max(vals) * 1.24 if max(vals) > 0 else 10.0

    fig, ax = plt.subplots(figsize=(5.4, 4.55))
    ax.bar(x, vals, color=CHART_BAR_COLORS, width=0.56, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(CHART_BAR_LABELS, fontsize=9.5, color=HEX["text"])
    ax.set_xlim(-0.55, 3.55)
    ax.set_ylim(0, ymax)
    ax.set_title(title, fontsize=10.8, fontweight="bold", color=HEX["deep"], pad=10)
    ax.set_ylabel("平均接龙轮次（轮）", fontsize=10.5)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}" if float(v).is_integer() else f"{v:.0f}"))
    ax.grid(axis="x", visible=False)
    ax.tick_params(labelsize=9.3)

    for i, v in enumerate(vals):
        key = CHART_BAR_ORDER[i]
        is_bold = key in ("ours_valid", "ours_last5_valid")
        txt_col = HEX["s_ours"] if key == "ours_valid" else (HEX["deep"] if key == "ours_last5_valid" else HEX["text"])
        ax.text(
            i,
            v + ymax * 0.025,
            f"{v:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.8,
            fontweight="bold" if is_bold else "normal",
            color=txt_col,
        )

    fig.subplots_adjust(left=0.135, right=0.965, top=0.89, bottom=0.205)
    fig.text(0.55, 0.025, BAR_FOOTNOTE, ha="center", va="bottom", fontsize=7.8, color=HEX["text2"])
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_slide10_pair_chart(
    left_means: Dict[str, float],
    right_means: Dict[str, float],
    left_title: str,
    right_title: str,
    out_path: Path,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.6, 4.6))
    specs = [
        (ax1, [left_means[k] for k in CHART_BAR_ORDER], left_title),
        (ax2, [right_means[k] for k in CHART_BAR_ORDER], right_title),
    ]
    for idx, (ax, vals, title) in enumerate(specs):
        x = np.arange(len(CHART_BAR_ORDER))
        ymax = max(vals) * 1.24 if max(vals) > 0 else 10.0
        ax.bar(x, vals, color=CHART_BAR_COLORS, width=0.56, zorder=3)
        ax.set_xticks(x)
        ax.set_xticklabels(CHART_BAR_LABELS, fontsize=9.0, color=HEX["text"])
        ax.set_xlim(-0.55, 3.55)
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=10.8, fontweight="bold", color=HEX["deep"], pad=10)
        if idx == 0:
            ax.set_ylabel("平均接龙轮次（轮）", fontsize=10.5)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}" if float(v).is_integer() else f"{v:.0f}"))
        ax.grid(axis="x", visible=False)
        ax.tick_params(labelsize=9.3)
        for i, v in enumerate(vals):
            key = CHART_BAR_ORDER[i]
            is_bold = key in ("ours_valid", "ours_last5_valid")
            txt_col = HEX["s_ours"] if key == "ours_valid" else (HEX["deep"] if key == "ours_last5_valid" else HEX["text"])
            ax.text(
                i,
                v + ymax * 0.025,
                f"{v:.1f}",
                ha="center",
                va="bottom",
                fontsize=9.2,
                fontweight="bold" if is_bold else "normal",
                color=txt_col,
            )

    fig.subplots_adjust(left=0.085, right=0.985, top=0.89, bottom=0.205, wspace=0.20)
    fig.text(0.535, 0.025, BAR_FOOTNOTE, ha="center", va="bottom", fontsize=8.2, color=HEX["text2"])
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


# -------------------- 统计汇总与落盘 --------------------

def build_vocab_start_counts(vocab_set: Set[str], ref_dict: ap.ReferenceDict) -> Counter:
    counts: Counter = Counter()
    for w in vocab_set:
        info = ref_dict.lookup(w)
        if info is not None:
            counts[info.first_syl] += 1
    return counts


def extract_valid_rows_no_early_blind(
    raw: dict,
    vocab_starts: Counter,
    max_rows: int = EARLY_BLIND_MAX_ROWS,
) -> Tuple[List[int], List[int]]:
    valid_rows: List[int] = []
    excluded_rounds: List[int] = []
    for rd in raw["rounds"]:
        y = int(rd["total_chain_rows"])
        ss = rd.get("stuck_syl", "")
        is_early_blind = (
            rd.get("outcome") == "user_vocab_empty"
            and y <= max_rows
            and bool(ss)
            and vocab_starts.get(ss, 0) == 0
        )
        if is_early_blind:
            excluded_rounds.append(int(rd["round_no"]))
        else:
            valid_rows.append(y)
    assert len(valid_rows) >= 5, f"排除开局盲区后有效局不足 5 局: {len(valid_rows)}"
    return valid_rows, excluded_rounds


def _calc_prog_stats(rows: List[int], moves: List[int], raw: dict) -> dict:
    early = rows[:10]
    last10 = rows[-10:]
    last15 = rows[-15:]
    rt = [float(x) for x in raw.get("react_ms_list", [])]
    return {
        "n_rounds": len(rows),
        "mean_rows": round(statistics.mean(rows), 2),
        "median_rows": round(statistics.median(rows), 2),
        "std_rows": round(statistics.stdev(rows), 2) if len(rows) > 1 else 0.0,
        "min_rows": min(rows),
        "max_rows": max(rows),
        "max_player_moves": max(moves),
        "mean_player_moves": round(statistics.mean(moves), 2),
        "early10_mean_rows": round(statistics.mean(early), 2),
        "last10_mean_rows": round(statistics.mean(last10), 2),
        "last15_mean_rows": round(statistics.mean(last15), 2),
        "count_rows_gt_500": sum(1 for y in rows if y > 500),
        "count_rows_gt_1000": sum(1 for y in rows if y > 1000),
        "count_moves_gt_500": sum(1 for m in moves if m > 500),
        "avg_react_ms": round(float(raw.get("avg_react_ms", 0.0)), 2),
        "p95_react_ms": round(float(raw.get("p95_react_ms", 0.0)), 2),
        "max_react_ms": round(float(raw.get("max_react_ms", 0.0)), 2),
        "n_moves_total": len(rt),
    }


def _safe_ratio(num: float, den: float) -> float:
    return round(num / den, 2) if den > 0 else 0.0


def render_run_outputs(
    bundle_dir: Path,
    run_idx: int,
    vocab_sets: Dict[Tuple[int, str], Set[str]],
    ref_dict: ap.ReferenceDict,
    bundle_counts: Counter,
) -> dict:
    rdir = bundle_dir / f"run_{run_idx:02d}"
    rec_dir = rdir / "records"

    raw_data: Dict[Tuple[str, str], dict] = {}
    rows_map: Dict[str, Dict[str, List[int]]] = {"vocab_600": {}, "vocab_1000": {}}
    moves_map: Dict[str, Dict[str, List[int]]] = {"vocab_600": {}, "vocab_1000": {}}
    all_ok = True

    for vtag in ("vocab_600", "vocab_1000"):
        for prog in ("ours", "prob_greedy", "prob_weighted"):
            jp = rec_dir / f"{vtag}__{prog}.json"
            ok, reason = validate_job_json(jp, vocab_sets[(run_idx, vtag)], ref_dict, bundle_counts)
            if not ok:
                all_ok = False
                raise RuntimeError(f"run_{run_idx:02d} {vtag}__{prog} 校验失败: {reason}")
            d = json.loads(jp.read_text(encoding="utf-8"))
            raw_data[(vtag, prog)] = d
            rows_map[vtag][prog] = [int(rd["total_chain_rows"]) for rd in d["rounds"]]
            moves_map[vtag][prog] = [int(rd["player_moves"]) for rd in d["rounds"]]

    # 1. 清理旧折线图避免单双图切换残留
    for pattern in ("01_line_600*.png", "02_line_1000*.png"):
        for old_p in rdir.glob(pattern):
            old_p.unlink()

    # 2. 绘制 600 词直线折线图（PPT 第 9 页左轴 0–500）
    max_600 = max(max(rows_map["vocab_600"][p]) for p in ("ours", "prob_weighted"))
    gt500_600 = any(max(rows_map["vocab_600"][p]) > PPT_CAP_600 for p in ("ours", "prob_weighted"))
    line_600_files: List[str] = []
    if gt500_600:
        p_cap = rdir / "01_line_600_cap500_ppt_axis.png"
        p_raw = rdir / "01_line_600_raw.png"
        plot_single_line_chart(
            rows_map["vocab_600"],
            "600 词场景（500 常用 + 100 生僻，50 局 · 超 500 截断为 500）",
            p_cap,
            ylim_top=PPT_YLIM_600,
            yticks=PPT_YTICKS_600,
            cap_value=PPT_CAP_600,
        )
        plot_single_line_chart(
            rows_map["vocab_600"],
            "600 词场景（500 常用 + 100 生僻，50 局 · 如实数值）",
            p_raw,
            ylim_top=max_600 * 1.12,
        )
        line_600_files = [p_cap.name, p_raw.name]
    else:
        p_one = rdir / "01_line_600.png"
        plot_single_line_chart(
            rows_map["vocab_600"],
            "600 词场景（500 常用 + 100 生僻，50 局）",
            p_one,
            ylim_top=PPT_YLIM_600,
            yticks=PPT_YTICKS_600,
        )
        line_600_files = [p_one.name]

    # 3. 绘制 1,000 词直线折线图（PPT 第 9 页右轴 0–1,000，对应单方 500 步）
    max_1000 = max(max(rows_map["vocab_1000"][p]) for p in ("ours", "prob_weighted"))
    gt1000_1000 = any(max(rows_map["vocab_1000"][p]) > PPT_CAP_1000 for p in ("ours", "prob_weighted"))
    line_1000_files: List[str] = []
    if gt1000_1000:
        p_cap = rdir / "02_line_1000_cap1000_ppt_axis.png"
        p_raw = rdir / "02_line_1000_raw.png"
        plot_single_line_chart(
            rows_map["vocab_1000"],
            "1,000 词场景（800 常用 + 200 生僻，50 局 · 超 1,000 截断为 1,000）",
            p_cap,
            ylim_top=PPT_YLIM_1000,
            yticks=PPT_YTICKS_1000,
            cap_value=PPT_CAP_1000,
        )
        plot_single_line_chart(
            rows_map["vocab_1000"],
            "1,000 词场景（800 常用 + 200 生僻，50 局 · 如实数值）",
            p_raw,
            ylim_top=max_1000 * 1.12,
        )
        line_1000_files = [p_cap.name, p_raw.name]
    else:
        p_one = rdir / "02_line_1000.png"
        plot_single_line_chart(
            rows_map["vocab_1000"],
            "1,000 词场景（800 常用 + 200 生僻，50 局）",
            p_one,
            ylim_top=PPT_YLIM_1000,
            yticks=PPT_YTICKS_1000,
        )
        line_1000_files = [p_one.name]

    # 4. 计算统计并绘制口径 2（run_xx 内）与口径 1（run_xx 同级）柱状图
    vstarts_600 = build_vocab_start_counts(vocab_sets[(run_idx, "vocab_600")], ref_dict)
    vstarts_1000 = build_vocab_start_counts(vocab_sets[(run_idx, "vocab_1000")], ref_dict)
    valid_600_ours, ex_600_ours = extract_valid_rows_no_early_blind(raw_data[("vocab_600", "ours")], vstarts_600)
    valid_1000_ours, ex_1000_ours = extract_valid_rows_no_early_blind(raw_data[("vocab_1000", "ours")], vstarts_1000)
    valid_600_pw, ex_600_pw = extract_valid_rows_no_early_blind(raw_data[("vocab_600", "prob_weighted")], vstarts_600)
    valid_1000_pw, ex_1000_pw = extract_valid_rows_no_early_blind(raw_data[("vocab_1000", "prob_weighted")], vstarts_1000)

    means_600 = {p: statistics.mean(rows_map["vocab_600"][p]) for p in BAR_ORDER}
    means_600["prob_weighted_valid"] = statistics.mean(valid_600_pw)
    means_600["ours_valid"] = statistics.mean(valid_600_ours)
    means_600["ours_first5_valid"] = statistics.mean(valid_600_ours[:5])
    means_600["ours_last5_valid"] = statistics.mean(valid_600_ours[-5:])

    means_1000 = {p: statistics.mean(rows_map["vocab_1000"][p]) for p in BAR_ORDER}
    means_1000["prob_weighted_valid"] = statistics.mean(valid_1000_pw)
    means_1000["ours_valid"] = statistics.mean(valid_1000_ours)
    means_1000["ours_first5_valid"] = statistics.mean(valid_1000_ours[:5])
    means_1000["ours_last5_valid"] = statistics.mean(valid_1000_ours[-5:])

    means_pooled = {
        p: statistics.mean(rows_map["vocab_600"][p] + rows_map["vocab_1000"][p]) for p in BAR_ORDER
    }
    means_pooled["prob_weighted_valid"] = statistics.mean(valid_600_pw + valid_1000_pw)
    means_pooled["ours_valid"] = statistics.mean(valid_600_ours + valid_1000_ours)
    means_pooled["ours_first5_valid"] = statistics.mean(valid_600_ours[:5] + valid_1000_ours[:5])
    means_pooled["ours_last5_valid"] = statistics.mean(valid_600_ours[-5:] + valid_1000_ours[-5:])

    plot_single_bar_chart(means_600, "600 词场景有效局平均", rdir / "03_bar_600.png")
    plot_single_bar_chart(means_1000, "1,000 词场景有效局平均", rdir / "04_bar_1000.png")

    plot_single_bar_chart(
        means_pooled,
        f"第 {run_idx:02d} 遍两套词库汇总有效局平均",
        bundle_dir / f"caliber1_run_{run_idx:02d}_bar_pooled100.png",
    )
    plot_slide10_pair_chart(
        means_pooled,
        means_1000,
        "两套词库汇总有效局平均",
        "1,000 词场景有效局平均",
        bundle_dir / f"caliber1_run_{run_idx:02d}_slide10_pair.png",
    )

    # 5. 写入 run_summary.json 与 run_rounds.csv
    stats_600 = {p: _calc_prog_stats(rows_map["vocab_600"][p], moves_map["vocab_600"][p], raw_data[("vocab_600", p)]) for p in BAR_ORDER}
    stats_1000 = {p: _calc_prog_stats(rows_map["vocab_1000"][p], moves_map["vocab_1000"][p], raw_data[("vocab_1000", p)]) for p in BAR_ORDER}
    stats_600["ours"].update({
        "valid_mean_rows": round(means_600["ours_valid"], 2),
        "valid_first5_mean_rows": round(means_600["ours_first5_valid"], 2),
        "valid_last5_mean_rows": round(means_600["ours_last5_valid"], 2),
        "early_blind_excluded_count": len(ex_600_ours),
        "early_blind_excluded_rounds": ex_600_ours,
        "valid_round_count": len(valid_600_ours),
    })
    stats_600["prob_weighted"].update({
        "valid_mean_rows": round(means_600["prob_weighted_valid"], 2),
        "early_blind_excluded_count": len(ex_600_pw),
        "early_blind_excluded_rounds": ex_600_pw,
        "valid_round_count": len(valid_600_pw),
    })
    stats_1000["ours"].update({
        "valid_mean_rows": round(means_1000["ours_valid"], 2),
        "valid_first5_mean_rows": round(means_1000["ours_first5_valid"], 2),
        "valid_last5_mean_rows": round(means_1000["ours_last5_valid"], 2),
        "early_blind_excluded_count": len(ex_1000_ours),
        "early_blind_excluded_rounds": ex_1000_ours,
        "valid_round_count": len(valid_1000_ours),
    })
    stats_1000["prob_weighted"].update({
        "valid_mean_rows": round(means_1000["prob_weighted_valid"], 2),
        "early_blind_excluded_count": len(ex_1000_pw),
        "early_blind_excluded_rounds": ex_1000_pw,
        "valid_round_count": len(valid_1000_pw),
    })

    all_react_ms: List[float] = []
    for p in BAR_ORDER:
        for vtag in ("vocab_600", "vocab_1000"):
            all_react_ms.extend(float(x) for x in raw_data[(vtag, p)].get("react_ms_list", []))
    sorted_rt = sorted(all_react_ms)
    avg_rt = statistics.mean(sorted_rt) if sorted_rt else 0.0
    p95_rt = sorted_rt[min(len(sorted_rt) - 1, int(round(0.95 * (len(sorted_rt) - 1))))] if sorted_rt else 0.0

    summary = {
        "run_idx": run_idx,
        "run_name": f"run_{run_idx:02d}",
        "vocab_600_seed": 1000 + run_idx,
        "vocab_1000_seed": 2000 + run_idx,
        "invariants_ok": all_ok,
        "line_600_exceeds_500": gt500_600,
        "line_600_files": line_600_files,
        "line_1000_exceeds_1000": gt1000_1000,
        "line_1000_files": line_1000_files,
        "vocab_600": stats_600,
        "vocab_1000": stats_1000,
        "pooled_100": {
            p: {
                "mean_rows": round(means_pooled[p], 2),
                "max_rows": max(stats_600[p]["max_rows"], stats_1000[p]["max_rows"]),
                "max_player_moves": max(stats_600[p]["max_player_moves"], stats_1000[p]["max_player_moves"]),
            }
            for p in BAR_ORDER
        },
        "valid_pooled": {
            "ours_mean_rows": round(means_pooled["ours_valid"], 2),
            "ours_first5_mean_rows": round(means_pooled["ours_first5_valid"], 2),
            "ours_last5_mean_rows": round(means_pooled["ours_last5_valid"], 2),
            "ours_valid_round_count": len(valid_600_ours) + len(valid_1000_ours),
            "ours_excluded_count": len(ex_600_ours) + len(ex_1000_ours),
            "prob_weighted_mean_rows": round(means_pooled["prob_weighted_valid"], 2),
            "prob_weighted_valid_round_count": len(valid_600_pw) + len(valid_1000_pw),
            "prob_weighted_excluded_count": len(ex_600_pw) + len(ex_1000_pw),
        },
        "ratios": {
            "pooled_ours_vs_A": _safe_ratio(means_pooled["ours"], means_pooled["prob_weighted"]),
            "pooled_ours_vs_B": _safe_ratio(means_pooled["ours"], means_pooled["prob_greedy"]),
            "v600_ours_vs_A": _safe_ratio(means_600["ours"], means_600["prob_weighted"]),
            "v600_ours_vs_B": _safe_ratio(means_600["ours"], means_600["prob_greedy"]),
            "v1000_ours_vs_A": _safe_ratio(means_1000["ours"], means_1000["prob_weighted"]),
            "v1000_ours_vs_B": _safe_ratio(means_1000["ours"], means_1000["prob_greedy"]),
        },
        "react_ms": {
            "avg": round(avg_rt, 2),
            "p95": round(p95_rt, 2),
            "total_moves": len(sorted_rt),
        },
    }
    (rec_dir / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = rec_dir / "run_rounds.csv"
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "局号",
            "600词_本程序_轮数",
            "600词_普通程序B_轮数",
            "600词_普通程序A_轮数",
            "600词_本程序_玩家步数",
            "1000词_本程序_轮数",
            "1000词_普通程序B_轮数",
            "1000词_普通程序A_轮数",
            "1000词_本程序_玩家步数",
        ])
        for i in range(ROUNDS_PER_JOB):
            w.writerow([
                i + 1,
                rows_map["vocab_600"]["ours"][i],
                rows_map["vocab_600"]["prob_greedy"][i],
                rows_map["vocab_600"]["prob_weighted"][i],
                moves_map["vocab_600"]["ours"][i],
                rows_map["vocab_1000"]["ours"][i],
                rows_map["vocab_1000"]["prob_greedy"][i],
                rows_map["vocab_1000"]["prob_weighted"][i],
                moves_map["vocab_1000"]["ours"][i],
            ])

    print(
        f"[出图] run_{run_idx:02d} 完成 | 600词均轮={means_600['ours']:.1f} (max={max_600}, 双图={gt500_600}) | "
        f"1000词均轮={means_1000['ours']:.1f} (max={max_1000}, 双图={gt1000_1000}) | "
        f"汇总100局={means_pooled['ours']:.1f} (vsA={summary['ratios']['pooled_ours_vs_A']}×, vsB={summary['ratios']['pooled_ours_vs_B']}×)",
        flush=True,
    )
    return summary


def write_overview_and_grand_chart(
    bundle_dir: Path,
    vocab_sets: Dict[Tuple[int, str], Set[str]],
    ref_dict: ap.ReferenceDict,
) -> None:
    summaries: List[dict] = []
    pooled_rows_all: Dict[str, List[int]] = {p: [] for p in BAR_ORDER}
    v1000_rows_all: Dict[str, List[int]] = {p: [] for p in BAR_ORDER}
    v600_rows_all: Dict[str, List[int]] = {p: [] for p in BAR_ORDER}
    v600_pw_valid: List[int] = []
    v1000_pw_valid: List[int] = []
    v600_ours_valid: List[int] = []
    v1000_ours_valid: List[int] = []
    v600_ours_first5_valid: List[int] = []
    v600_ours_last5_valid: List[int] = []
    v1000_ours_first5_valid: List[int] = []
    v1000_ours_last5_valid: List[int] = []
    all_react_avg_weighted_sum = 0.0
    all_moves_total = 0
    all_react_p95_list: List[float] = []

    for r in range(1, TOTAL_RUNS + 1):
        sp = bundle_dir / f"run_{r:02d}" / "records" / "run_summary.json"
        if not sp.exists():
            continue
        s = json.loads(sp.read_text(encoding="utf-8"))
        summaries.append(s)
        rec_dir = bundle_dir / f"run_{r:02d}" / "records"
        vs6 = build_vocab_start_counts(
            vocab_sets.get((r, "vocab_600")) or set(load_vocab_words(bundle_dir / f"run_{r:02d}" / "vocab_600.txt")),
            ref_dict,
        )
        vs1 = build_vocab_start_counts(
            vocab_sets.get((r, "vocab_1000")) or set(load_vocab_words(bundle_dir / f"run_{r:02d}" / "vocab_1000.txt")),
            ref_dict,
        )
        for p in BAR_ORDER:
            d600 = json.loads((rec_dir / f"vocab_600__{p}.json").read_text(encoding="utf-8"))
            d1000 = json.loads((rec_dir / f"vocab_1000__{p}.json").read_text(encoding="utf-8"))
            r6 = [int(rd["total_chain_rows"]) for rd in d600["rounds"]]
            r1 = [int(rd["total_chain_rows"]) for rd in d1000["rounds"]]
            v600_rows_all[p].extend(r6)
            v1000_rows_all[p].extend(r1)
            pooled_rows_all[p].extend(r6)
            pooled_rows_all[p].extend(r1)
            if p == "ours":
                vr6, _ = extract_valid_rows_no_early_blind(d600, vs6)
                vr1, _ = extract_valid_rows_no_early_blind(d1000, vs1)
                v600_ours_valid.extend(vr6)
                v1000_ours_valid.extend(vr1)
                v600_ours_first5_valid.extend(vr6[:5])
                v600_ours_last5_valid.extend(vr6[-5:])
                v1000_ours_first5_valid.extend(vr1[:5])
                v1000_ours_last5_valid.extend(vr1[-5:])
            elif p == "prob_weighted":
                vp6, _ = extract_valid_rows_no_early_blind(d600, vs6)
                vp1, _ = extract_valid_rows_no_early_blind(d1000, vs1)
                v600_pw_valid.extend(vp6)
                v1000_pw_valid.extend(vp1)
        nm = int(s["react_ms"]["total_moves"])
        all_react_avg_weighted_sum += float(s["react_ms"]["avg"]) * nm
        all_moves_total += nm
        all_react_p95_list.append(float(s["react_ms"]["p95"]))

    if not summaries:
        return

    # 汇总 CSV
    overview_csv = bundle_dir / "all_20_runs_overview.csv"
    headers = [
        "遍次",
        "600词种子",
        "1000词种子",
        "600词_本程序_均值",
        "600词_本程序_有效局均轮",
        "600词_本程序_中位数",
        "600词_本程序_最大轮数",
        "600词_本程序_前5有效局均轮",
        "600词_本程序_后5有效局均轮",
        "600词_排除开局盲区局数",
        "600词_本程序_前10局均轮",
        "600词_本程序_后15局均轮",
        "600词_本程序_后10局均轮",
        "600词_普通B_均值",
        "600词_普通A_均值",
        "600词_普通A_有效局均轮",
        "600词_普通A_排除开局盲区局数",
        "600词_超500轮局数",
        "1000词_本程序_均值",
        "1000词_本程序_有效局均轮",
        "1000词_本程序_中位数",
        "1000词_本程序_最大轮数",
        "1000词_本程序_最大玩家步数",
        "1000词_本程序_前5有效局均轮",
        "1000词_本程序_后5有效局均轮",
        "1000词_排除开局盲区局数",
        "1000词_本程序_前10局均轮",
        "1000词_本程序_后15局均轮",
        "1000词_本程序_后10局均轮",
        "1000词_普通B_均值",
        "1000词_普通A_均值",
        "1000词_普通A_有效局均轮",
        "1000词_普通A_排除开局盲区局数",
        "1000词_超1000轮(500步)局数",
        "汇总100局_本程序_均值",
        "汇总_本程序_有效局均轮",
        "汇总100局_普通B_均值",
        "汇总100局_普通A_均值",
        "汇总_普通A_有效局均轮",
        "倍率_本程序vs普通A",
        "倍率_本程序vs普通B",
        "600词双图",
        "1000词双图",
        "平均反应耗时ms",
        "P95反应耗时ms",
        "校验通过",
    ]
    with open(overview_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for s in summaries:
            v6 = s["vocab_600"]
            v1 = s["vocab_1000"]
            pl = s["pooled_100"]
            vpl = s["valid_pooled"]
            rt = s["ratios"]
            w.writerow([
                s["run_name"],
                s["vocab_600_seed"],
                s["vocab_1000_seed"],
                v6["ours"]["mean_rows"],
                v6["ours"]["valid_mean_rows"],
                v6["ours"]["median_rows"],
                v6["ours"]["max_rows"],
                v6["ours"]["valid_first5_mean_rows"],
                v6["ours"]["valid_last5_mean_rows"],
                v6["ours"]["early_blind_excluded_count"],
                v6["ours"]["early10_mean_rows"],
                v6["ours"]["last15_mean_rows"],
                v6["ours"]["last10_mean_rows"],
                v6["prob_greedy"]["mean_rows"],
                v6["prob_weighted"]["mean_rows"],
                v6["prob_weighted"]["valid_mean_rows"],
                v6["prob_weighted"]["early_blind_excluded_count"],
                sum(v6[p]["count_rows_gt_500"] for p in BAR_ORDER),
                v1["ours"]["mean_rows"],
                v1["ours"]["valid_mean_rows"],
                v1["ours"]["median_rows"],
                v1["ours"]["max_rows"],
                v1["ours"]["max_player_moves"],
                v1["ours"]["valid_first5_mean_rows"],
                v1["ours"]["valid_last5_mean_rows"],
                v1["ours"]["early_blind_excluded_count"],
                v1["ours"]["early10_mean_rows"],
                v1["ours"]["last15_mean_rows"],
                v1["ours"]["last10_mean_rows"],
                v1["prob_greedy"]["mean_rows"],
                v1["prob_weighted"]["mean_rows"],
                v1["prob_weighted"]["valid_mean_rows"],
                v1["prob_weighted"]["early_blind_excluded_count"],
                sum(v1[p]["count_rows_gt_1000"] for p in BAR_ORDER),
                pl["ours"]["mean_rows"],
                vpl["ours_mean_rows"],
                pl["prob_greedy"]["mean_rows"],
                pl["prob_weighted"]["mean_rows"],
                vpl["prob_weighted_mean_rows"],
                rt["pooled_ours_vs_A"],
                rt["pooled_ours_vs_B"],
                "是" if s["line_600_exceeds_500"] else "否",
                "是" if s["line_1000_exceeds_1000"] else "否",
                s["react_ms"]["avg"],
                s["react_ms"]["p95"],
                "是" if s["invariants_ok"] else "否",
            ])

        # 总汇总行
        n_runs = len(summaries)
        g_v6_ours = statistics.mean(v600_rows_all["ours"])
        g_v6_pg = statistics.mean(v600_rows_all["prob_greedy"])
        g_v6_pw = statistics.mean(v600_rows_all["prob_weighted"])
        g_v1_ours = statistics.mean(v1000_rows_all["ours"])
        g_v1_pg = statistics.mean(v1000_rows_all["prob_greedy"])
        g_v1_pw = statistics.mean(v1000_rows_all["prob_weighted"])
        g_pl_ours = statistics.mean(pooled_rows_all["ours"])
        g_pl_pg = statistics.mean(pooled_rows_all["prob_greedy"])
        g_pl_pw = statistics.mean(pooled_rows_all["prob_weighted"])

        row_label = f"{n_runs}遍汇总"
        w.writerow([
            row_label,
            "-",
            "-",
            round(g_v6_ours, 2),
            round(statistics.mean(v600_ours_valid), 2),
            round(statistics.median(v600_rows_all["ours"]), 2),
            max(v600_rows_all["ours"]),
            round(statistics.mean(v600_ours_first5_valid), 2),
            round(statistics.mean(v600_ours_last5_valid), 2),
            sum(s["vocab_600"]["ours"]["early_blind_excluded_count"] for s in summaries),
            round(statistics.mean(s["vocab_600"]["ours"]["early10_mean_rows"] for s in summaries), 2),
            round(statistics.mean(s["vocab_600"]["ours"]["last15_mean_rows"] for s in summaries), 2),
            round(statistics.mean(s["vocab_600"]["ours"]["last10_mean_rows"] for s in summaries), 2),
            round(g_v6_pg, 2),
            round(g_v6_pw, 2),
            round(statistics.mean(v600_pw_valid), 2),
            sum(s["vocab_600"]["prob_weighted"]["early_blind_excluded_count"] for s in summaries),
            sum(s["vocab_600"][p]["count_rows_gt_500"] for s in summaries for p in BAR_ORDER),
            round(g_v1_ours, 2),
            round(statistics.mean(v1000_ours_valid), 2),
            round(statistics.median(v1000_rows_all["ours"]), 2),
            max(v1000_rows_all["ours"]),
            max(s["vocab_1000"]["ours"]["max_player_moves"] for s in summaries),
            round(statistics.mean(v1000_ours_first5_valid), 2),
            round(statistics.mean(v1000_ours_last5_valid), 2),
            sum(s["vocab_1000"]["ours"]["early_blind_excluded_count"] for s in summaries),
            round(statistics.mean(s["vocab_1000"]["ours"]["early10_mean_rows"] for s in summaries), 2),
            round(statistics.mean(s["vocab_1000"]["ours"]["last15_mean_rows"] for s in summaries), 2),
            round(statistics.mean(s["vocab_1000"]["ours"]["last10_mean_rows"] for s in summaries), 2),
            round(g_v1_pg, 2),
            round(g_v1_pw, 2),
            round(statistics.mean(v1000_pw_valid), 2),
            sum(s["vocab_1000"]["prob_weighted"]["early_blind_excluded_count"] for s in summaries),
            sum(s["vocab_1000"][p]["count_rows_gt_1000"] for s in summaries for p in BAR_ORDER),
            round(g_pl_ours, 2),
            round(statistics.mean(v600_ours_valid + v1000_ours_valid), 2),
            round(g_pl_pg, 2),
            round(g_pl_pw, 2),
            round(statistics.mean(v600_pw_valid + v1000_pw_valid), 2),
            _safe_ratio(g_pl_ours, g_pl_pw),
            _safe_ratio(g_pl_ours, g_pl_pg),
            f"{sum(1 for s in summaries if s['line_600_exceeds_500'])}/{n_runs}",
            f"{sum(1 for s in summaries if s['line_1000_exceeds_1000'])}/{n_runs}",
            round(all_react_avg_weighted_sum / all_moves_total, 2) if all_moves_total else 0.0,
            round(statistics.mean(all_react_p95_list), 2) if all_react_p95_list else 0.0,
            "是" if all(s["invariants_ok"] for s in summaries) else "否",
        ])

    # 总汇总双柱图（口径 1）
    n_runs = len(summaries)
    left_means = {
        "prob_weighted_valid": statistics.mean(v600_pw_valid + v1000_pw_valid),
        "ours_first5_valid": statistics.mean(v600_ours_first5_valid + v1000_ours_first5_valid),
        "ours_valid": statistics.mean(v600_ours_valid + v1000_ours_valid),
        "ours_last5_valid": statistics.mean(v600_ours_last5_valid + v1000_ours_last5_valid),
    }
    right_means = {
        "prob_weighted_valid": statistics.mean(v1000_pw_valid),
        "ours_first5_valid": statistics.mean(v1000_ours_first5_valid),
        "ours_valid": statistics.mean(v1000_ours_valid),
        "ours_last5_valid": statistics.mean(v1000_ours_last5_valid),
    }
    plot_slide10_pair_chart(
        left_means,
        right_means,
        f"{n_runs} 遍两套词库汇总有效局平均",
        f"{n_runs} 遍 1,000 词场景有效局平均",
        bundle_dir / "caliber1_all20_summary.png",
    )
    print(f"[总表] 已更新 {overview_csv.name} 与 caliber1_all20_summary.png（涵盖 {n_runs} 遍）", flush=True)


def main() -> int:
    ap_cli = argparse.ArgumentParser(description="执行 20 遍真实无头 Chrome 批量接龙基准测试与出图")
    ap_cli.add_argument("--runs", default="1-20", help="要运行的遍次，如 1、1-20、2-20（默认 1-20）")
    ap_cli.add_argument("--workers", type=int, default=4, help="并发无头 Chrome 数量（默认 4）")
    ap_cli.add_argument("--render-only", action="store_true", help="跳过浏览器运行，仅重绘汇总与图表")
    ap_cli.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="输出根目录")
    args = ap_cli.parse_args()

    selected_runs = parse_runs_spec(args.runs)
    out_dir = Path(args.out_dir).resolve()
    bundle_dir = out_dir / "cyjl_20runs_bundle"
    logs_dir = out_dir / "logs"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    for prog, hp in PROGRAMS.items():
        if not hp.exists():
            raise FileNotFoundError(f"缺少目标网页文件 ({prog}): {hp}")

    T.setup_matplotlib(plt)
    ref_dict = ap.ReferenceDict.from_idioms_json(IDIOMS_JSON)
    bundle_counts = load_bundle_word_counts(PROGRAMS["ours"])
    dup_cnt = sum(1 for c in bundle_counts.values() if c > 1)
    vocab_sets = ensure_and_validate_vocabs(bundle_dir, selected_runs, ref_dict)
    print(
        f"[词库校验] 已准备并校验遍次 {selected_runs[0]}..{selected_runs[-1]}（共 {len(selected_runs)} 遍，"
        f"参考词典 {len(ref_dict.entries)} 条，网页词包同文双 ID 词 {dup_cnt} 条）",
        flush=True,
    )

    if args.render_only:
        for r in selected_runs:
            render_run_outputs(bundle_dir, r, vocab_sets, ref_dict, bundle_counts)
        write_overview_and_grand_chart(bundle_dir, vocab_sets, ref_dict)
        return 0

    # 构建所有任务并检查可断点续跑的已完成任务
    pending_jobs: List[BatchJob] = []
    remaining_per_run: Dict[int, int] = {r: 0 for r in selected_runs}
    resumed_count = 0

    for r in selected_runs:
        rdir = bundle_dir / f"run_{r:02d}"
        rec_dir = rdir / "records"
        for vtag, prog in JOB_ORDER:
            short_v = "600" if vtag == "vocab_600" else "1k"
            account = f"r{r:02d}_{short_v}_{PROG_SHORT[prog]}"
            assert len(account) <= 20, f"账号超长: {account}"
            seed = 202600 + r * 10 + (0 if vtag == "vocab_600" else 1)
            out_json = rec_dir / f"{vtag}__{prog}.json"
            log_path = logs_dir / f"run_{r:02d}__{vtag}__{prog}.log"
            job = BatchJob(
                run_idx=r,
                vocab_tag=vtag,
                vocab_path=rdir / f"{vtag}.txt",
                program=prog,
                html_path=PROGRAMS[prog],
                account=account,
                seed=seed,
                out_json=out_json,
                log_path=log_path,
            )
            if out_json.exists():
                ok, reason = validate_job_json(out_json, vocab_sets[(r, vtag)], ref_dict, bundle_counts)
                if ok:
                    resumed_count += 1
                    print(f"[续跑跳过] {job.key} 已完成并通过校验", flush=True)
                    continue
                print(f"[重跑] {job.key} 现有文件未通过校验 ({reason})，将重新运行", flush=True)
            pending_jobs.append(job)
            remaining_per_run[r] += 1

    # 对已在本次启动前就 6/6 完成的 run 直接补齐/刷新图和表
    for r in selected_runs:
        if remaining_per_run[r] == 0:
            render_run_outputs(bundle_dir, r, vocab_sets, ref_dict, bundle_counts)

    print(
        f"[调度] 待运行 {len(pending_jobs)} 个任务，断点跳过 {resumed_count} 个任务，并发 workers={args.workers}",
        flush=True,
    )

    t_all = time.perf_counter()
    if pending_jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {
                pool.submit(
                    run_single_job, job, vocab_sets[(job.run_idx, job.vocab_tag)], ref_dict, bundle_counts
                ): job
                for job in pending_jobs
            }
            for fut in concurrent.futures.as_completed(futs):
                job = futs[fut]
                fut.result()  # 若某任务重试后仍失败则抛出并终止
                remaining_per_run[job.run_idx] -= 1
                if remaining_per_run[job.run_idx] == 0:
                    render_run_outputs(bundle_dir, job.run_idx, vocab_sets, ref_dict, bundle_counts)

    write_overview_and_grand_chart(bundle_dir, vocab_sets, ref_dict)
    total_s = time.perf_counter() - t_all
    print(f"[全部完成] 遍次 {selected_runs[0]}..{selected_runs[-1]} | 新增运行 {len(pending_jobs)} 任务 | 总耗时 {total_s:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
