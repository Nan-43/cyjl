#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成课堂汇报 16:9 宽屏演示文稿（11 页正片 + 2 页答辩 Q&A 附录，含完整演讲者备注与 300 DPI 数据图表）。

数据来源（严格只读，零虚构）：
- report/steps/step3_presentation.md
- experiments/results/summary.json
- experiments/baseline_vm_check.json
- data/idioms.json

输出：
- report/cyjl_classroom_presentation.pptx
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "experiments" / "results" / "summary.json"
VM_CHECK_PATH = ROOT / "experiments" / "baseline_vm_check.json"
IDIOMS_PATH = ROOT / "data" / "idioms.json"
STEP3_PATH = ROOT / "report" / "steps" / "step3_presentation.md"
OUT_PPTX = ROOT / "report" / "cyjl_classroom_presentation.pptx"
CHART_DIR = Path("/tmp/cyjl_charts")

# Palette
HEX_BG = "#F7F4EE"
HEX_DARK = "#162A4A"
HEX_NAVY = "#1F3864"
HEX_BLUE = "#2F5597"       # ours
HEX_GREEN = "#1E7B5A"      # static_freq
HEX_AMBER = "#C56B19"      # prob_weighted / highlight
HEX_RED = "#B83B3B"        # prob_greedy / warning
HEX_CARD = "#FFFFFF"
HEX_BORDER = "#DFD8C8"
HEX_TEXT = "#23272F"
HEX_MUTED = "#6A655A"
HEX_SOFT_BLUE = "#EDF2FA"
HEX_SOFT_GREEN = "#EBF6F1"
HEX_SOFT_AMBER = "#FDF3E7"
HEX_SOFT_RED = "#FBECEC"

C_BG = RGBColor(0xF7, 0xF4, 0xEE)
C_DARK = RGBColor(0x16, 0x2A, 0x4A)
C_NAVY = RGBColor(0x1F, 0x38, 0x64)
C_BLUE = RGBColor(0x2F, 0x55, 0x97)
C_GREEN = RGBColor(0x1E, 0x7B, 0x5A)
C_AMBER = RGBColor(0xC5, 0x6B, 0x19)
C_RED = RGBColor(0xB8, 0x3B, 0x3B)
C_CARD = RGBColor(0xFF, 0xFF, 0xFF)
C_BORDER = RGBColor(0xDF, 0xD8, 0xC8)
C_TEXT = RGBColor(0x23, 0x27, 0x2F)
C_MUTED = RGBColor(0x6A, 0x65, 0x5A)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_SOFT_BLUE = RGBColor(0xED, 0xF2, 0xFA)
C_SOFT_GREEN = RGBColor(0xEB, 0xF6, 0xF1)
C_SOFT_AMBER = RGBColor(0xFD, 0xF3, 0xE7)
C_SOFT_RED = RGBColor(0xFB, 0xEC, 0xEC)

FONT_CN = "Noto Sans CJK SC"
FONT_MONO = "Noto Sans Mono CJK SC"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def setup_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "DejaVu Sans"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["savefig.dpi"] = 300
    plt.rcParams["figure.facecolor"] = HEX_CARD
    plt.rcParams["axes.facecolor"] = HEX_CARD


def parse_step3_notes() -> tuple[dict[int, tuple[int, str]], dict[int, str]]:
    """Parse spoken scripts (timing, text) and speaker notes from step3_presentation.md."""
    text = STEP3_PATH.read_text(encoding="utf-8")
    spoken: dict[int, tuple[int, str]] = {}
    for m in re.finditer(r"^- \*\*第 (\d+) 页（约 (\d+) 秒）\*\*：(.+)$", text, re.M):
        idx, sec, body = int(m.group(1)), int(m.group(2)), m.group(3).strip()
        spoken[idx] = (sec, body)
    # Apply Round 2 non-blocking polish cues cleanly in speaker notes without touching consensus md
    if 2 in spoken:
        s, b = spoken[2]
        spoken[2] = (s, b)
    if 10 in spoken:
        s, b = spoken[10]
        spoken[10] = (s, b.replace("如连续回应片段", "如机器人连续回应片段"))

    extra_notes: dict[int, str] = {}
    sec_blocks = re.split(r"^### 第 (\d+) 页｜", text, flags=re.M)
    for i in range(1, len(sec_blocks), 2):
        idx = int(sec_blocks[i])
        chunk = sec_blocks[i + 1]
        # Stop at next section divider
        chunk = chunk.split("\n---\n")[0]
        m = re.search(r"^- \*\*演讲者备注（投影不展示）\*\*：(.+)$", chunk, re.M)
        if m:
            extra_notes[idx] = m.group(1).strip()
    return spoken, extra_notes


# ---------------------------------------------------------------------------
# High-DPI Matplotlib Chart Generators
# ---------------------------------------------------------------------------

def make_chart_slide4_graph(out: Path) -> None:
    """Local directed syllable transition graph highlighting yi hub (1,358 idioms)."""
    fig, ax = plt.subplots(figsize=(6.2, 4.15))
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.12, 1.15)
    ax.axis("off")

    nodes = [
        ("yi", 0.0, 0.02, 0.30, HEX_NAVY, "yi\n1,358 条\n(最大首音)"),
        ("shi", -0.95, 0.52, 0.17, HEX_BLUE, "shi\n高频枢纽"),
        ("bu", -0.95, -0.46, 0.16, HEX_BLUE, "bu\n常用出口"),
        ("zhong", 0.0, 0.80, 0.15, HEX_GREEN, "zhong"),
        ("xin", 0.95, 0.48, 0.15, HEX_GREEN, "xin"),
        ("wu", 0.95, -0.44, 0.15, HEX_AMBER, "wu"),
        ("suan", -0.02, -0.78, 0.145, HEX_RED, "suan\n仅 4 条"),
    ]
    pos = {n[0]: (n[1], n[2], n[3]) for n in nodes}

    edges = [
        ("shi", "yi", "一心/适意", 2.2),
        ("bu", "yi", "不一", 2.0),
        ("zhong", "yi", "中意", 1.7),
        ("yi", "xin", "一意孤行→", 2.1),
        ("yi", "wu", "一无所有", 1.9),
        ("yi", "suan", "窄出口", 1.5),
        ("zhong", "xin", "", 1.3),
        ("shi", "zhong", "", 1.2),
        ("bu", "wu", "", 1.2),
        ("suan", "bu", "", 1.1),
    ]
    for u, v, _, lw in edges:
        x1, y1, r1 = pos[u]
        x2, y2, r2 = pos[v]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        sx, sy = x1 + dx * (r1 + 0.03) / dist, y1 + dy * (r1 + 0.03) / dist
        ex, ey = x2 - dx * (r2 + 0.03) / dist, y2 - dy * (r2 + 0.03) / dist
        color = HEX_RED if v == "suan" else "#8A99B3"
        arr = FancyArrowPatch(
            (sx, sy), (ex, ey),
            arrowstyle="-|>", mutation_scale=13,
            linewidth=lw, color=color,
            connectionstyle="arc3,rad=0.10", zorder=2,
        )
        ax.add_patch(arr)

    # Self-loop on yi: 一心一意 yi1 -> yi4
    loop = FancyArrowPatch(
        (0.16, 0.28), (0.28, -0.06),
        arrowstyle="-|>", mutation_scale=13,
        linewidth=2.2, color=HEX_AMBER,
        connectionstyle="arc3,rad=-1.75", zorder=2,
    )
    ax.add_patch(loop)
    ax.text(0.69, 0.08, "自环示例\n一心一意\n2769→2772", fontsize=7.8, color=HEX_AMBER,
            ha="center", va="center", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.22", facecolor=HEX_SOFT_AMBER, edgecolor=HEX_AMBER, lw=0.8))

    for key, x, y, r, col, label in nodes:
        circ = plt.Circle((x, y), r, facecolor=col, edgecolor="#FFFFFF", linewidth=2.0, zorder=3)
        ax.add_patch(circ)
        fsize = 9.0 if key == "yi" else 7.8
        ax.text(x, y, label, color="#FFFFFF", fontsize=fsize, ha="center", va="center",
                fontweight="bold", zorder=4)

    ax.set_title("去声调音节有向转移图（局部示意）", fontsize=11.5, fontweight="bold", color=HEX_NAVY, pad=6)
    ax.text(0, -1.07, "全库：391 音节节点（386 有效首音 / 5 死胡同）· 17,475 条唯一有向边 · 平均分支度 45.27",
            ha="center", va="center", fontsize=8.3, color=HEX_MUTED)
    fig.tight_layout(pad=0.4)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide5_levels(idioms: list[dict], out: Path) -> None:
    """0-9 level idiom distribution bar chart directly from data/idioms.json."""
    cnt = Counter(x["level"] for x in idioms)
    levels = list(range(10))
    vals = [cnt[lv] for lv in levels]
    colors = [HEX_RED if lv == 0 else (HEX_AMBER if lv in (1, 2) else HEX_BLUE) for lv in levels]

    fig, ax = plt.subplots(figsize=(6.45, 4.1))
    bars = ax.bar([str(lv) for lv in levels], vals, color=colors, width=0.68, edgecolor="#FFFFFF", linewidth=0.8)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.set_xlabel("综合熟悉度等级（0=生僻档，1–2=次常用，3–9=常用库）", fontsize=9.5, color=HEX_TEXT, labelpad=6)
    ax.set_ylabel("成语条数（共 30,870 条）", fontsize=9.5, color=HEX_TEXT)
    ax.set_title("0–9 级成语数量分布（data/idioms.json 实测）", fontsize=11.5, fontweight="bold", color=HEX_NAVY, pad=10)
    ax.grid(axis="y", linestyle="--", alpha=0.35, color="#B8B0A0")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#C5BEB0")
    ax.spines["bottom"].set_color("#C5BEB0")

    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 320, f"{v:,}",
                ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=HEX_TEXT)

    # Shaded bracket annotation for level >= 3
    ax.axvspan(2.55, 9.48, color=HEX_SOFT_BLUE, alpha=0.55, zorder=0)
    common_total = sum(cnt[lv] for lv in range(3, 10))
    ax.text(6.0, 17800, f"常用库 level ≥ 3\n合计 {common_total:,} 条\n（占 23.49%）",
            ha="center", va="center", fontsize=9.2, fontweight="bold", color=HEX_NAVY,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFFFF", edgecolor=HEX_BLUE, lw=1.0))

    legend_handles = [
        mpatches.Patch(color=HEX_RED, label="0 级（23,073 条，含 CCL 实测 0 分 2 条）"),
        mpatches.Patch(color=HEX_AMBER, label="1–2 级（547 条）"),
        mpatches.Patch(color=HEX_BLUE, label="3–9 级常用库（7,250 条）"),
    ]
    ax.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.55, 0.99),
              frameon=True, facecolor="#FFFFFF", edgecolor=HEX_BORDER, fontsize=7.7)

    fig.tight_layout(pad=0.45)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide6_smoothing(out: Path) -> None:
    """Small-sample playerFit smoothing vs raw empirical win-rate."""
    n = np.arange(1, 13)
    # Scenario: k consecutive successes (bad=0) or k consecutive failures (ok=0)
    raw_ok = np.ones_like(n, dtype=float)
    raw_bad = np.zeros_like(n, dtype=float)
    lap_ok = (n + 1) / (n + 2)
    lap_bad = 1.0 / (n + 2)
    fit_ok = 2 * lap_ok - 1 + 0.35 * np.minimum(1.0, n / 2.0)
    fit_bad = 2 * lap_bad - 1  # ok=0 -> bonus=0

    fig, ax = plt.subplots(figsize=(6.2, 3.25))
    ax.plot(n, 2 * raw_ok - 1, "--", color="#A8B0BC", linewidth=1.4, label="无平滑（连续成功 → 恒 +1.0）")
    ax.plot(n, 2 * raw_bad - 1, ":", color="#C49A9A", linewidth=1.5, label="无平滑（连续失败 → 恒 -1.0）")
    ax.plot(n, fit_ok, "-o", color=HEX_BLUE, linewidth=2.3, markersize=5, label="playerFit（连续成功，含置信加分）")
    ax.plot(n, fit_bad, "-s", color=HEX_RED, linewidth=2.3, markersize=5, label="playerFit（连续失败，ok=0）")

    ax.axhline(1.35, color=HEX_BLUE, linestyle="-.", linewidth=0.9, alpha=0.55)
    ax.axhline(-1.0, color=HEX_RED, linestyle="-.", linewidth=0.9, alpha=0.55)
    ax.axhline(0.0, color="#8A8272", linestyle="-", linewidth=0.8, alpha=0.6)
    ax.text(12.15, 1.35, "上确界 +1.35\n（不可达）", fontsize=7.6, color=HEX_BLUE, va="center")
    ax.text(12.15, -1.0, "下确界 -1.0\n（不可达）", fontsize=7.6, color=HEX_RED, va="center")

    ax.set_xlim(0.7, 13.8)
    ax.set_ylim(-1.22, 1.56)
    ax.set_xticks(n)
    ax.set_xlabel("同一音节累计观测次数（ok 或 bad）", fontsize=9.3, color=HEX_TEXT)
    ax.set_ylabel("评分映射值", fontsize=9.3, color=HEX_TEXT)
    ax.set_title("拉普拉斯平滑抑止小样本极端跳变（playerFit）", fontsize=11.0, fontweight="bold", color=HEX_NAVY, pad=8)
    ax.grid(True, linestyle="--", alpha=0.32, color="#B8B0A0")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#C5BEB0")
    ax.spines["bottom"].set_color("#C5BEB0")
    ax.legend(loc="center right", bbox_to_anchor=(0.86, 0.42), fontsize=7.6,
              frameon=True, facecolor="#FFFFFF", edgecolor=HEX_BORDER)

    fig.tight_layout(pad=0.45)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide7_schedule(out: Path) -> None:
    """Two-panel chart: ramp/press curve (onset=35/45/65) + core 5 scoreStudy weights."""
    rounds = np.linspace(0, 110, 221)
    ramp = 1.0 / (1.0 + rounds / 40.0)
    press_35 = np.minimum(0.5, np.maximum(0.0, (rounds - 35.0) / 50.0))
    press_45 = np.minimum(0.5, np.maximum(0.0, (rounds - 45.0) / 50.0))
    press_65 = np.minimum(0.5, np.maximum(0.0, (rounds - 65.0) / 50.0))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.85, 3.85), gridspec_kw={"width_ratios": [1.35, 1.0]})

    ax1.plot(rounds, ramp, color=HEX_BLUE, linewidth=2.4, label="ramp = 1/(1+r/40)")
    ax1.plot(rounds, press_35, color=HEX_RED, linestyle="--", linewidth=1.8, label="press (新手 onset=35)")
    ax1.plot(rounds, press_45, color=HEX_AMBER, linestyle="-", linewidth=2.0, label="press (冷启动 onset=45)")
    ax1.plot(rounds, press_65, color=HEX_GREEN, linestyle=":", linewidth=2.0, label="press (老手 onset=65)")
    ax1.axhline(0.5, color="#8A8272", linestyle="-.", linewidth=0.9, alpha=0.6)
    ax1.text(4, 0.525, "press 封顶 0.5", fontsize=7.6, color=HEX_MUTED)
    ax1.set_xlim(0, 110)
    ax1.set_ylim(-0.04, 1.08)
    ax1.set_xlabel("局内轮次 G.rounds", fontsize=9.0, color=HEX_TEXT)
    ax1.set_ylabel("调节系数", fontsize=9.0, color=HEX_TEXT)
    ax1.set_title("两段探索-利用调度曲线", fontsize=10.5, fontweight="bold", color=HEX_NAVY, pad=8)
    ax1.grid(True, linestyle="--", alpha=0.3, color="#B8B0A0")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper right", fontsize=7.1, frameon=True, facecolor="#FFFFFF", edgecolor=HEX_BORDER)

    labels = ["seen\n(间隔待复习)", "playerFit\n(成功率平滑)", "knows\n(已会储备)", "easyOut\n(好接度)", "commonOut\n(常用出口)", "commonness\n(自身常用度)"]
    # Cold-start sb=0, ramp=1, press=0 -> effective leading weights
    weights = [0.75, 1.10, 1.70, 1.60, 2.20, 2.60]
    w_colors = [HEX_GREEN, HEX_GREEN, HEX_BLUE, HEX_NAVY, HEX_BLUE, HEX_NAVY]
    y = np.arange(len(labels))
    bars = ax2.barh(y, weights, color=w_colors, height=0.62, edgecolor="#FFFFFF")
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=7.6, color=HEX_TEXT)
    ax2.set_xlim(0, 3.25)
    ax2.set_xlabel("冷启动基础权重（sb=0, ramp=1）", fontsize=8.3, color=HEX_TEXT)
    ax2.set_title("scoreStudy 核心项权重", fontsize=10.5, fontweight="bold", color=HEX_NAVY, pad=8)
    ax2.grid(axis="x", linestyle="--", alpha=0.3, color="#B8B0A0")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    for b, w in zip(bars, weights):
        ax2.text(w + 0.06, b.get_y() + b.get_height() / 2, f"{w:.2f}", va="center", fontsize=7.8,
                 fontweight="bold", color=HEX_TEXT)

    fig.tight_layout(pad=0.65)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide8_latency(summary: dict, out: Path) -> None:
    """Horizontal quantile bar chart for auto_player.py react_ms vs 500 ms threshold."""
    perf = summary["overall_auto_player_perf"]
    labels = ["最小值\nmin", "中位数\nmedian", "平均值\navg", "95 分位\np95", "99 分位\np99", "全局最大\nmax"]
    vals = [
        perf["min_react_ms"],
        perf["median_react_ms"],
        perf["avg_react_ms"],
        perf["p95_react_ms"],
        perf["p99_react_ms"],
        perf["max_react_ms"],
    ]
    colors = [HEX_GREEN, HEX_BLUE, HEX_BLUE, HEX_BLUE, HEX_AMBER, HEX_AMBER]

    fig, ax = plt.subplots(figsize=(6.8, 2.05))
    y = np.arange(len(labels))
    bars = ax.barh(y, vals, color=colors, height=0.62, edgecolor="#FFFFFF")
    ax.axvline(500.0, color=HEX_RED, linestyle="--", linewidth=2.0)
    ax.text(500.0, len(labels) - 0.3, " 500 ms\n 需求上限", color=HEX_RED, fontsize=8.0,
            fontweight="bold", va="top", ha="left")
    ax.set_xlim(0, 585)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.0, color=HEX_TEXT)
    ax.set_xlabel("脚本单手操作开销 react_ms（ms）— 不含主动等待、局间延迟与网页 220 ms botTimer", fontsize=8.2, color=HEX_MUTED)
    ax.set_title(f"全量 {perf['total_moves']:,} 手延迟分位分布（100.0% 低于 500 ms）", fontsize=10.2,
                 fontweight="bold", color=HEX_NAVY, pad=6)
    ax.grid(axis="x", linestyle="--", alpha=0.32, color="#B8B0A0")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for b, v in zip(bars, vals):
        ax.text(v + 7, b.get_y() + b.get_height() / 2, f"{v:.2f} ms", va="center",
                fontsize=7.9, fontweight="bold", color=HEX_TEXT)

    fig.tight_layout(pad=0.35)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide9_results(summary: dict, out: Path) -> None:
    """3-panel side-by-side results figure: Pooled 35, vocab_1000_s42, and Ablation waterfall."""
    pooled = summary["pooled_across_all_datasets"]
    d1k = summary["datasets"]["vocab_1000_s42"]
    abl = pooled["ablation_from_prob_weighted"]["total_chain_rows"]
    sf_pw_p = pooled["static_freq_vs_prob_weighted"]["total_chain_rows"]["welch_p"]

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(12.2, 3.85), gridspec_kw={"width_ratios": [1.0, 1.05, 1.12]})

    # Panel A: Pooled 35 rounds
    names_a = ["加权 A\npw", "消融\nsf", "贪心 B\npg", "本程序\nours"]
    vals_a = [
        pooled["programs"]["prob_weighted"]["total_chain_rows"]["mean"],
        pooled["programs"]["static_freq"]["total_chain_rows"]["mean"],
        pooled["programs"]["prob_greedy"]["total_chain_rows"]["mean"],
        pooled["programs"]["ours"]["total_chain_rows"]["mean"],
    ]
    cols_a = [HEX_AMBER, HEX_GREEN, HEX_RED, HEX_BLUE]
    bars_a = ax1.bar(names_a, vals_a, color=cols_a, width=0.58, edgecolor="#FFFFFF")
    ax1.set_ylim(0, 144)
    ax1.set_ylabel("双方总接龙均值（条）", fontsize=9.0, color=HEX_TEXT)
    ax1.set_title("A. 合并 35 局（汇总参考）", fontsize=10.8, fontweight="bold", color=HEX_NAVY, pad=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.32, color="#B8B0A0")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    for b, v in zip(bars_a, vals_a):
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.4, f"{v:.2f}", ha="center", va="bottom",
                 fontsize=8.6, fontweight="bold", color=HEX_TEXT)
    c_pw = pooled["comparisons"]["ours_vs_prob_weighted"]["total_chain_rows"]
    c_sf = pooled["comparisons"]["ours_vs_static_freq"]["total_chain_rows"]
    ax1.text(1.45, 129, f"ours vs pw: {c_pw['ratio']:.2f}× (3重 p_holm={c_pw['welch_p_holm_3']:.4f})\n"
                        f"ours vs sf: {c_sf['ratio']:.2f}× (3重 p_holm={c_sf['welch_p_holm_3']:.4f})",
             ha="center", va="center", fontsize=7.0, color=HEX_NAVY,
             bbox=dict(boxstyle="round,pad=0.28", facecolor=HEX_SOFT_BLUE, edgecolor=HEX_BLUE, lw=0.8))

    # Panel B: vocab_1000_s42
    vals_b = [
        d1k["programs"]["prob_weighted"]["total_chain_rows"]["mean"],
        d1k["programs"]["static_freq"]["total_chain_rows"]["mean"],
        d1k["programs"]["prob_greedy"]["total_chain_rows"]["mean"],
        d1k["programs"]["ours"]["total_chain_rows"]["mean"],
    ]
    bars_b = ax2.bar(names_a, vals_b, color=cols_a, width=0.58, edgecolor="#FFFFFF")
    ax2.set_ylim(0, 290)
    ax2.set_title("B. 1,000 词库（vocab_1000_s42）", fontsize=10.8, fontweight="bold", color=HEX_NAVY, pad=8)
    ax2.grid(axis="y", linestyle="--", alpha=0.32, color="#B8B0A0")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    for b, v in zip(bars_b, vals_b):
        ax2.text(b.get_x() + b.get_width() / 2, v + 4.8, f"{v:.1f}", ha="center", va="bottom",
                 fontsize=8.6, fontweight="bold", color=HEX_TEXT)
    k_pw = d1k["comparisons"]["ours_vs_prob_weighted"]["total_chain_rows"]
    k_sf = d1k["comparisons"]["ours_vs_static_freq"]["total_chain_rows"]
    k_pg = d1k["comparisons"]["ours_vs_prob_greedy"]["total_chain_rows"]
    ax2.text(1.45, 259, f"vs pw: {k_pw['ratio']:.2f}× (9重 {k_pw['welch_p_holm_9']:.4f})  "
                        f"vs sf: {k_sf['ratio']:.2f}× (9重 {k_sf['welch_p_holm_9']:.4f})\n"
                        f"vs pg: {k_pg['ratio']:.2f}× (未校正 {k_pg['welch_p']:.4f} / 9重 {k_pg['welch_p_holm_9']:.4f} 边缘)",
             ha="center", va="center", fontsize=6.8, color=HEX_NAVY,
             bbox=dict(boxstyle="round,pad=0.28", facecolor=HEX_SOFT_BLUE, edgecolor=HEX_BLUE, lw=0.8))

    # Panel C: Ablation waterfall
    wf_labels = ["普通 A\npw", "静态分级\n增量", "在线画像 PF\n增量", "本程序\nours"]
    bottoms = [0.0, abl["base_mean"], abl["static_freq_mean"], 0.0]
    heights = [abl["base_mean"], abl["static_freq_gain"], abl["online_learning_gain"], abl["ours_mean"]]
    wf_cols = [HEX_AMBER, HEX_GREEN, HEX_BLUE, HEX_NAVY]
    bars_c = ax3.bar(wf_labels, heights, bottom=bottoms, color=wf_cols, width=0.58, edgecolor="#FFFFFF")
    ax3.plot([0.29, 0.71], [abl["base_mean"], abl["base_mean"]], color="#999", lw=1.0, ls=":")
    ax3.plot([1.29, 1.71], [abl["static_freq_mean"], abl["static_freq_mean"]], color="#999", lw=1.0, ls=":")
    ax3.plot([2.29, 2.71], [abl["ours_mean"], abl["ours_mean"]], color="#999", lw=1.0, ls=":")
    ax3.set_ylim(0, 152)
    ax3.set_title("C. 合并消融点估计瀑布图（总差 +58.06）", fontsize=10.8, fontweight="bold", color=HEX_NAVY, pad=8)
    ax3.grid(axis="y", linestyle="--", alpha=0.32, color="#B8B0A0")
    ax3.set_axisbelow(True)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)
    ax3.text(0, abl["base_mean"] + 2.5, f"{abl['base_mean']:.2f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax3.text(1, abl["static_freq_mean"] + 2.5, f"+{abl['static_freq_gain']:.2f}\n({abl['static_share_pct']:.2f}%)",
             ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=HEX_GREEN)
    ax3.text(2, abl["ours_mean"] + 2.5, f"+{abl['online_learning_gain']:.2f}\n({abl['learning_share_pct']:.2f}%)",
             ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=HEX_BLUE)
    ax3.text(3, abl["ours_mean"] + 2.5, f"{abl['ours_mean']:.2f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=HEX_NAVY)
    ax3.text(1.45, 137.5, f"注：静态分级合并差异不显著 (p={sf_pw_p:.4f})；\n分解主要由 1,000 词大库驱动（点估计）",
             ha="center", va="center", fontsize=6.8, color=HEX_MUTED,
             bbox=dict(boxstyle="round,pad=0.25", facecolor=HEX_SOFT_GREEN, edgecolor=HEX_GREEN, lw=0.7))

    fig.tight_layout(pad=0.7, w_pad=1.6)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


def make_chart_slide10_quality(summary: dict, out: Path) -> None:
    """Scatter-bubble chart: common% vs tail entropy bits, bubble size = mean chain rows."""
    progs = summary["pooled_across_all_datasets"]["programs"]
    specs = [
        ("ours", "本程序 ours\n(yi 17.95%)", HEX_BLUE, (-38, -28), "right"),
        ("static_freq", "消融 static_freq\n(yi 11.65%)", HEX_GREEN, (-34, -20), "right"),
        ("prob_weighted", "加权 A prob_weighted\n(yi 12.56%)", HEX_AMBER, (14, -10), "left"),
        ("prob_greedy", "贪心 B prob_greedy\n(yi 80.65% · 94% 掏空)", HEX_RED, (14, 16), "left"),
    ]

    fig, ax = plt.subplots(figsize=(6.35, 4.15))
    # Shade ideal top-right zone & degeneration bottom-left zone
    ax.axvspan(80, 108, ymin=0.58, ymax=1.0, color=HEX_SOFT_BLUE, alpha=0.55, zorder=0)
    ax.text(94, 6.45, "理想区间：高常用 + 高多样", fontsize=8.0, color=HEX_NAVY, ha="center", fontweight="bold")
    ax.axvspan(10, 42, ymin=0.0, ymax=0.35, color=HEX_SOFT_RED, alpha=0.55, zorder=0)
    ax.text(26, 0.35, "退化区：生僻 + 复读", fontsize=8.0, color=HEX_RED, ha="center", fontweight="bold")

    for key, label, col, offset, ha in specs:
        p = progs[key]
        x = p["bot_common_level_ge3_pct"]
        y = p["bot_end_syl_entropy_bits"]
        size = p["total_chain_rows"]["mean"] * 12.0
        ax.scatter([x], [y], s=size, color=col, alpha=0.82, edgecolor="#FFFFFF", linewidth=2.0, zorder=4)
        ax.annotate(
            f"{label}\n{x:.2f}% · {y:.2f} bits\n均 {p['total_chain_rows']['mean']:.1f} 条",
            xy=(x, y), xytext=offset, textcoords="offset points",
            fontsize=7.6, fontweight="bold", color=col if key != "prob_weighted" else "#9E530F",
            ha=ha, va="center",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#FFFFFF", edgecolor=col, lw=0.85, alpha=0.95),
            arrowprops=dict(arrowstyle="-", color=col, lw=0.9),
            zorder=5,
        )

    ax.set_xlim(10, 108)
    ax.set_ylim(0.0, 6.8)
    ax.set_xlabel("机器人出词常用库占比（level ≥ 3，%）", fontsize=9.3, color=HEX_TEXT)
    ax.set_ylabel("机器人出词尾音香农熵（bits）", fontsize=9.3, color=HEX_TEXT)
    ax.set_title("常用性 vs 多样性气泡图（气泡面积 = 合并接龙均值）", fontsize=10.8, fontweight="bold", color=HEX_NAVY, pad=8)
    ax.grid(True, linestyle="--", alpha=0.32, color="#B8B0A0")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout(pad=0.45)
    fig.savefig(out, bbox_inches="tight", facecolor=HEX_CARD)
    plt.close(fig)


# ---------------------------------------------------------------------------
# PPTX Helper Functions
# ---------------------------------------------------------------------------

def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill=C_CARD, border=C_BORDER, border_pt=0.8, rounded=False):
    from pptx.oxml import parse_xml
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, x, y, w, h)
    sh.shadow.inherit = False
    if rounded:
        sh.adjustments[0] = 0.045
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    # Explicitly clear theme style effectRef / effectLst so LibreOffice renders flat crisp cards
    spPr = sh._element.spPr
    for tag in ("effectLst", "effectDag"):
        old = spPr.find(f"{{http://schemas.openxmlformats.org/drawingml/2006/main}}{tag}")
        if old is not None:
            spPr.remove(old)
    spPr.append(parse_xml('<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/>'))
    style = sh._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        eff_ref = style.find("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef")
        if eff_ref is not None:
            eff_ref.set("idx", "0")
    return sh


def add_textbox(slide, x, y, w, h, text="", font_size=12, color=C_TEXT, bold=False,
                font_name=FONT_CN, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.22):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    if text:
        lines = text.split("\n")
        for idx, line in enumerate(lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = line_spacing
            p.space_after = Pt(0)
            p.space_before = Pt(0)
            r = p.add_run()
            r.text = line
            r.font.name = font_name
            r.font.size = Pt(font_size)
            r.font.bold = bold
            r.font.color.rgb = color
    return tf


def add_rich_lines(tf, items: list[tuple[str, str, RGBColor | None]], font_size=12, space_after=5.5,
                   line_spacing=1.22, bullet=True):
    """items: list of (bold_prefix, body_text, accent_color_or_None)."""
    for idx, (prefix, body, pcol) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if bullet:
            rb = p.add_run()
            rb.text = "▪ "
            rb.font.name = FONT_CN
            rb.font.size = Pt(font_size)
            rb.font.bold = True
            rb.font.color.rgb = pcol or C_BLUE
        if prefix:
            rp = p.add_run()
            rp.text = prefix
            rp.font.name = FONT_CN
            rp.font.size = Pt(font_size)
            rp.font.bold = True
            rp.font.color.rgb = pcol or C_NAVY
        if body:
            rt = p.add_run()
            rt.text = body
            rt.font.name = FONT_CN
            rt.font.size = Pt(font_size)
            rt.font.color.rgb = C_TEXT


def add_header_footer(slide, title: str, badge_text: str, page_label: str, source_note: str) -> None:
    set_bg(slide, C_BG)
    # Top accent bar
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(0.08), fill=C_NAVY, border=None)
    # Title
    add_textbox(slide, Inches(0.55), Inches(0.24), Inches(9.2), Inches(0.52),
                title, font_size=22, color=C_NAVY, bold=True, valign=MSO_ANCHOR.MIDDLE)
    # Top-right badge pill
    pill = add_rect(slide, Inches(9.85), Inches(0.30), Inches(2.93), Inches(0.38),
                    fill=C_SOFT_BLUE, border=C_BLUE, border_pt=0.9, rounded=True)
    pill.adjustments[0] = 0.45
    tf_p = pill.text_frame
    tf_p.word_wrap = False
    tf_p.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf_p.margin_left = tf_p.margin_right = Inches(0.06)
    p = tf_p.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = badge_text
    r.font.name = FONT_CN
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = C_NAVY

    # Thin divider
    add_rect(slide, Inches(0.55), Inches(0.84), Inches(12.23), Inches(0.02), fill=C_BORDER, border=None)

    # Footer
    add_rect(slide, Inches(0.55), Inches(7.02), Inches(12.23), Inches(0.015), fill=C_BORDER, border=None)
    add_textbox(slide, Inches(0.55), Inches(7.07), Inches(10.3), Inches(0.30),
                source_note, font_size=9.2, color=C_MUTED, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(slide, Inches(11.1), Inches(7.07), Inches(1.68), Inches(0.30),
                page_label, font_size=9.5, color=C_NAVY, bold=True,
                align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)


def add_card(slide, x, y, w, h, title: str = "", fill=C_CARD, border=C_BORDER, title_color=C_NAVY,
             top_stripe: RGBColor | None = None):
    add_rect(slide, x, y, w, h, fill=fill, border=border, border_pt=0.9, rounded=True)
    if top_stripe is not None:
        add_rect(slide, x, y, w, Inches(0.07), fill=top_stripe, border=None)
    if title:
        add_textbox(slide, x + Inches(0.20), y + Inches(0.14), w - Inches(0.40), Inches(0.36),
                    title, font_size=13.5, color=title_color, bold=True)


def set_notes(slide, slide_num: int, spoken: dict[int, tuple[int, str]], extra: dict[int, str],
              fallback: str = "") -> None:
    ns = slide.notes_slide
    tf = ns.notes_text_frame
    parts = []
    if slide_num in spoken:
        sec, body = spoken[slide_num]
        parts.append(f"【口播稿（约 {sec} 秒）】\n{body}")
    if slide_num in extra:
        parts.append(f"【演讲者备注（投影不展示）】\n{extra[slide_num]}")
    if not parts and fallback:
        parts.append(fallback)
    tf.text = "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Slide Builders (1–13)
# ---------------------------------------------------------------------------

def build_deck() -> Path:
    setup_matplotlib()
    if CHART_DIR.exists():
        shutil.rmtree(CHART_DIR)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    vm_check = json.loads(VM_CHECK_PATH.read_text(encoding="utf-8"))
    idioms = json.loads(IDIOMS_PATH.read_text(encoding="utf-8"))["idioms"]
    spoken, extra_notes = parse_step3_notes()

    # Generate all 300-DPI charts
    c4 = CHART_DIR / "chart_slide4_graph.png"
    c5 = CHART_DIR / "chart_slide5_levels.png"
    c6 = CHART_DIR / "chart_slide6_smoothing.png"
    c7 = CHART_DIR / "chart_slide7_schedule.png"
    c8 = CHART_DIR / "chart_slide8_latency.png"
    c9 = CHART_DIR / "chart_slide9_results.png"
    c10 = CHART_DIR / "chart_slide10_quality.png"

    make_chart_slide4_graph(c4)
    make_chart_slide5_levels(idioms, c5)
    make_chart_slide6_smoothing(c6)
    make_chart_slide7_schedule(c7)
    make_chart_slide8_latency(summary, c8)
    make_chart_slide9_results(summary, c9)
    make_chart_slide10_quality(summary, c10)

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # ---- Slide 1: Cover ----
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_DARK)
    add_rect(s1, Inches(0), Inches(0), Inches(0.22), SLIDE_H, fill=C_AMBER, border=None)
    # Subtle accent panels on right
    add_rect(s1, Inches(9.25), Inches(0), Inches(4.083), SLIDE_H, fill=RGBColor(0x1B, 0x35, 0x5C), border=None)

    add_textbox(s1, Inches(0.85), Inches(1.15), Inches(7.9), Inches(0.42),
                "《人工智能导论》课程汇报  ·  三方双模型审稿共识定稿版（6/6 AGREE）",
                font_size=12.5, color=RGBColor(0xF5, 0xC6, 0x8A), bold=True)
    add_textbox(s1, Inches(0.85), Inches(1.78), Inches(8.1), Inches(1.65),
                "面向有限词汇量玩家的\n自适应成语接龙系统",
                font_size=40, color=C_WHITE, bold=True, line_spacing=1.18)
    add_textbox(s1, Inches(0.85), Inches(3.75), Inches(8.0), Inches(0.75),
                "符号知识图 · 语料回归分级 · 在线学习画像与受控对照验证",
                font_size=17.5, color=RGBColor(0xCF, 0xDA, 0xEC))
    add_rect(s1, Inches(0.85), Inches(4.65), Inches(2.2), Inches(0.06), fill=C_AMBER, border=None)

    tags = ["30,870 条成语词库", "755.0 KB 纯前端单文件", "Cloudflare D1 持久化", "5,021 手 Chrome 实测"]
    tx = 0.85
    for tag in tags:
        pill = add_rect(s1, Inches(tx), Inches(5.05), Inches(1.92), Inches(0.44),
                        fill=RGBColor(0x28, 0x45, 0x73), border=RGBColor(0x52, 0x74, 0xA8),
                        border_pt=0.8, rounded=True)
        pill.adjustments[0] = 0.35
        tf = pill.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = tag
        r.font.name = FONT_CN
        r.font.size = Pt(10.2)
        r.font.bold = True
        r.font.color.rgb = C_WHITE
        tx += 2.04

    add_textbox(s1, Inches(0.85), Inches(6.25), Inches(8.1), Inches(0.65),
                "总时长：9.0 分钟（540 秒 · 含 30–60s 弹性缓冲）\n"
                "注：线上演示环境 https://cyjl-b8h.pages.dev 与 Step 2 本地 file:// 离线实验严格隔离",
                font_size=10.5, color=RGBColor(0xA9, 0xB8, 0xD0), line_spacing=1.35)

    # Right-side KPI snapshot card
    kpis = [
        ("2.26×", "合并相对加权版 A", "ours 104.17 vs 46.11（3重 p_holm=0.0060）", C_AMBER),
        ("215.0 条", "1,000 词个人库均值", "最高 380 条 · 常用词占比 97.75%", C_BLUE),
        ("86.41%", "在线画像 PF 消融占比", "+50.17 / +58.06（合并点估计）", C_GREEN),
        ("100.0%", "脚本延迟 < 500 ms", "5,021 手均值 105.04 ms（单核 66.32 ms）", RGBColor(0x6E, 0x9C, 0xE6)),
    ]
    ky = 1.15
    for big, lbl, sub, col in kpis:
        card = add_rect(s1, Inches(9.65), Inches(ky), Inches(3.25), Inches(1.22),
                        fill=RGBColor(0x21, 0x3D, 0x67), border=RGBColor(0x3B, 0x5D, 0x8F),
                        border_pt=0.9, rounded=True)
        add_rect(s1, Inches(9.65), Inches(ky), Inches(0.08), Inches(1.22), fill=col, border=None)
        add_textbox(s1, Inches(9.88), Inches(ky + 0.14), Inches(2.88), Inches(0.46),
                    big, font_size=26, color=C_WHITE, bold=True)
        add_textbox(s1, Inches(9.88), Inches(ky + 0.62), Inches(2.88), Inches(0.26),
                    lbl, font_size=11.0, color=RGBColor(0xE8, 0xEF, 0xFA), bold=True)
        add_textbox(s1, Inches(9.88), Inches(ky + 0.88), Inches(2.88), Inches(0.26),
                    sub, font_size=8.8, color=RGBColor(0xB4, 0xC4, 0xDC))
        ky += 1.40
    set_notes(s1, 1, spoken, extra_notes)

    # ---- Slide 2: Background & Task Definition ----
    s2 = prs.slides.add_slide(blank)
    add_header_footer(
        s2, "课题背景与理性智能体任务目标", "第 1、4 讲  ·  02/11 · 45s",
        "02 / 11", "课件：《第1讲_绪论.pdf》p29–33, p35；《第4讲_博弈问题求解.pdf》p8–9 ｜ 实验口径见 Step 2 §3.1–3.2"
    )
    add_card(s2, Inches(0.55), Inches(1.12), Inches(6.05), Inches(2.15), "痛点与课题核心目标", top_stripe=C_AMBER)
    tf2 = add_textbox(s2, Inches(0.75), Inches(1.60), Inches(5.65), Inches(1.55))
    add_rich_lines(tf2, [
        ("传统痛点：", "只看全词典剩余可接数，忽略人实际掌握词汇。两组 600 词固定词库对照中，无学习加权版 A 玩家均值分别为 15.73 与 21.5 手（合并中位 17 手 / 34 条）。", C_RED),
        ("核心目标：", "让有限词汇量（如 500 常用 + 100 生僻）的玩家，接龙轮次随使用次数持续上升。", C_BLUE),
    ], font_size=12.8, space_after=8)

    # PEAS 2x2 grid
    add_card(s2, Inches(0.55), Inches(3.50), Inches(6.05), Inches(3.25), "PEAS 理性智能体环境界定（L01 p30–32）", top_stripe=C_NAVY)
    peas = [
        ("P · 性能指标", "接龙轮数提升、常用性、\n多样性与对抗胜负", 0.78, 4.08, C_SOFT_BLUE, C_BLUE),
        ("E · 任务环境", "30,870 词库图 + 人类玩家\n离散 · 延续式 · 部分可观测", 3.68, 4.08, C_SOFT_AMBER, C_AMBER),
        ("A · 执行器", "出词回应、四选一提示、\n收局 3 词复盘曝光", 0.78, 5.40, C_SOFT_GREEN, C_GREEN),
        ("S · 传感器", "玩家手打、提示点选、\n有解卡住/放弃证据", 3.68, 5.40, C_SOFT_BLUE, C_NAVY),
    ]
    for title_p, body_p, px, py, bg_c, bd_c in peas:
        add_rect(s2, Inches(px), Inches(py), Inches(2.68), Inches(1.12), fill=bg_c, border=bd_c, border_pt=0.9, rounded=True)
        add_textbox(s2, Inches(px + 0.14), Inches(py + 0.12), Inches(2.40), Inches(0.30),
                    title_p, font_size=11.8, color=bd_c, bold=True)
        add_textbox(s2, Inches(px + 0.14), Inches(py + 0.45), Inches(2.40), Inches(0.60),
                    body_p, font_size=10.8, color=C_TEXT, line_spacing=1.22)

    # Right column: Dual mode comparison
    add_card(s2, Inches(6.95), Inches(1.12), Inches(5.83), Inches(5.63), "双模式博弈目标差异（L04 p8–9）", top_stripe=C_BLUE)
    # Study mode box
    add_rect(s2, Inches(7.25), Inches(1.68), Inches(5.23), Inches(2.20), fill=C_SOFT_BLUE, border=C_BLUE, border_pt=1.2, rounded=True)
    add_textbox(s2, Inches(7.48), Inches(1.82), Inches(4.78), Inches(0.35),
                "学习模式（Study）  ·  非零和 / 合作“双赢”", font_size=13.5, color=C_BLUE, bold=True)
    tf_st = add_textbox(s2, Inches(7.48), Inches(2.24), Inches(4.78), Inches(1.50))
    add_rich_lines(tf_st, [
        ("目标：", "延长有效接龙轮次，促成词汇由「见过」向「会用」内化。", C_BLUE),
        ("策略：", "优先常用、好接、玩家已掌握或待复习音节；后期温和施压。", C_BLUE),
        ("环境特征：", "轮流顺序博弈；玩家真实词库属于私有隐状态（部分可观测）。", C_BLUE),
    ], font_size=11.1, space_after=5.5, line_spacing=1.22)

    # Vs badge
    add_textbox(s2, Inches(9.45), Inches(3.92), Inches(0.85), Inches(0.36),
                "VS", font_size=14.5, color=C_MUTED, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Battle mode box
    add_rect(s2, Inches(7.25), Inches(4.32), Inches(5.23), Inches(2.20), fill=C_SOFT_RED, border=C_RED, border_pt=1.2, rounded=True)
    add_textbox(s2, Inches(7.48), Inches(4.46), Inches(4.78), Inches(0.35),
                "对抗模式（Battle）  ·  零和 / 完全竞争", font_size=13.5, color=C_RED, bold=True)
    tf_bt = add_textbox(s2, Inches(7.48), Inches(4.88), Inches(4.78), Inches(1.50))
    add_rich_lines(tf_bt, [
        ("目标：", "压缩对手可行空间，尽快使对方无词可接。", C_RED),
        ("策略：", "移除全部助学项，启用 minOut 一步最坏退路与 r=0 必杀 +8。", C_RED),
        ("流派定位：", "符号主义知识图 + 统计平滑 + 在线交互反馈（无连接主义）。", C_RED),
    ], font_size=11.1, space_after=5.5, line_spacing=1.22)
    set_notes(s2, 2, spoken, extra_notes)

    # ---- Slide 3: 5-Layer Architecture ----
    s3 = prs.slides.add_slide(blank)
    add_header_footer(
        s3, "系统五阶段总体架构闭环", "第 10 讲  ·  03/11 · 40s",
        "03 / 11", "课件：《第10讲_知识工程.pdf》p5, p10, p12（松散类比专家系统；无链式规则推理机与完整解释器）"
    )
    layers = [
        ("① 离线数据构建", "encode.py · merge_freq.py · build_web.py", "输入：xinhua + THUOCL + SUBTLEX + CCL(855条)\n输出：dist/index.html（755.0 KB，零外部依赖）", C_NAVY, C_SOFT_BLUE),
        ("② 在线画像感知", "src/template.html: PF / RP", "词汇三级状态机（sn 8/音 → kn 24/音）+ ok/bad 平滑\nskillBias() 自适应 + RP（最近 3 槽去重记忆）", C_BLUE, C_SOFT_BLUE),
        ("③ 动态评分决策", "choose / scoreStudy / scoreBattle", "学习模式 13 项线性加权 + 抖动；对抗模式 minOut + 绝杀\nmakeOptions 按尾音去重选出 4 个高质量提示", C_GREEN, C_SOFT_GREEN),
        ("④ 收局复盘反馈", "finishRound / revealAnswers", "仅在「学习模式且有词可接」时记 noteAnswer(faced, -1)\n推荐 3 个常用/已见过词并以 w=1.5 写入 sn 供下局复习", C_AMBER, C_SOFT_AMBER),
        ("⑤ 云端持久化与查询", "Cloudflare D1 + /admin", "localStorage 缓存 ↔ GET/POST/PUT /api/user（users + games）\n隐藏独立查询页 /admin（noindex，无主界面入口，见 Step 1 §2.5）", C_NAVY, C_SOFT_BLUE),
    ]
    ly = 1.08
    for i, (name, mod, desc, col, bg_c) in enumerate(layers):
        add_rect(s3, Inches(0.75), Inches(ly), Inches(11.83), Inches(0.94), fill=C_CARD, border=col, border_pt=1.1, rounded=True)
        add_rect(s3, Inches(0.75), Inches(ly), Inches(2.55), Inches(0.94), fill=col, border=None)
        add_textbox(s3, Inches(0.90), Inches(ly + 0.14), Inches(2.25), Inches(0.35),
                    name, font_size=13.8, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s3, Inches(0.90), Inches(ly + 0.50), Inches(2.25), Inches(0.30),
                    mod, font_size=9.1, color=RGBColor(0xDC, 0xE6, 0xF7), font_name=FONT_MONO)
        add_textbox(s3, Inches(3.55), Inches(ly + 0.14), Inches(8.80), Inches(0.68),
                    desc, font_size=12.4, color=C_TEXT, line_spacing=1.28, valign=MSO_ANCHOR.MIDDLE)
        if i < len(layers) - 1:
            add_textbox(s3, Inches(6.25), Inches(ly + 0.91), Inches(0.8), Inches(0.24),
                        "▼", font_size=11, color=C_MUTED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        ly += 1.15
    set_notes(s3, 3, spoken, extra_notes)

    # ---- Slide 4: Knowledge Representation & Directed Graph ----
    s4 = prs.slides.add_slide(blank)
    add_header_footer(
        s4, "知识表示：12-bit 双键编码与有向转移图", "第 2、7 讲  ·  04/11 · 40s",
        "04 / 11", "课件：《第7讲_知识表示.pdf》p4, p5, p8, p9, p27；《第2讲_搜索问题求解.pdf》p8, p9, p16, p32"
    )
    add_card(s4, Inches(0.55), Inches(1.12), Inches(5.65), Inches(5.62), "双键编码与位运算解码", top_stripe=C_NAVY)
    # Formula highlight box
    add_rect(s4, Inches(0.78), Inches(1.65), Inches(5.19), Inches(0.86), fill=C_SOFT_BLUE, border=C_BLUE, border_pt=1.0, rounded=True)
    add_textbox(s4, Inches(0.90), Inches(1.74), Inches(4.95), Inches(0.38),
                "code = syl_id × 8 + tone", font_size=18.5, color=C_NAVY, bold=True,
                font_name=FONT_MONO, align=PP_ALIGN.CENTER)
    add_textbox(s4, Inches(0.90), Inches(2.14), Inches(4.95), Inches(0.28),
                "syl_id ∈ [0, 390] · tone ∈ {1..4, 轻声=5} · code ∈ [1, 3125]",
                font_size=9.8, color=C_MUTED, align=PP_ALIGN.CENTER)

    # 12-bit split diagram
    add_rect(s4, Inches(0.78), Inches(2.75), Inches(3.55), Inches(0.78), fill=C_BLUE, border=None, rounded=True)
    add_textbox(s4, Inches(0.85), Inches(2.83), Inches(3.40), Inches(0.30),
                "高 9 位：syl_id（code >> 3）", font_size=12.0, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(s4, Inches(0.85), Inches(3.16), Inches(3.40), Inches(0.26),
                "谐音接龙键 / 转移图节点编号", font_size=9.8, color=RGBColor(0xDC, 0xE6, 0xF7), align=PP_ALIGN.CENTER)

    add_rect(s4, Inches(4.42), Inches(2.75), Inches(1.55), Inches(0.78), fill=C_AMBER, border=None, rounded=True)
    add_textbox(s4, Inches(4.45), Inches(2.83), Inches(1.49), Inches(0.30),
                "低 3 位（& 7）", font_size=11.6, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(s4, Inches(4.45), Inches(3.16), Inches(1.49), Inches(0.26),
                "严格声调键", font_size=9.8, color=RGBColor(0xFF, 0xEC, 0xD6), align=PP_ALIGN.CENTER)

    tf4 = add_textbox(s4, Inches(0.78), Inches(3.75), Inches(5.19), Inches(2.75))
    add_rich_lines(tf4, [
        ("编码示例「一心一意」：", "syl_id(yi)=346 → 首 2769 (yi1)，尾 2772 (yi4)，level=9。", C_NAVY),
        ("64 进制压包：", "2 字符表示 1 个 12-bit 编码，装入 Int32Array / Int8Array。", C_BLUE),
        ("图规模：", "391 个去声调音节节点、17,475 条唯一有向边、均分支 45.27；最大首音节 yi 含 1,358 条。", C_GREEN),
        ("边界声明：", "G.used 防重复仅类比图搜索闭集思想（无开/闭集展开过程）。", C_MUTED),
    ], font_size=12.4, space_after=8)

    # Right graph image card
    add_card(s4, Inches(6.48), Inches(1.12), Inches(6.30), Inches(5.62), "音节有向转移图与枢纽分布", top_stripe=C_BLUE)
    s4.shapes.add_picture(str(c4), Inches(6.62), Inches(1.66), width=Inches(6.02))
    add_textbox(s4, Inches(6.72), Inches(5.92), Inches(5.85), Inches(0.62),
                "注：全库中 yi 开头成语 1,358 条（常用 358 / 生僻 1,000），远超其他音节；\n"
                "这也是普通贪心程序 B 发生退化复读的词典结构根因（见第 10 页）。",
                font_size=10.5, color=C_MUTED, line_spacing=1.28)
    set_notes(s4, 4, spoken, extra_notes)

    # ---- Slide 5: Corpus Regression & Tiering ----
    s5 = prs.slides.add_slide(blank)
    add_header_footer(
        s5, "语料回归预测与 0–9 常用度分级", "第 3、11 讲  ·  05/11 · 60s",
        "05 / 11", "课件：《第11讲_机器学习.pdf》p16, p22, p24, p39；《第3讲_优化问题求解.pdf》p4, p7, p11 ｜ 备注含双词库口径"
    )
    add_card(s5, Inches(0.55), Inches(1.12), Inches(5.65), Inches(5.62), "从“汉字字频”升级为成语级多源回归", top_stripe=C_AMBER)
    tf5 = add_textbox(s5, Inches(0.78), Inches(1.60), Inches(5.19), Inches(0.85))
    add_rich_lines(tf5, [
        ("旧痛点：", "按汉字字频无法区分「一心一意」与「阿鼻地狱」（均由常用字组成）。", C_RED),
    ], font_size=12.4, space_after=4)

    add_rect(s5, Inches(0.78), Inches(2.38), Inches(5.19), Inches(1.15), fill=C_SOFT_BLUE, border=C_BLUE, border_pt=1.0, rounded=True)
    add_textbox(s5, Inches(0.90), Inches(2.48), Inches(4.95), Inches(0.28),
                "对数域二元线性回归（855 条北大 CCL 实测标签拟合）", font_size=10.5, color=C_BLUE, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(s5, Inches(0.90), Inches(2.82), Inches(4.95), Inches(0.36),
                "log(CCL+1) = 0.5202·log(THUOCL+1)\n+ 0.2593·log(SUBTLEX+1) + 4.1983",
                font_size=11.0, color=C_NAVY, bold=True, font_name=FONT_MONO, align=PP_ALIGN.CENTER, line_spacing=1.18)

    tf5b = add_textbox(s5, Inches(0.78), Inches(3.75), Inches(5.19), Inches(2.75))
    add_rich_lines(tf5b, [
        ("拟合误差：", "log 域中位误差 0.356（约 1.43 倍，README.md L173；训练/评估为离线一次性产物，merge_freq.py 固化系数）。", C_NAVY),
        ("8 阈值有序分段：", "CUTS = [147, 367, 441, 683, 1173, 3122, 7273, 16464] 将正分切为 1–9 级，0 级单独为生僻档。", C_BLUE),
        ("严格隔离生僻词：", "level ≥ 3 为常用库；0 级用对数（ln(1+cf)）字频归一化，全库最高仅 0.2266（无大不大），严格低于 1 级（0.378）。", C_GREEN),
    ], font_size=12.1, space_after=9)

    add_card(s5, Inches(6.48), Inches(1.12), Inches(6.30), Inches(5.62), "0–9 级成语数量分布柱状图", top_stripe=C_BLUE)
    s5.shapes.add_picture(str(c5), Inches(6.60), Inches(1.68), width=Inches(6.05))
    add_textbox(s5, Inches(6.66), Inches(5.96), Inches(5.96), Inches(0.58),
                "账目核验：23,073（0 级）+ 202（1 级）+ 345（2 级）+ 7,250（3–9 级）= 30,870 条。\n"
                "注：回归正样本最小预测值 78.6812 > 0，故 6,944 条回归词无一落入 0 级。",
                font_size=9.5, color=C_MUTED, line_spacing=1.32)
    set_notes(s5, 5, spoken, extra_notes)

    # ---- Slide 6: Uncertainty Smoothing & Learning Loop ----
    s6 = prs.slides.add_slide(blank)
    add_header_footer(
        s6, "不确定性平滑与词汇三级认知闭环", "第 9、13 讲  ·  06/11 · 50s",
        "06 / 11", "课件：《第9讲_不确定性推理.pdf》p3, p8–10, p17；《第13讲_强化学习.pdf》p3, p5, p16, p31"
    )
    # Top flow diagram: Unknown -> sn -> kn
    add_card(s6, Inches(0.55), Inches(1.10), Inches(12.23), Inches(1.78), "词汇三级状态机与间隔召回闭环", top_stripe=C_GREEN)
    st_boxes = [
        ("未知词汇", "初始状态\n不在 PF.sn / PF.kn 中", 0.90, C_MUTED, RGBColor(0xF0, 0xEE, 0xE8)),
        ("见过 PF.sn（上限 8/音）", "机器出词 w=1.0 · 提示点选 w=1.2\n收局复盘 w=1.5 · 淘汰最低曝光 w", 4.65, C_AMBER, C_SOFT_AMBER),
        ("会用 PF.kn（上限 24/音）", "仅玩家亲手打出方可毕业进入\n同时从 sn 移除，FIFO 维护", 8.85, C_GREEN, C_SOFT_GREEN),
    ]
    for title_s, sub_s, sx, col, bg_c in st_boxes:
        bw = Inches(3.25 if "未知" in title_s else 3.60)
        add_rect(s6, Inches(sx), Inches(1.66), bw, Inches(1.00), fill=bg_c, border=col, border_pt=1.3, rounded=True)
        add_textbox(s6, Inches(sx + 0.14), Inches(1.76), bw - Inches(0.28), Inches(0.32),
                    title_s, font_size=13.0, color=col, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(s6, Inches(sx + 0.14), Inches(2.10), bw - Inches(0.28), Inches(0.48),
                    sub_s, font_size=10.3, color=C_TEXT, align=PP_ALIGN.CENTER, line_spacing=1.2)
    add_textbox(s6, Inches(4.15), Inches(1.94), Inches(0.50), Inches(0.42), "▶", font_size=16, color=C_AMBER, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(s6, Inches(8.25), Inches(1.94), Inches(0.60), Inches(0.42), "▶", font_size=16, color=C_GREEN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Bottom left: formulas & triggers
    add_card(s6, Inches(0.55), Inches(3.12), Inches(5.65), Inches(3.64), "拉普拉斯平滑与成败证据更新", top_stripe=C_BLUE)
    add_rect(s6, Inches(0.78), Inches(3.62), Inches(5.19), Inches(0.95), fill=C_SOFT_BLUE, border=C_BLUE, border_pt=0.9, rounded=True)
    add_textbox(s6, Inches(0.90), Inches(3.72), Inches(4.95), Inches(0.75),
                "rate(s) = (ok[s] + 1) / (ok[s] + bad[s] + 2)\n"
                "playerFit(s) = 2·rate − 1 + 0.35·min(1, ok/2) ∈ (−1, 1.35)",
                font_size=10.6, color=C_NAVY, bold=True, font_name=FONT_MONO, align=PP_ALIGN.CENTER, line_spacing=1.35)
    tf6 = add_textbox(s6, Inches(0.78), Inches(4.74), Inches(5.19), Inches(1.90))
    add_rich_lines(tf6, [
        ("理论边界：", "等效 Beta(1,1) 均匀先验后验均值（非贝叶斯网络）；借鉴双极性直觉但非 CF 值；开区间上下确界不可达。", C_NAVY),
        ("成败衰减：", "亲手答对记 +1，当 w ≥ 0.9 时同步将历史 bad *= 0.7 衰减；提示仅 +0.15；有解放弃记 −1 并复盘 3 词。", C_GREEN),
        ("间隔召回：", "跨局（e[2] < PF.games）或局内间隔 ≥ 12 手（G.rounds − e[3] ≥ 12）方纳入 pfSeen 考察。", C_AMBER),
    ], font_size=11.5, space_after=6.5)

    # Bottom right: smoothing curve
    add_card(s6, Inches(6.48), Inches(3.12), Inches(6.30), Inches(3.64), "小样本平滑曲线对比", top_stripe=C_RED)
    s6.shapes.add_picture(str(c6), Inches(6.73), Inches(3.57), height=Inches(3.04))
    set_notes(s6, 6, spoken, extra_notes)

    # ---- Slide 7: Adaptive Scoring & Model Trade-off ----
    s7 = prs.slides.add_slide(blank)
    add_header_footer(
        s7, "在线自适应评分函数与技术取舍", "第 3、4、11 讲  ·  07/11 · 60s",
        "07 / 11", "课件：《第4讲_博弈问题求解.pdf》p14, p19, p25–26；《第3讲》p18；《第11讲》p40 ｜ 完整 13 项见 Step 1 §2.4(2)"
    )
    add_card(s7, Inches(0.55), Inches(1.12), Inches(5.15), Inches(5.62), "双模式评分核心设计与取舍", top_stripe=C_NAVY)
    tf7 = add_textbox(s7, Inches(0.76), Inches(1.62), Inches(4.73), Inches(3.70))
    add_rich_lines(tf7, [
        ("scoreStudy 核心 5 项：", "常用度 2.6 · 常用出口 2.2 · 好接度 1.6 · playerFit 1.1 · knows/seen（完整 13 项公式见 Step 1 §2.4(2)）。", C_BLUE),
        ("外层 choose()：", "施加 3 槽 RP 跨局禁忌避重（含安全软惩罚特赦）与 0.45·(U−0.5) 随机扰动。", C_NAVY),
        ("两段探索-利用：", "前期 ramp 扶助；后期 press 封顶 0.5（onset 名义 25–65、实际可达 35–65 轮，冷启动 45 轮），只压低大众指标而不反转个人 knows/seen。", C_AMBER),
        ("对抗 scoreBattle：", "移除全部助学项，启用 minOut（深度 1 最坏退路）与 r=0 必杀 +8。", C_RED),
    ], font_size=12.0, space_after=9)

    add_rect(s7, Inches(0.76), Inches(5.38), Inches(4.73), Inches(1.12), fill=C_SOFT_GREEN, border=C_GREEN, border_pt=1.0, rounded=True)
    add_textbox(s7, Inches(0.92), Inches(5.48), Inches(4.40), Inches(0.28),
                "为何不部署深度神经网络 / LLM？（L11 p40）", font_size=11.5, color=C_GREEN, bold=True)
    add_textbox(s7, Inches(0.92), Inches(5.80), Inches(4.40), Inches(0.60),
                "满足零幻觉（100% 真实词与拼音）、755 KB 纯前端离线毫秒级响应、无按 Token 计费成本及可复现消融要求（边界对比见 Q6）。",
                font_size=10.4, color=C_TEXT, line_spacing=1.22)

    add_card(s7, Inches(5.98), Inches(1.12), Inches(6.80), Inches(5.62), "动态调度曲线与核心项基础权重", top_stripe=C_BLUE)
    s7.shapes.add_picture(str(c7), Inches(6.08), Inches(1.88), width=Inches(6.60))
    add_textbox(s7, Inches(6.22), Inches(5.78), Inches(6.35), Inches(0.65),
                "注：skillBias() 代码名义截断 [-1, 1]，因 sum/games ≥ 0 实际可达 [-0.5, 1]；\n"
                "对应 onset = 25 + 20·(sb + 1) ∈ [35, 65]（冷启动 sb=0 → 45 轮）。",
                font_size=10.3, color=C_MUTED, line_spacing=1.28)
    set_notes(s7, 7, spoken, extra_notes)

    # ---- Slide 8: Controlled Baselines & auto_player.py ----
    s8 = prs.slides.add_slide(blank)
    add_header_footer(
        s8, "受控基线对照设计与独立自动化验证", "实验设计  ·  08/11 · 60s",
        "08 / 11", "代码：experiments/build_baselines.py · tools/auto_player.py ｜ 数据：summary.json · baseline_vm_check.json"
    )
    add_card(s8, Inches(0.55), Inches(1.12), Inches(12.23), Inches(2.90), "单一变量四程序开关矩阵（同词库 · 同 DOM · 同 220ms botTimer · 同规则）", top_stripe=C_NAVY)

    # Styled table
    tbl_shape = s8.shapes.add_table(5, 4, Inches(0.78), Inches(1.64), Inches(11.77), Inches(2.16))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(2.85)
    tbl.columns[1].width = Inches(1.50)
    tbl.columns[2].width = Inches(1.50)
    tbl.columns[3].width = Inches(5.92)
    rows_data = [
        ("对比程序", "常用词分级", "在线学习 PF", "核心选词逻辑（仅替换 choose 与画像钩子）"),
        ("普通程序 A · prob_weighted", "✗", "✗", "按候选尾音在全词典剩余词数 G.rem[tail] 加权随机抽样（和为 0 则均匀兜底）"),
        ("普通程序 B · prob_greedy", "✗", "✗", "严格贪心选取使全词典 G.rem[tail] 最大的候选（同分均匀随机）"),
        ("消融对照 · static_freq", "✓", "✗", "保留 0–9 分级、启发式与固定进度项（onset=45）；PF 永久冻结为空"),
        ("本程序 · ours", "✓", "✓", "scoreStudy 多因子自适应评分 + 组内 PF 跨局持久化（skillBias 自校准）"),
    ]
    row_bg = [C_NAVY, C_SOFT_AMBER, C_SOFT_RED, C_SOFT_GREEN, C_SOFT_BLUE]
    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = row_bg[r_idx]
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c_idx in (1, 2) else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val
            run.font.name = FONT_CN
            run.font.size = Pt(11.8 if r_idx == 0 else 11.4)
            run.font.bold = (r_idx == 0 or c_idx == 0 or c_idx in (1, 2))
            if r_idx == 0:
                run.font.color.rgb = C_WHITE
            elif c_idx in (1, 2):
                run.font.color.rgb = C_GREEN if val == "✓" else C_RED
            else:
                run.font.color.rgb = C_NAVY if r_idx == 4 and c_idx == 0 else C_TEXT

    # Bottom latency & auto_player card
    add_card(s8, Inches(0.55), Inches(4.24), Inches(5.30), Inches(2.50), "独立工具 auto_player.py", top_stripe=C_BLUE)
    tf8 = add_textbox(s8, Inches(0.76), Inches(4.72), Inches(4.88), Inches(1.85))
    add_rich_lines(tf8, [
        ("零侵入自动化：", "Playwright + MutationObserver 直读网页词、支持任意词库导入与多候选等概率随机抽词。", C_BLUE),
        ("严格隔离：", "仅访问本地 file://（禁止线上站点）；跨组合新建 BrowserContext，组内共享上下文。", C_NAVY),
        ("计时边界：", "已排除主动等待 wait_ms（0.00–0.07 ms）与整局后 50 ms 局间延迟；测得脚本单手操作开销，不含网页 220 ms botTimer。", C_GREEN),
    ], font_size=11.4, space_after=6)

    add_card(s8, Inches(6.10), Inches(4.24), Inches(6.68), Inches(2.50), "5,021 手实时性验证（100.0% < 500 ms）", top_stripe=C_GREEN)
    s8.shapes.add_picture(str(c8), Inches(6.22), Inches(4.65), width=Inches(6.42))
    set_notes(s8, 8, spoken, extra_notes)

    # ---- Slide 9: Core Results (with explicit 3-family / 9-family Holm labels) ----
    s9 = prs.slides.add_slide(blank)
    add_header_footer(
        s9, "核心实验结果：接龙轮次与消融分解", "核心结果  ·  09/11 · 60s",
        "09 / 11", "来源：experiments/results/summary.json · Step 2 §3.1–3.3（3重=合并族 welch_p_holm_3；9重=分库族 welch_p_holm_9）"
    )
    # 3 compact KPI highlight cards on top
    k9 = [
        ("每程序 35 局（共 140 局 / 5,021 手）", "ours 均 104.17 条",
         "vs 加权 A：2.26× (未校正 0.0020 · 3重 p_holm=0.0060)\nvs 消融 sf：1.93× (未校正 0.0068 · 3重 p_holm=0.0136)", C_BLUE, C_SOFT_BLUE),
        ("1,000 词个人库均值全面反超", "ours 均 215.0 条（max 380）",
         "vs A 3.02× (9重 0.0153) · vs sf 2.39× (9重 0.0344)\nvs B 1.89× (未校正 0.0136 · 9重 p_holm=0.0840 边缘)", C_NAVY, C_SOFT_BLUE),
        ("合并消融均值点估计分解（+58.06 条）", "在线 PF 86.41% (+50.17)",
         "静态分级贡献 13.59% (+7.89 条，合并 p=0.3658 不显著)\n注：主要由 1,000 词库驱动；主证据以分库为准", C_GREEN, C_SOFT_GREEN),
    ]
    kx = 0.55
    for title_k, val_k, sub_k, col_k, bg_k in k9:
        add_rect(s9, Inches(kx), Inches(1.06), Inches(3.92), Inches(1.26), fill=bg_k, border=col_k, border_pt=1.0, rounded=True)
        add_rect(s9, Inches(kx), Inches(1.06), Inches(3.92), Inches(0.06), fill=col_k, border=None)
        add_textbox(s9, Inches(kx + 0.14), Inches(1.16), Inches(3.64), Inches(0.26),
                    title_k, font_size=10.3, color=col_k, bold=True)
        add_textbox(s9, Inches(kx + 0.14), Inches(1.42), Inches(3.64), Inches(0.36),
                    val_k, font_size=15.5, color=C_NAVY, bold=True)
        add_textbox(s9, Inches(kx + 0.14), Inches(1.80), Inches(3.64), Inches(0.46),
                    sub_k, font_size=8.9, color=C_TEXT, line_spacing=1.22)
        kx += 4.155

    # Full-width 3-panel chart card
    add_rect(s9, Inches(0.55), Inches(2.50), Inches(12.23), Inches(4.06), fill=C_CARD, border=C_BORDER, border_pt=0.9, rounded=True)
    s9.shapes.add_picture(str(c9), Inches(0.68), Inches(2.60), width=Inches(11.98))
    add_textbox(s9, Inches(0.65), Inches(6.60), Inches(12.03), Inches(0.34),
                "口径说明：合并 35 局忽略同组共享词库聚类与跨局 PF 累积（1,000 词占 ours 总条数 59.0%），仅作汇总参考；中位数/宏均值/s101 分项见备注与 Q7。",
                font_size=9.5, color=C_MUTED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    set_notes(s9, 9, spoken, extra_notes)

    # ---- Slide 10: Bot Quality, Greedy Degeneration & la Edge Case ----
    s10 = prs.slides.add_slide(blank)
    add_header_footer(
        s10, "出词质量、贪心版 B 退化真相与 la 边界案例", "深入剖析  ·  10/11 · 60s",
        "10 / 11", "样本口径注：bot_quality 统计成功引出下一手的机器人出词，不含每局最后一条致卡词（35 条/程序，详见 Step 2 §六）"
    )
    add_card(s10, Inches(0.55), Inches(1.12), Inches(6.50), Inches(5.62), "常用词占比 vs 尾音香农熵（全量 35 局）", top_stripe=C_BLUE)
    s10.shapes.add_picture(str(c10), Inches(0.67), Inches(1.66), width=Inches(6.25))
    add_textbox(s10, Inches(0.78), Inches(5.88), Inches(6.05), Inches(0.70),
                "• ours（全量 35 局）：常用 97.76% · 熵 4.70 bits（4.6984）· 尾音 yi 仅 17.95%\n"
                "• prob_greedy：机器人出词尾音为 yi 占比 80.65% · 零频 73.35% · 熵 1.16 bits",
                font_size=10.4, color=C_TEXT, line_spacing=1.32)

    # Right column: two cards (greedy transcript + la case)
    add_card(s10, Inches(7.30), Inches(1.12), Inches(5.48), Inches(2.90), "为何 600 词小库贪心版 B 反而更长？", top_stripe=C_RED)
    tf10a = add_textbox(s10, Inches(7.52), Inches(1.58), Inches(5.05), Inches(0.92))
    add_rich_lines(tf10a, [
        ("死磕 yi 枢纽（1,358 条）：", "33/35 局（94.29%）掏空玩家 yi 库存告终，每局仅 5.46 种尾音。", C_RED),
    ], font_size=11.6, space_after=4)
    add_rect(s10, Inches(7.52), Inches(2.38), Inches(5.04), Inches(1.42), fill=C_SOFT_RED, border=C_RED, border_pt=0.9, rounded=True)
    add_textbox(s10, Inches(7.68), Inches(2.48), Inches(4.72), Inches(0.28),
                "机器人连续回应片段（vocab_1000_s42 第 1 局 · 节选 4 手）", font_size=9.8, color=C_RED, bold=True)
    add_textbox(s10, Inches(7.68), Inches(2.80), Inches(4.72), Inches(0.46),
                "方兴未已 → 惜客好义 → 地主之仪 → 兔角牛翼",
                font_size=13.0, color=C_NAVY, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(s10, Inches(7.68), Inches(3.30), Inches(4.72), Inches(0.42),
                "玩家开局「贻笑大方」后连续 7 手机器人回应中 6/7 为零频词\n（完整 7 手见 Step 2 §7.1；第 6 手「光复旧物」例外）",
                font_size=9.3, color=C_MUTED, align=PP_ALIGN.CENTER, line_spacing=1.2)

    add_card(s10, Inches(7.30), Inches(4.24), Inches(5.48), Inches(2.50), "边界案例：vocab_600_s101__ours 7/10 局卡 la", top_stripe=C_AMBER)
    g_cold = vm_check["ours"]["suan_la_case_study"]["cold_r0_bad6"]["gap_suantian_minus_suanwen"]
    g_s101 = vm_check["ours"]["suan_la_case_study"]["s101_r20_g9_sum366_bad6"]["gap_suantian_minus_suanwen"]
    tf10b = add_textbox(s10, Inches(7.52), Inches(4.70), Inches(5.04), Inches(1.88))
    add_rich_lines(tf10b, [
        ("根因链：", "计研心算 → suan（全库仅 4 条）→ 酸甜苦辣 (lv=8) → la（玩家 0 条）。", C_AMBER),
        ("VM 复现：", f"即便 bad['la']=6 且移除 sn['la']，仍领先次优词 +{g_cold:.2f}（冷启动 r=0）至 +{g_s101:.2f}（s101 r=20）。", C_NAVY),
        ("改进启示：", "单靠衰减 seen 不够，需加失败冷却或窄出口前瞻惩罚。", C_GREEN),
    ], font_size=11.3, space_after=6.5)
    set_notes(s10, 10, spoken, extra_notes)

    # ---- Slide 11: Limitations, Roadmap & Summary ----
    s11 = prs.slides.add_slide(blank)
    add_header_footer(
        s11, "算法局限、改进路线与总结", "总结展望  ·  11/11 · 40s",
        "11 / 11", "注：现场若演示线上系统 https://cyjl-b8h.pages.dev，请说明其与 Step 2 本地 file:// 离线实验严格隔离"
    )
    add_card(s11, Inches(0.55), Inches(1.12), Inches(5.15), Inches(4.15), "诚实局限（基于源码实证与实验边界）", top_stripe=C_RED)
    tf11 = add_textbox(s11, Inches(0.76), Inches(1.62), Inches(4.73), Inches(3.48))
    add_rich_lines(tf11, [
        ("固定词库下界：", "auto_player.py 不会学新词，实验仅测匹配已有词汇 + 避弱项的保守下界。", C_RED),
        ("记忆容量简化：", "KN_CAP=24 FIFO 挤出；无真实时间戳遗忘曲线（离散间隔 ≥12 手）。", C_AMBER),
        ("单步视野 d=1：", "scoreStudy / scoreBattle 存在地平线效应（L04 p26），缺失败冷却。", C_AMBER),
        ("两处源码不对称：", "makeOptions 漏传 reqTone；choose 未调用轻声豁免 needTone()。", C_NAVY),
    ], font_size=12.0, space_after=10)

    # Right 3-column priority roadmap
    road_cols = [
        ("高优先级", "工程一致性修复", ["修复 makeOptions 传入 reqTone", "choose 改用 needTone()", "KN_CAP 按音节总词量动态伸缩", "窄出口上游前瞻与失败冷却"], C_GREEN, C_SOFT_GREEN),
        ("中优先级", "课程方法进阶", ["sn 元组记录真实时间戳", "艾宾浩斯 / FSRS 遗忘调度", "对抗模式 α-β 剪枝（d=3）", "学习模式 UCB 替代固定抖动"], C_BLUE, C_SOFT_BLUE),
        ("长期规划", "数据驱动评估", ["基于 D1 脱敏 games 日志", "离线 Contextual Bandit 评估", "多随机种子 × 30 局 / 词库", "RAG 外挂权威辞典释义"], C_AMBER, C_SOFT_AMBER),
    ]
    rx = 5.98
    for prio, sub_r, bullets, col_r, bg_r in road_cols:
        add_card(s11, Inches(rx), Inches(1.12), Inches(2.14), Inches(4.15), "", fill=bg_r, border=col_r, top_stripe=col_r)
        add_textbox(s11, Inches(rx + 0.14), Inches(1.26), Inches(1.86), Inches(0.30),
                    prio, font_size=12.8, color=col_r, bold=True)
        add_textbox(s11, Inches(rx + 0.14), Inches(1.58), Inches(1.86), Inches(0.28),
                    sub_r, font_size=10.5, color=C_MUTED, bold=True)
        add_rect(s11, Inches(rx + 0.14), Inches(1.92), Inches(1.86), Inches(0.02), fill=col_r, border=None)
        tfr = add_textbox(s11, Inches(rx + 0.14), Inches(2.08), Inches(1.86), Inches(2.90))
        add_rich_lines(tfr, [("", b, col_r) for b in bullets], font_size=11.0, space_after=10)
        rx += 2.33

    # Bottom summary banner
    banner = add_rect(s11, Inches(0.55), Inches(5.52), Inches(12.23), Inches(1.20),
                      fill=C_NAVY, border=None, rounded=True)
    banner.adjustments[0] = 0.08
    add_textbox(s11, Inches(0.85), Inches(5.65), Inches(11.63), Inches(0.62),
                "一句话总结：用 755 KB 可解释符号图与轻量在线画像，兼顾“接得更长、出词常用、体验多样”\n"
                "（在真人学习闭环中目标为“越玩越懂你”，当前固定词库实验已验证保守下界）。",
                font_size=14.0, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, line_spacing=1.28)
    add_textbox(s11, Inches(0.85), Inches(6.32), Inches(11.63), Inches(0.30),
                "线上体验：https://cyjl-b8h.pages.dev   ·   隐藏独立查询页：/admin（详见 Step 1 §2.5）",
                font_size=10.5, color=RGBColor(0xD2, 0xDF, 0xF5), align=PP_ALIGN.CENTER)
    set_notes(s11, 11, spoken, extra_notes)

    # ---- Slide 12: Appendix A - Q&A Q1-Q4 ----
    s12 = prs.slides.add_slide(blank)
    add_header_footer(
        s12, "附录 A：高频答辩 Q&A（Q1 – Q4）", "答辩备查  ·  附录 A",
        "12 / 13", "全部结论与数据与 Step 1 / Step 2 / summary.json / baseline_vm_check.json 严格一致"
    )
    qa14 = [
        ("Q1：没有梯度下降或 Q-Learning，算真正的 AI 学习吗？",
         "按 L11 p5–6（E 改善 T 在 P 上的表现）含两层学习：① 离线监督回归（CCL 855 条）；② 在线基于交互经验的 Beta(1,1) 平滑与三级状态机。诚实声明非深度网络/Q-Learning（无 Q 表与 TD 自举）。", C_BLUE, 0.55, 1.12),
        ("Q2：贪心版 B 在 600 词上均值更高，如何证明更优？",
         "600 词差异均不显著（p=0.7823 / 0.1630，合并 p=0.2136），且靠 77.88%–83.45% 砸 yi、72.30%–77.03% 零频换取（全量 80.65% yi、熵 1.16）。1,000 词 ours 215.0 条反超 1.89×（未校正 0.0136 / 9重 0.0840），常用 97.75%、熵 4.75。", C_RED, 6.80, 1.12),
        ("Q3：为何 vocab_600_s101 表现不如预期？",
         "ours 学会玩家有 7 个 ji 词后反复回访，自动玩家从 7 条 ji 候选中随机抽中「计研心算」→ suan（仅 4 条）→ 酸甜苦辣 (lv=8) → la（0 条）。VM 复现 bad['la']=6 且删 sn 仍领先 +0.98/+1.53；真人记住一条 la 词理论上可破局（待验证）。", C_AMBER, 0.55, 4.02),
        ("Q4：消融“在线学习占 86.41%”在统计上可靠吗？",
         "合并显著（+50.17, 3重 p_holm=0.0136），1,000 词高度显著（+125.0, 9重 0.0344）；600_s42 未校正 0.0432 但 9重 0.2160；600_s101 属噪声（p=0.8138）；静态分级合并长度增益不显著（p=0.3658），故为主要由大库驱动的点估计分解。", C_GREEN, 6.80, 4.02),
    ]
    for q, a, col, qx, qy in qa14:
        add_card(s12, Inches(qx), Inches(qy), Inches(5.98), Inches(2.68), q, title_color=col, top_stripe=col)
        add_textbox(s12, Inches(qx + 0.22), Inches(qy + 0.62), Inches(5.54), Inches(1.88),
                    a, font_size=12.2, color=C_TEXT, line_spacing=1.34)
    s12.notes_slide.notes_text_frame.text = "答辩备用页 A（Q1–Q4），对应 step3_presentation.md 第三节。"

    # ---- Slide 13: Appendix B - Q&A Q5-Q7 ----
    s13 = prs.slides.add_slide(blank)
    add_header_footer(
        s13, "附录 B：高频答辩 Q&A（Q5 – Q7）与共识归档", "答辩备查  ·  附录 B",
        "13 / 13", "三方审稿共识：review_round2.md（DeepSeek-V4.1-Flash + Qwen4-35B-A3B，全部 6/6 AGREE）"
    )
    qa57 = [
        ("Q5：固定词库会不会低估本程序？",
         "是的。自动玩家不会记住机器刚打出的新词和复盘答案，实验展现的仅是“匹配已有词汇 + 避弱项”的保守下界。系统支持通过 D1 保存真实对局日志，后续可用留存数据验证长期学习曲线。", C_BLUE, 0.55),
        ("Q6：为什么不用大模型直接接龙？",
         "对应 L11 p40 四大标准：① 零幻觉（100% 真实词条与拼音/声调）；② 离线毫秒级响应；③ 无按 Token 计费的云端推理成本（755 KB 单文件可免费静态托管）；④ 可解释可复现。若未来加释义讲解，可 RAG 外挂辞典（L14 p29）。", C_GREEN, 4.69),
        ("Q7：合并 35 局样本 15:10:10 不均衡是否影响结论？",
         "已显式声明：合并检验仅作汇总参考，主证据以分库 9 重 Holm 为准。原因：① 组内共享词库且 ours PF 跨局持久化（非严格 i.i.d.）；② 1,000 词占 ours 总条数 59.0%；③ 单种子。后续可补 ≥3 种子 × 30 局与混合效应模型。", C_AMBER, 8.83),
    ]
    for q, a, col, qx in qa57:
        add_card(s13, Inches(qx), Inches(1.15), Inches(3.95), Inches(4.05), q, title_color=col, top_stripe=col)
        add_textbox(s13, Inches(qx + 0.22), Inches(1.88), Inches(3.51), Inches(3.05),
                    a, font_size=12.4, color=C_TEXT, line_spacing=1.38)

    # Bottom consensus verification strip
    add_rect(s13, Inches(0.55), Inches(5.48), Inches(12.23), Inches(1.25), fill=C_SOFT_GREEN, border=C_GREEN, border_pt=1.1, rounded=True)
    add_textbox(s13, Inches(0.80), Inches(5.60), Inches(11.73), Inches(0.32),
                "✅  三方模型审稿共识已归档（Round 2 · 6/6 VERDICT: AGREE）", font_size=13.5, color=C_GREEN, bold=True)
    add_textbox(s13, Inches(0.80), Inches(5.96), Inches(11.73), Inches(0.62),
                "Step 1（原理与 70 页引用）：DeepSeek/Qwen AGREE   ·   "
                "Step 2（基线与 5,021 手实测）：DeepSeek/Qwen AGREE   ·   "
                "Step 3（PPT/口播/Q&A）：DeepSeek/Qwen AGREE\n"
                "评审记录：report/reviews/review_round1.md · review_round2.md   ｜   仓库：https://github.com/Nan-43/cyjl",
                font_size=9.7, color=C_TEXT, line_spacing=1.42)
    s13.notes_slide.notes_text_frame.text = "答辩备用页 B（Q5–Q7）与三方共识归档摘要。"

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[生成] {OUT_PPTX} ({len(prs.slides)} slides, {OUT_PPTX.stat().st_size:,} bytes)")
    return OUT_PPTX


if __name__ == "__main__":
    build_deck()
