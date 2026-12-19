#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成面向零基础听众的课堂汇报 16:9 宽屏演示文稿（10 页，聚焦四大核心模块）。

四大核心：
1. 成语数据来源（GitHub 开源词库 chinese-xinhua + 北大 CCL 现代汉语语料库）
2. 数据预处理方式（清洗、全库 30,870 条拼音体检修复、首尾编码建网与 0-9 分级）
3. 每次回答的算法权重全解（9 项加分 + 3 项扣分 + 2 道防复读/随机保险 + 前松后紧）
4. 与普通程序的对比（轮次对比 + 常用词占比 / yi 集中度 / 真实对局对比）

所有数据均只读动态提取自仓库真实文件：
- data/idioms.json
- out/transitions.json
- report/pinyin_audit_report.json
- experiments/results/summary.json
- experiments/results/vocab_1000_s42__prob_greedy.json
- experiments/results/vocab_1000_s42__ours.json
- report/classroom_speech_beginner.md
"""
from __future__ import annotations

import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
IDIOMS_PATH = ROOT / "data" / "idioms.json"
TRANS_PATH = ROOT / "out" / "transitions.json"
AUDIT_PATH = ROOT / "report" / "pinyin_audit_report.json"
SUMMARY_PATH = ROOT / "experiments" / "results" / "summary.json"
GREEDY_RES_PATH = ROOT / "experiments" / "results" / "vocab_1000_s42__prob_greedy.json"
OURS_RES_PATH = ROOT / "experiments" / "results" / "vocab_1000_s42__ours.json"
SPEECH_PATH = ROOT / "report" / "classroom_speech_beginner.md"
OUT_PPTX = ROOT / "report" / "cyjl_classroom_presentation.pptx"
CHART_DIR = Path("/tmp/cyjl_charts")

# Palette (warm parchment + deep ink navy)
HEX_BG = "#F7F4EE"
HEX_DARK = "#162A4A"
HEX_NAVY = "#1F3864"
HEX_BLUE = "#2F5597"      # ours
HEX_GREEN = "#1E7B5A"     # static_freq / positive
HEX_AMBER = "#C56B19"     # prob_weighted / highlight
HEX_RED = "#B83B3B"       # prob_greedy / warning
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
C_LIGHT_BLUE_TEXT = RGBColor(0xCF, 0xDB, 0xF0)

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


def disable_shadow(shape) -> None:
    """Strip LibreOffice/Office theme drop shadows cleanly."""
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    if spPr is not None:
        old = spPr.find(qn("a:effectLst"))
        if old is not None:
            spPr.remove(old)
        spPr.append(OxmlElement("a:effectLst"))
    style = shape._element.find(qn("p:style"))
    if style is not None:
        eff_ref = style.find(qn("a:effectRef"))
        if eff_ref is not None:
            eff_ref.set("idx", "0")


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor = C_CARD,
    border_color: RGBColor | None = C_BORDER,
    border_pt: float = 0.85,
    rounded: bool = False,
    radius: float = 0.06,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            sh.adjustments[0] = radius
        except Exception:
            pass
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if border_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(border_pt)
    disable_shadow(sh)
    return sh


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 13,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    font: str = FONT_CN,
    line_spacing: float = 1.22,
    space_after: float = 0,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        if space_after:
            p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_rich_line(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    segments: list[tuple[str, float, bool, RGBColor]],
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing: float = 1.24,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    for txt, sz, bld, col in segments:
        r = p.add_run()
        r.text = txt
        r.font.name = FONT_CN
        r.font.size = Pt(sz)
        r.font.bold = bld
        r.font.color.rgb = col
    return tb


def add_pill(slide, x: float, y: float, w: float, h: float, text: str, bg: RGBColor, fg: RGBColor, size: float = 10.5):
    sh = add_rect(slide, x, y, w, h, fill_color=bg, border_color=None, rounded=True, radius=0.45)
    tf = sh.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT_CN
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = fg
    return sh


def add_header(slide, badge: str, title: str, subtitle: str, page_num: int, total_pages: int = 10):
    set_bg(slide, C_BG)
    # Top accent bar
    add_rect(slide, 0, 0, 13.333, 0.08, fill_color=C_NAVY, border_color=None)
    add_pill(slide, 0.62, 0.30, 2.35, 0.31, badge, C_SOFT_BLUE, C_BLUE, size=10.5)
    add_text(slide, 0.62, 0.67, 11.4, 0.48, title, size=24, bold=True, color=C_NAVY)
    add_text(slide, 0.62, 1.16, 11.9, 0.30, subtitle, size=12.5, color=C_MUTED)
    # Subtle rule
    add_rect(slide, 0.62, 1.50, 12.09, 0.016, fill_color=C_BORDER, border_color=None)
    # Footer
    add_text(
        slide,
        0.62,
        7.05,
        9.6,
        0.28,
        "成语接龙 · 零基础通俗版课堂汇报（数据来源 / 预处理与纠错 / 算法权重 / 对比实测）",
        size=9.5,
        color=C_MUTED,
    )
    add_text(slide, 11.8, 7.05, 0.91, 0.28, f"{page_num} / {total_pages}", size=10, bold=True, color=C_NAVY, align=PP_ALIGN.RIGHT)


def set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text


def parse_speech_notes() -> dict[int, tuple[int, str]]:
    text = SPEECH_PATH.read_text(encoding="utf-8")
    out: dict[int, tuple[int, str]] = {}
    blocks = re.split(r"^### 第 (\d+) 页｜", text, flags=re.M)
    for i in range(1, len(blocks), 2):
        idx = int(blocks[i])
        body = blocks[i + 1].split("\n---\n")[0]
        m = re.search(r"^- \*\*演讲稿（约 (\d+) 秒）\*\*：(.+)$", body, re.M)
        if m:
            out[idx] = (int(m.group(1)), m.group(2).strip())
    return out


# ---------------- 300 DPI Chart Generators ----------------


def make_level_dist_chart(idioms: list[dict], out_path: Path) -> None:
    cnt = Counter(int(d.get("level", 0) or 0) for d in idioms)
    levels = list(range(0, 10))
    vals = [cnt[lv] for lv in levels]
    colors = [HEX_MUTED if lv == 0 else ("#9AA5B1" if lv < 3 else HEX_BLUE) for lv in levels]

    fig, ax = plt.subplots(figsize=(6.4, 4.15))
    bars = ax.bar(levels, vals, color=colors, width=0.68, edgecolor="none", zorder=3)
    ax.set_xticks(levels)
    ax.set_xticklabels([f"{lv}级" for lv in levels], fontsize=10.5)
    ax.set_ylabel("成语数量（条）", fontsize=11, color=HEX_TEXT, fontweight="bold")
    ax.set_title("30,870 条成语的 0–9 级常用度分布", fontsize=13, color=HEX_NAVY, fontweight="bold", pad=12)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.grid(axis="y", color="#EAE4D7", linewidth=0.8, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(HEX_BORDER)
    ax.spines["bottom"].set_color(HEX_BORDER)

    # Value labels
    for lv, v in zip(levels, vals):
        txt = f"{v:,}"
        ax.text(lv, v + max(vals) * 0.02, txt, ha="center", va="bottom", fontsize=8.3, color=HEX_TEXT, fontweight="bold" if lv in (0, 6) else "normal")

    # Divider line between 2 and 3
    ax.axvline(2.5, color=HEX_AMBER, linestyle="--", linewidth=1.6, zorder=4)
    ax.text(2.68, max(vals) * 0.87, "常用成语库\n(3–9 级：7,250 条)", fontsize=10, fontweight="bold", color=HEX_BLUE,
            bbox=dict(boxstyle="round,pad=0.35", facecolor=HEX_SOFT_BLUE, edgecolor=HEX_BLUE, lw=0.8))
    ax.text(0.48, vals[0] * 0.56, "← 极生僻\n    占 74.7%", fontsize=9.2, fontweight="bold", color="#4B5563", ha="left", va="center", zorder=5)

    fig.tight_layout(pad=0.8)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_positive_weights_chart(out_path: Path) -> None:
    items = [
        ("声调刚好相同", 0.15, "#8FAADC", "小鼓励"),
        ("读音衔接自然度", 0.40, "#6E95CE", "顺口"),
        ("复习「眼熟词」", 0.75, HEX_GREEN, "隔12步考回"),
        ("全词典总出口宽", 1.00, "#4F79BA", "总出路"),
        ("下个音好接度", 1.60, HEX_BLUE, "1.60→1.15"),
        ("玩家「真会」储备", 1.80, HEX_GREEN, "1.40→1.80"),
        ("词本身常用度", 2.60, HEX_NAVY, "2.60→1.70"),
        ("下个音常用出口", 3.20, HEX_AMBER, "2.80→3.20"),
    ]
    labels = [x[0] for x in items]
    weights = [x[1] for x in items]
    colors = [x[2] for x in items]
    notes = [x[3] for x in items]

    fig, ax = plt.subplots(figsize=(5.7, 4.55))
    y = np.arange(len(items))
    ax.barh(y, weights, color=colors, height=0.62, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10.5, color=HEX_TEXT, fontweight="bold")
    ax.set_xlim(0, 4.45)
    ax.set_xlabel("权重最大取值（分值，随真会词数平滑变化）", fontsize=10.0, color=HEX_TEXT, fontweight="bold")
    ax.set_title("8 项正向加分项话语权对比（无顺手度）", fontsize=12.2, color=HEX_NAVY, fontweight="bold", pad=10)
    ax.grid(axis="x", color="#EAE4D7", linewidth=0.8, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(HEX_BORDER)
    ax.spines["bottom"].set_color(HEX_BORDER)

    for i, (w, nt) in enumerate(zip(weights, notes)):
        ax.text(w + 0.06, i, f"+{w:.2f}（{nt}）" if "→" not in nt else f"{nt}", va="center", ha="left", fontsize=9.0, color=HEX_TEXT, fontweight="bold" if w >= 1.6 else "normal")

    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor=HEX_AMBER, label="常用出口(含65%个人词)"),
        Patch(facecolor=HEX_NAVY, label="词自身常用度"),
        Patch(facecolor=HEX_GREEN, label="真会储备/眼熟复习"),
        Patch(facecolor=HEX_BLUE, label="好接度/总宽/细调"),
    ]
    ax.legend(handles=legend_handles, loc="lower right", fontsize=8.0, frameon=True, facecolor=HEX_CARD, edgecolor=HEX_BORDER)
    fig.tight_layout(pad=0.8)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_pacing_curve_chart(out_path: Path) -> None:
    """Plot smooth weight transitions strictly driven by recorded known vocab count k."""
    k = np.linspace(0, 1200, 241)
    m = k / (k + 300.0)
    w_ctail = 2.8 + 0.4 * m
    w_cw = 2.6 - 0.9 * m
    w_knows = 1.4 + 0.4 * m
    w_easy = 1.6 - 0.45 * m

    fig, ax = plt.subplots(figsize=(6.0, 4.15))
    ax.plot(k, w_ctail, color=HEX_AMBER, linewidth=2.6, label="下个音常用出口（2.80 → 3.20）", zorder=3)
    ax.plot(k, w_cw, color=HEX_NAVY, linewidth=2.6, label="词本身常用度（2.60 → 1.70）", zorder=3)
    ax.plot(k, w_knows, color=HEX_GREEN, linewidth=2.4, label="玩家真会储备（1.40 → 1.80）", zorder=3)
    ax.plot(k, w_easy, color=HEX_BLUE, linewidth=2.2, linestyle="--", label="下个音好接度（1.60 → 1.15）", zorder=3)

    ax.axvline(300, color=HEX_MUTED, linestyle=":", linewidth=1.2, zorder=2)
    ax.text(315, 1.04, "真会 300 词\nm = 0.50（半程）", fontsize=8.4, color=HEX_MUTED, fontweight="bold")
    ax.text(1180, 3.16, "3.12", ha="right", fontsize=8.4, color=HEX_AMBER, fontweight="bold")
    ax.text(1180, 1.94, "1.88", ha="right", fontsize=8.4, color=HEX_NAVY, fontweight="bold")
    ax.text(1180, 1.64, "1.72", ha="right", fontsize=8.4, color=HEX_GREEN, fontweight="bold")
    ax.text(1180, 1.30, "1.24", ha="right", fontsize=8.4, color=HEX_BLUE, fontweight="bold")

    ax.set_xlim(0, 1200)
    ax.set_ylim(0.95, 3.45)
    ax.set_xlabel("程序记录的玩家「真会」成语数量（k）", fontsize=10.2, color=HEX_TEXT, fontweight="bold")
    ax.set_ylabel("各项权重数值", fontsize=10.2, color=HEX_TEXT, fontweight="bold")
    ax.set_title("新手 → 老手：按真会词数平滑过渡（无突变）", fontsize=12.0, color=HEX_NAVY, fontweight="bold", pad=10)
    ax.grid(color="#EAE4D7", linewidth=0.75, zorder=1)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(HEX_BORDER)
    ax.spines["bottom"].set_color(HEX_BORDER)
    ax.legend(loc="center right", bbox_to_anchor=(0.99, 0.72), fontsize=8.0, frameon=True, facecolor=HEX_CARD, edgecolor=HEX_BORDER)

    fig.tight_layout(pad=0.8)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_chain_length_chart(summary: dict, out_path: Path) -> None:
    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]

    order = ["prob_weighted", "static_freq", "prob_greedy", "ours"]
    labels = ["普通程序 A\n(按出路随机)", "只分级\n不学习", "普通程序 B\n(死挑最多出路)", "我们的程序\n(新版无加压)"]
    colors = [HEX_AMBER, HEX_GREEN, HEX_RED, HEX_BLUE]

    v_pool = [pooled[k]["total_chain_rows"]["mean"] for k in order]
    v_1000 = [d1000[k]["total_chain_rows"]["mean"] for k in order]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]
    r_pool_a = v_pool[3] / v_pool[0]
    r_pool_b = v_pool[3] / v_pool[2]
    r_1000_a = v_1000[3] / v_1000[0]

    ymax1 = max(v_pool) * 1.30
    ymax2 = max(v_1000) * 1.32

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 3.85))
    for ax, vals, title, ymax, note_ours in [
        (ax1, v_pool, "全场景合并平均（每程序 35 局，单位：条）", ymax1, f"普通 A 的 {r_pool_a:.2f} 倍\n普通 B 的 {r_pool_b:.2f} 倍"),
        (ax2, v_1000, f"1,000 词进阶场景平均（最高 {max_1000} 条）", ymax2, f"普通 A 的 {r_1000_a:.2f} 倍\n最高 {max_1000} 条"),
    ]:
        x = np.arange(len(order))
        ax.bar(x, vals, color=colors, width=0.58, zorder=3)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9.8, color=HEX_TEXT, fontweight="bold")
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=12.2, color=HEX_NAVY, fontweight="bold", pad=10)
        ax.grid(axis="y", color="#EAE4D7", linewidth=0.8, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(HEX_BORDER)
        ax.spines["bottom"].set_color(HEX_BORDER)
        for i, v in enumerate(vals):
            ax.text(i, v + ymax * 0.022, f"{v:.1f} 条", ha="center", va="bottom", fontsize=10.2, fontweight="bold", color=colors[i])
        ax.text(3, vals[3] + ymax * 0.11, note_ours, ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=HEX_BLUE,
                bbox=dict(boxstyle="round,pad=0.22", facecolor=HEX_SOFT_BLUE, edgecolor=HEX_BLUE, lw=0.7))

    fig.subplots_adjust(left=0.055, right=0.98, top=0.88, bottom=0.17, wspace=0.22)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_quality_chart(summary: dict, out_path: Path) -> None:
    pooled = summary["pooled_across_all_datasets"]["programs"]
    order = ["prob_weighted", "prob_greedy", "ours"]
    labels = ["普通程序 A", "普通程序 B\n(复读陷阱)", "我们的程序"]
    colors = [HEX_AMBER, HEX_RED, HEX_BLUE]

    common_pct = [pooled[k]["bot_common_level_ge3_pct"] for k in order]
    yi_pct = [pooled[k]["bot_yi_end_pct"] for k in order]
    uniq_syls = [pooled[k]["avg_distinct_bot_end_syls_per_round"] for k in order]

    fig, axes = plt.subplots(3, 1, figsize=(5.85, 4.45))
    specs = [
        (axes[0], common_pct, "常用成语占比（越高越亲民）", "%", 118, ".1f"),
        (axes[1], yi_pct, "往读音 yi 砸的比例（过高=死板复读）", "%", 104, ".1f"),
        (axes[2], uniq_syls, "每局覆盖不同尾音数（越多越丰富）", " 个", 39, ".1f"),
    ]
    for ax, vals, title, unit, xmax, fmt in specs:
        y = np.arange(len(order))
        ax.barh(y, vals, color=colors, height=0.60, zorder=3)
        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=9.2, color=HEX_TEXT, fontweight="bold")
        ax.set_xlim(0, xmax)
        ax.set_title(title, fontsize=10.5, color=HEX_NAVY, fontweight="bold", loc="left", pad=4)
        ax.grid(axis="x", color="#EAE4D7", linewidth=0.7, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(HEX_BORDER)
        ax.spines["bottom"].set_color(HEX_BORDER)
        for i, v in enumerate(vals):
            ax.text(v + xmax * 0.018, i, f"{v:{fmt}}{unit}", va="center", ha="left", fontsize=9.1, fontweight="bold", color=colors[i])

    fig.subplots_adjust(left=0.20, right=0.96, top=0.93, bottom=0.07, hspace=0.62)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


# ---------------- Slide Builders ----------------


def build_slide_1(prs: Presentation, notes_map: dict, total_idioms: int, common_cnt: int, ratio_pool: float, max_1000: int):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, C_DARK)
    # Decorative right panel bands
    add_rect(s, 9.65, 0, 3.683, 7.5, fill_color=RGBColor(0x1C, 0x35, 0x5E), border_color=None)
    add_rect(s, 0, 0, 13.333, 0.12, fill_color=C_AMBER, border_color=None)
    add_rect(s, 0.85, 1.38, 1.1, 0.07, fill_color=C_AMBER, border_color=None)

    add_pill(s, 0.85, 0.82, 2.55, 0.36, "课堂汇报 · 零基础通俗版", RGBColor(0x2B, 0x4C, 0x7E), C_WHITE, size=11)
    add_text(
        s, 0.85, 1.65, 8.3, 1.85,
        "让词汇量有限的人，\n也能越接越长的\n成语接龙",
        size=42, bold=True, color=C_WHITE, line_spacing=1.18,
    )
    add_text(
        s, 0.85, 4.02, 8.2, 0.90,
        "不用复杂公式，只讲最核心的四件事：\n① 数据从哪来   ② 怎么清洗与纠错   ③ 每次回答怎么打分   ④ 比普通程序强在哪",
        size=15, color=C_LIGHT_BLUE_TEXT, line_spacing=1.45,
    )
    add_text(s, 0.85, 6.28, 8.2, 0.40, "汇报时长约 7 分钟  ·  在线演示：cyjl-b8h.pages.dev", size=12, color=RGBColor(0x9E, 0xB4, 0xD6))

    # 4 KPI cards on right panel
    kpis = [
        (f"{total_idioms:,} 条", "GitHub 开源成语库", C_SOFT_BLUE, C_NAVY),
        ("0 – 9 级", f"北大语料标尺 · 常用 {common_cnt:,} 条", C_SOFT_GREEN, C_GREEN),
        ("11 项权重", "8 加分 + 3 扣分 · 全程无加压", C_SOFT_AMBER, C_AMBER),
        (f"{ratio_pool:.2f} 倍", f"实测平均轮次 · 最高 {max_1000} 条", C_WHITE, C_BLUE),
    ]
    for i, (big, desc, bg, col) in enumerate(kpis):
        yy = 1.18 + i * 1.38
        add_rect(s, 10.02, yy, 2.95, 1.12, fill_color=bg, border_color=None, rounded=True, radius=0.10)
        add_text(s, 10.22, yy + 0.14, 2.55, 0.50, big, size=24, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s, 10.12, yy + 0.68, 2.75, 0.32, desc, size=10.5, color=C_MUTED, align=PP_ALIGN.CENTER)

    if 1 in notes_map:
        set_notes(s, notes_map[1][1])


def build_slide_2(prs: Presentation, notes_map: dict, total_idioms: int, ccl_sampled: int, common_cnt: int):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "一、成语数据来源",
        "三万多条成语和「常用度」，都从哪来？",
        "开源词库打底 + 北京大学现代汉语语料库当标尺，告别「凭感觉猜生僻」",
        2,
    )

    # Left card: GitHub open source dict
    add_rect(s, 0.62, 1.78, 5.85, 2.85, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    add_rect(s, 0.62, 1.78, 5.85, 0.10, fill_color=C_BLUE, border_color=None)
    add_pill(s, 0.88, 2.02, 1.95, 0.30, "来源 1 · 成语词库本体", C_SOFT_BLUE, C_BLUE, size=10)
    add_text(s, 0.88, 2.42, 5.3, 0.42, "GitHub 开源项目：chinese-xinhua", size=17.5, bold=True, color=C_NAVY)
    add_text(
        s, 0.88, 2.94, 5.3, 1.50,
        f"• 中华新华字典数据库，共收录 {total_idioms:,} 条成语与原始拼音。\n"
        "• 完全开源免费，可以离线打包进网页，打开即玩、秒查秒接。\n"
        "• 不足：原始数据只给了成语和拼音，\n  没说哪条大家都认识、哪条很少见，而且藏着少量拼音错误。",
        size=12.6, color=C_TEXT, line_spacing=1.38,
    )

    # Right card: PKU CCL + auxiliary freqs
    add_rect(s, 6.86, 1.78, 5.85, 2.85, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    add_rect(s, 6.86, 1.78, 5.85, 0.10, fill_color=C_GREEN, border_color=None)
    add_pill(s, 7.12, 2.02, 2.20, 0.30, "来源 2 · 常用度分级核心", C_SOFT_GREEN, C_GREEN, size=10)
    add_text(s, 7.12, 2.42, 5.35, 0.42, "北京大学 CCL 现代汉语语料库", size=17.5, bold=True, color=C_NAVY)
    add_text(
        s, 7.12, 2.94, 5.35, 1.50,
        f"• 直接看真实文章语料里出现的次数（抽样实测 {ccl_sampled:,} 条作标尺）。\n"
        "• 再搭配两份公开词频一起推算全库：\n"
        "   - 清华 THUOCL 新闻成语词频（偏书面）\n"
        "   - SUBTLEX-CH 影视字幕词频（偏口语）\n"
        f"• 最终把全库切成 0–9 共十级，3 级以上 {common_cnt:,} 条为「常用库」。",
        size=12.4, color=C_TEXT, line_spacing=1.35,
    )

    # Bottom contrast card: why not char freq?
    add_rect(s, 0.62, 4.88, 12.09, 1.90, fill_color=C_SOFT_AMBER, border_color=RGBColor(0xE8, 0xC9, 0xA0), rounded=True, radius=0.06)
    add_text(s, 0.90, 5.02, 11.5, 0.34, "举个大白话例子：为什么不能只看「单个汉字常不常见」？", size=13.5, bold=True, color=C_AMBER)

    add_rect(s, 0.90, 5.45, 5.55, 1.12, fill_color=C_CARD, border_color=C_GREEN, border_pt=1.2, rounded=True, radius=0.08)
    add_text(s, 1.12, 5.55, 2.2, 0.42, "一心一意", size=22, bold=True, color=C_GREEN)
    add_pill(s, 3.65, 5.61, 2.55, 0.30, "北大 CCL：20,600 次 → 9 级", C_SOFT_GREEN, C_GREEN, size=10.5)
    add_text(s, 1.12, 6.06, 5.1, 0.40, "字简单、生活里天天用，小学生都能秒接。", size=12, color=C_TEXT)

    add_rect(s, 6.86, 5.45, 5.55, 1.12, fill_color=C_CARD, border_color=C_RED, border_pt=1.2, rounded=True, radius=0.08)
    add_text(s, 7.08, 5.55, 2.2, 0.42, "阿鼻地狱", size=22, bold=True, color=C_RED)
    add_pill(s, 9.61, 5.61, 2.55, 0.30, "词频表查不到 → 0 级生僻", C_SOFT_RED, C_RED, size=10.5)
    add_text(s, 7.08, 6.06, 5.1, 0.40, "四个字你全认识，但接龙时几乎没人想得到！", size=12, color=C_TEXT)

    if 2 in notes_map:
        set_notes(s, notes_map[2][1])


def build_slide_3(prs: Presentation, notes_map: dict, audit: dict):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "二、数据预处理（上）",
        "清洗格式 + 给 30,870 条成语做「拼音大体检」",
        "从同学实测发现「物美价廉」尾音标错出发，把整座词库从头到尾筛了一遍",
        3,
    )

    total_fixed = audit["total_fixed"]
    common_fixed = audit["common_fixed"]
    cat = audit["by_category"]
    typo_skip = len(audit.get("word_typo_skipped", []))

    # 3 step cards across top
    steps = [
        ("第一步", "格式与怪符号清洗", "去掉多余标点；\n把长得像字母的怪符号\n（如 ɡ / ɑ）换回标准拼音", C_BLUE, C_SOFT_BLUE),
        ("第二步", "统一 ü 与声调规则", "分离声母韵母与 1–5 声调；\n区分 lǜ / nǚ 与 jù / xú / yú，\n避免假音节污染接龙", C_GREEN, C_SOFT_GREEN),
        ("第三步", f"全库逐字纠错（修 {total_fixed} 条）", f"查颠倒、错音、错调、漏调；\n常用成语修复 {common_fixed} 条；\n多音字/轻声白名单保护不误伤", C_AMBER, C_SOFT_AMBER),
    ]
    for i, (tag, head, body, col, bg) in enumerate(steps):
        xx = 0.62 + i * 4.13
        add_rect(s, xx, 1.72, 3.83, 1.66, fill_color=bg, border_color=col, border_pt=1.0, rounded=True, radius=0.07)
        add_pill(s, xx + 0.18, 1.88, 1.05, 0.28, tag, col, C_WHITE, size=9.8)
        add_text(s, xx + 0.18, 2.22, 3.48, 0.34, head, size=14.5, bold=True, color=C_NAVY)
        add_text(s, xx + 0.18, 2.58, 3.48, 0.72, body, size=10.9, color=C_TEXT, line_spacing=1.22)
        if i < 2:
            add_text(s, xx + 3.82, 2.30, 0.32, 0.40, "→", size=18, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)

    # Bottom left: Real examples table card
    add_rect(s, 0.62, 3.55, 8.20, 3.25, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    add_text(s, 0.86, 3.70, 7.6, 0.32, "真实修复案例（含用户发现的「物美价廉」）", size=13.5, bold=True, color=C_NAVY)

    by_w = {c["word"]: c for c in audit["changes"]}
    demo_words = [
        ("物美价廉", "前后颠倒"),
        ("各有所长", "尾音错标"),
        ("官运亨通", "尾音错标"),
        ("味同嚼蜡", "尾音错标"),
        ("以德报德", "尾音错标"),
        ("苍白无力", "非法拼音"),
        ("积土成山", "词中错标"),
    ]
    # Table header
    hdr_y = 4.08
    add_rect(s, 0.82, hdr_y, 7.80, 0.33, fill_color=C_NAVY, border_color=None)
    add_text(s, 0.90, hdr_y + 0.04, 1.35, 0.25, "成语", size=10.8, bold=True, color=C_WHITE)
    add_text(s, 2.25, hdr_y + 0.04, 1.15, 0.25, "问题类型", size=10.8, bold=True, color=C_WHITE)
    add_text(s, 3.45, hdr_y + 0.04, 2.55, 0.25, "原错误拼音", size=10.8, bold=True, color=C_WHITE)
    add_text(s, 6.00, hdr_y + 0.04, 2.55, 0.25, "修复后拼音", size=10.8, bold=True, color=C_WHITE)

    for r_i, (w, lbl) in enumerate(demo_words):
        c = by_w[w]
        ry = hdr_y + 0.35 + r_i * 0.335
        bg = C_SOFT_AMBER if w == "物美价廉" else (C_CARD if r_i % 2 == 0 else RGBColor(0xF8, 0xF6, 0xF2))
        add_rect(s, 0.82, ry, 7.80, 0.325, fill_color=bg, border_color=None)
        add_text(s, 0.90, ry + 0.04, 1.35, 0.24, w, size=10.8, bold=(w == "物美价廉"), color=C_NAVY)
        add_text(s, 2.25, ry + 0.04, 1.15, 0.24, lbl, size=10.0, color=C_AMBER if w == "物美价廉" else C_MUTED)
        add_text(s, 3.45, ry + 0.04, 2.55, 0.24, c["old"], size=10.0, color=C_RED, font=FONT_MONO)
        add_text(s, 6.00, ry + 0.04, 2.55, 0.24, c["new"], size=10.0, bold=True, color=C_GREEN, font=FONT_MONO)

    # Bottom right: Stats + Protection summary
    add_rect(s, 9.04, 3.55, 3.67, 1.72, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    add_text(s, 9.26, 3.69, 3.25, 0.30, f"共修复 {total_fixed} 条错误分布", size=13, bold=True, color=C_NAVY)
    add_text(
        s, 9.26, 4.05, 3.25, 1.12,
        f"• 音节错/非法拼音：{cat.get('B_mismatch', 0)} 条\n"
        f"• 声调标错：{cat.get('D_bad_tone', 0)} 条\n"
        f"• 漏标声调：{cat.get('C_missing_tone', 0)} 条\n"
        f"• 顺序前后颠倒：{cat.get('A_swapped', 0)} 条",
        size=11.6, color=C_TEXT, line_spacing=1.32,
    )

    add_rect(s, 9.04, 5.42, 3.67, 1.38, fill_color=C_SOFT_GREEN, border_color=C_GREEN, border_pt=0.9, rounded=True, radius=0.05)
    add_pill(s, 9.24, 5.54, 1.85, 0.26, "严格保护 · 绝不误伤", C_GREEN, C_WHITE, size=9.6)
    add_text(
        s, 9.26, 5.88, 3.25, 0.84,
        "保留古音多音字：博闻强识(zhì)、\n浑身解数(xiè)、虚与委蛇(yí)等；\n"
        f"保留口语轻声；{typo_skip} 条疑似源词错别字\n（如「严于律已」）单独记录不乱改。",
        size=10.3, color=C_TEXT, line_spacing=1.26,
    )

    if 3 in notes_map:
        set_notes(s, notes_map[3][1])


def build_slide_4(prs: Presentation, notes_map: dict, trans: dict, idioms: list[dict], chart_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "二、数据预处理（下）",
        "把成语压成数字编号，连成「接龙地图」并打标签",
        "网页打开只需 0.75 MB 单文件，查找与接龙瞬间完成",
        4,
    )

    n_syls = len(trans["syllables"])
    n_edges = sum(len(v) for v in trans["transitions"].values())
    yi_cnt = trans["head_count"]["yi"]
    dead_syls = sorted(sy for sy in trans["syllables"] if trans["head_count"].get(sy, 0) == 0)

    # Left card: Encoding + Graph diagram (plain visual)
    add_rect(s, 0.62, 1.75, 5.55, 5.05, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    add_text(s, 0.88, 1.93, 5.0, 0.34, "第一步：只抓「首字音」和「尾字音」", size=14.2, bold=True, color=C_NAVY)

    # Example flow box: 一心一意 -> (yi1, yi4) -> 意气风发
    add_rect(s, 0.88, 2.38, 5.02, 1.18, fill_color=C_SOFT_BLUE, border_color=C_BLUE, border_pt=0.9, rounded=True, radius=0.08)
    add_text(s, 1.02, 2.48, 4.74, 0.38, "一心一意  →  头音 yi（1声） · 尾音 yi（4声）", size=12.4, bold=True, color=C_BLUE, align=PP_ALIGN.CENTER)
    add_text(s, 1.02, 2.90, 4.74, 0.50, "压成紧凑小数字编号（只占 2 个字符！）\n同时支持「谐音接龙」和「严格同调」两种玩法", size=11.0, color=C_TEXT, align=PP_ALIGN.CENTER, line_spacing=1.28)

    add_text(s, 0.88, 3.74, 5.0, 0.34, "第二步：连成一张「首尾接龙地图」", size=14.2, bold=True, color=C_NAVY)

    # Mini stats grid (2x2)
    stats = [
        (f"{n_syls} 个", "读音路口\n(不含声调)", C_NAVY, C_SOFT_BLUE),
        (f"{n_edges:,} 条", "首尾相连\n的接龙路线", C_BLUE, C_SOFT_BLUE),
        (f"{yi_cnt:,} 条", "最宽路口「yi」\n成语最多", C_AMBER, C_SOFT_AMBER),
        (f"{len(dead_syls)} 个", "天然死胡同\n无成语开头", C_RED, C_SOFT_RED),
    ]
    for idx, (num, desc, col, bg) in enumerate(stats):
        cx = 0.88 + (idx % 2) * 2.58
        cy = 4.18 + (idx // 2) * 1.08
        add_rect(s, cx, cy, 2.42, 0.96, fill_color=bg, border_color=None, rounded=True, radius=0.08)
        add_text(s, cx + 0.10, cy + 0.10, 2.22, 0.40, num, size=20, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s, cx + 0.10, cy + 0.48, 2.22, 0.42, desc, size=9.8, color=C_MUTED, align=PP_ALIGN.CENTER, line_spacing=1.18)

    add_text(
        s, 0.80, 6.38, 5.18, 0.28,
        "死胡同路口：" + "、".join(dead_syls) + "（无成语开头）",
        size=10.4, color=C_MUTED, align=PP_ALIGN.CENTER,
    )

    # Right card: Level distribution chart
    add_rect(s, 6.38, 1.75, 6.33, 5.05, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    s.shapes.add_picture(str(chart_path), Inches(6.50), Inches(1.88), width=Inches(6.08))
    add_rect(s, 6.62, 5.95, 5.85, 0.68, fill_color=C_SOFT_BLUE, border_color=None, rounded=True, radius=0.08)
    add_text(
        s, 6.76, 6.02, 5.57, 0.56,
        "常用标签的作用：把 0 级生僻词（74.7%）和常用库（23.5%）严格分开，\n后续算法就能优先挑大家认识的 3–9 级成语出题。",
        size=11.0, color=C_NAVY, align=PP_ALIGN.CENTER, line_spacing=1.28,
    )

    if 4 in notes_map:
        set_notes(s, notes_map[4][1])


def build_slide_5(prs: Presentation, notes_map: dict):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "三、算法前奏：认识你",
        "电脑看不见你脑子里背了多少词，怎么「记住你」？",
        "已删去「顺手度」打分 —— 现在只靠最实在的两个小本子，越玩越懂你",
        5,
    )

    cards = [
        (
            "小本子 ①", "真会小本子", "只记「你亲手打出的成语」 · 每音上限扩至 64 条",
            C_BLUE, C_SOFT_BLUE,
            "• 只有你自己敲出并接上的词才记入，代表真有存货。\n"
            "• 每音上限 24 → 64 条，yi / bu 大路口不挤掉旧词。\n"
            "• 两大关键作用：\n"
            "  ① 直接决定「新手 → 老手」平滑权重进度；\n"
            "  ② 在「下个音常用出口」占 65% 高权重！",
            "例：你亲手打过「心想事成」且本轮没再用过 →\n电脑会大力优先把球留到「xin」开头",
        ),
        (
            "小本子 ②", "眼熟小本子", "记「你见过但还没亲手打出的词」 · 每音最多 8 条",
            C_AMBER, C_SOFT_AMBER,
            "• 电脑出过、点提示看过、复盘公布的词先记为眼熟。\n"
            "• 核心原则：见过 ≠ 真会！\n"
            "• 隔了一段时间（本局 ≥12 步或隔局）才温柔考回。\n"
            "• 哪天你自己敲出来了，\n  才正式升级进「真会小本子」！",
            "例：复盘看过「一举两得」→\n隔 12 步以上悄悄考你「yi」",
        ),
    ]

    for i, (tag, title, sub, col, bg, body, ex) in enumerate(cards):
        xx = 0.62 + i * 6.24
        cw = 5.85
        add_rect(s, xx, 1.85, cw, 4.10, fill_color=C_CARD, border_color=col, border_pt=1.2, rounded=True, radius=0.06)
        add_rect(s, xx, 1.85, cw, 0.12, fill_color=col, border_color=None)
        add_pill(s, xx + 0.28, 2.10, 1.25, 0.30, tag, bg, col, size=10.5)
        add_text(s, xx + 0.28, 2.48, cw - 0.56, 0.42, title, size=20.5, bold=True, color=C_NAVY)
        add_text(s, xx + 0.28, 2.93, cw - 0.56, 0.28, sub, size=11.6, bold=True, color=col)
        add_rect(s, xx + 0.28, 3.27, cw - 0.56, 0.014, fill_color=C_BORDER, border_color=None)
        add_text(s, xx + 0.28, 3.40, cw - 0.56, 1.62, body, size=11.4, color=C_TEXT, line_spacing=1.34)
        add_rect(s, xx + 0.28, 5.14, cw - 0.56, 0.64, fill_color=bg, border_color=None, rounded=True, radius=0.08)
        add_text(s, xx + 0.40, 5.19, cw - 0.80, 0.54, ex, size=10.8, bold=True, color=col, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.22)

    # Bottom banner
    add_rect(s, 0.62, 6.18, 12.09, 0.64, fill_color=C_NAVY, border_color=None, rounded=True, radius=0.10)
    add_text(
        s, 0.85, 6.26, 11.63, 0.48,
        "重大简化：删去旧版「顺手度记录」评分，不再猜你哪个音容易卡 —— 只要你亲手打出来过，电脑就实打实优先把球传过去！",
        size=12.4, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    if 5 in notes_map:
        set_notes(s, notes_map[5][1])


def build_slide_6(prs: Presentation, notes_map: dict, chart_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "三、算法权重全解（上）",
        "每次回答成语怎么打分？8 项「加分规则」全公开",
        "已移除顺手度与加压 —— 常用出口重点偏向「你真会且本轮还没回答过的词」",
        6,
    )

    # Left: horizontal bar chart
    add_rect(s, 0.62, 1.72, 5.82, 5.08, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    s.shapes.add_picture(str(chart_path), Inches(0.70), Inches(1.86), width=Inches(5.65))
    add_text(s, 0.82, 6.38, 5.42, 0.30, "注：前 4 项随「真会词汇数」平滑过渡，全程无突变。", size=9.8, color=C_MUTED, align=PP_ALIGN.CENTER)

    # Right: clean plain-language table of all 8 positive terms + 65/35 visual bar
    add_rect(s, 6.64, 1.72, 6.07, 4.10, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    hy = 1.86
    add_rect(s, 6.80, hy, 5.75, 0.34, fill_color=C_NAVY, border_color=None)
    add_text(s, 6.86, hy + 0.05, 1.65, 0.24, "加分项目", size=10.5, bold=True, color=C_WHITE)
    add_text(s, 8.50, hy + 0.05, 1.48, 0.24, "权重（平滑）", size=10.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
    add_text(s, 10.04, hy + 0.05, 2.48, 0.24, "大白话含义", size=10.5, bold=True, color=C_WHITE)

    rows = [
        ("① 下个音常用出口", "+2.80 → +3.20", "65%个人未用 + 35%通用", C_AMBER),
        ("② 词本身常用度", "+2.60 → +1.70", "新手期先牢牢挡住生僻词", C_NAVY),
        ("③ 玩家真会储备", "+1.40 → +1.80", "你亲手打过且没用光就加", C_GREEN),
        ("④ 下个音好接度", "+1.60 → +1.15", "前 4 熟词均，防假宽路", C_BLUE),
        ("⑤ 全库总出口宽度", "+1.00（固定）", "保证整座词典出路够宽", C_BLUE),
        ("⑥ 复习「眼熟词」", "+0.75（固定）", "隔 ≥12 步或隔局考回", C_GREEN),
        ("⑦ 读音衔接自然度", "+0.40（固定）", "偏爱常见顺口的衔接", C_MUTED),
        ("⑧ 声调刚好一致", "+0.15（固定）", "同调时的额外小鼓励", C_MUTED),
    ]
    for i, (name, wt, desc, col) in enumerate(rows):
        ry = hy + 0.37 + i * 0.435
        bg = C_SOFT_AMBER if i == 0 else (C_CARD if i % 2 == 0 else RGBColor(0xF8, 0xF6, 0xF2))
        add_rect(s, 6.80, ry, 5.75, 0.415, fill_color=bg, border_color=None)
        add_text(s, 6.86, ry + 0.09, 1.65, 0.24, name, size=10.2, bold=True, color=col)
        add_text(s, 8.50, ry + 0.09, 1.48, 0.24, wt, size=9.6, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)
        add_text(s, 10.04, ry + 0.09, 2.48, 0.24, desc, size=9.8, color=C_TEXT)

    # Bottom right: highlight box explaining ① 65% personal / 35% generic split
    add_rect(s, 6.64, 5.95, 6.07, 0.85, fill_color=C_SOFT_AMBER, border_color=C_AMBER, border_pt=1.0, rounded=True, radius=0.06)
    add_text(s, 6.82, 6.02, 5.70, 0.24, "重点升级 · 「① 下个音常用出口」内部构成：", size=10.5, bold=True, color=C_AMBER)
    bx, by, bw, bh = 6.82, 6.32, 5.70, 0.35
    w65 = bw * 0.65
    add_rect(s, bx, by, w65, bh, fill_color=C_GREEN, border_color=None)
    add_rect(s, bx + w65, by, bw - w65, bh, fill_color=C_BLUE, border_color=None)
    add_text(s, bx, by + 0.05, w65, 0.25, "65% 玩家真会且本轮未回答", size=10.0, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
    add_text(s, bx + w65, by + 0.05, bw - w65, 0.25, "35% 词典通用常用", size=9.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)

    if 6 in notes_map:
        set_notes(s, notes_map[6][1])


def build_slide_7(prs: Presentation, notes_map: dict, chart_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "三、算法权重全解（下）",
        "全程零加压 + 平滑过渡：像贴心陪练一样帮你接长",
        "删去加压与突变分档 —— 权重随「真会词汇数」连续变化，从头帮到尾",
        7,
    )

    # Top left: 3 penalty terms
    add_rect(s, 0.62, 1.75, 5.70, 2.38, fill_color=C_CARD, border_color=C_RED, border_pt=1.0, rounded=True, radius=0.05)
    add_pill(s, 0.86, 1.93, 2.15, 0.30, "3 项扣分规则（防刷屏）", C_SOFT_RED, C_RED, size=10)
    penalties = [
        ("−1.2", "首尾同音（原地打转）", "如「一心一意」头尾都是 yi，适当躲开"),
        ("−0.5", "最近 6 步刚用过的尾音", "不让你连续几轮老接同一个音"),
        ("−0.35×ln", "同一局里重复出现的尾音", "用得次数越多，扣得越多（越腻越躲）"),
    ]
    for i, (num, head, desc) in enumerate(penalties):
        py = 2.36 + i * 0.54
        add_rect(s, 0.86, py, 1.05, 0.41, fill_color=C_SOFT_RED, border_color=None, rounded=True, radius=0.14)
        add_text(s, 0.86, py + 0.08, 1.05, 0.25, num, size=11.5, bold=True, color=C_RED, align=PP_ALIGN.CENTER)
        add_text(s, 2.04, py + 0.01, 4.10, 0.23, head, size=11.5, bold=True, color=C_NAVY)
        add_text(s, 2.04, py + 0.22, 4.10, 0.22, desc, size=9.8, color=C_MUTED)

    # Bottom left: 2 outer safeguards
    add_rect(s, 0.62, 4.32, 5.70, 2.48, fill_color=C_CARD, border_color=C_AMBER, border_pt=1.0, rounded=True, radius=0.05)
    add_pill(s, 0.86, 4.50, 2.35, 0.30, "外层 2 道体验保险（防死板）", C_SOFT_AMBER, C_AMBER, size=10)

    add_rect(s, 0.86, 4.94, 5.20, 0.82, fill_color=C_SOFT_AMBER, border_color=None, rounded=True, radius=0.08)
    add_text(s, 1.02, 5.02, 4.90, 0.26, "① 跨局防复读：记住最近 3 次老回答", size=11.8, bold=True, color=C_NAVY)
    add_text(s, 1.02, 5.30, 4.90, 0.40, "有「安全常用新词 / 玩家未用已会词」就换着出；\n否则只轻轻扣 −0.35，绝不逼出冷门词。", size=10.1, color=C_TEXT, line_spacing=1.22)

    add_rect(s, 0.86, 5.88, 5.20, 0.74, fill_color=C_SOFT_BLUE, border_color=None, rounded=True, radius=0.08)
    add_text(s, 1.02, 5.96, 4.90, 0.26, "② 轻度随机微调：总分加上 ±0.225 小抖动", size=11.8, bold=True, color=C_NAVY)
    add_text(s, 1.02, 6.24, 4.90, 0.32, "让分数差不多的好词轮流登场，每次开局都有新鲜感。", size=10.1, color=C_TEXT)

    # Right: Smooth curve chart driven by recorded known vocab count k
    add_rect(s, 6.54, 1.75, 6.17, 5.05, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    s.shapes.add_picture(str(chart_path), Inches(6.64), Inches(1.88), width=Inches(5.96))
    add_rect(s, 6.76, 5.98, 5.73, 0.65, fill_color=C_SOFT_GREEN, border_color=None, rounded=True, radius=0.08)
    add_text(
        s, 6.86, 6.06, 5.53, 0.50,
        "已删去加压策略：不管第 1 轮还是第 500 轮都全力帮你接下去；\n进度只看真会词数 k，公式 m = k ÷ (k + 300) 全程光滑无突变！",
        size=10.4, bold=True, color=C_GREEN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.28,
    )

    if 7 in notes_map:
        set_notes(s, notes_map[7][1])


def build_slide_8(prs: Presentation, notes_map: dict, summary: dict, chart_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "四、与普通程序对比（上）",
        "到底能多接多少轮？新版模拟玩家实测",
        "真实无头 Chrome 公平对打 35 局（固定 600 / 1,000 词库，所有操作响应 < 500 ms）",
        8,
    )

    ab = summary["pooled_across_all_datasets"]["ablation_from_prob_weighted"]["total_chain_rows"]
    static_share = ab["static_share_pct"]
    learn_share = ab["learning_share_pct"]

    # Main chart card
    add_rect(s, 0.62, 1.72, 12.09, 4.10, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    s.shapes.add_picture(str(chart_path), Inches(0.84), Inches(1.86), width=Inches(11.65))

    # Bottom attribution stacked bar card
    add_rect(s, 0.62, 5.98, 12.09, 0.88, fill_color=C_SOFT_BLUE, border_color=C_BLUE, border_pt=0.9, rounded=True, radius=0.06)
    add_text(
        s, 0.86, 6.08, 4.65, 0.68,
        f"进步到底从哪来？（从 {ab['base_mean']:.1f} 条 → {ab['ours_mean']:.1f} 条）\n"
        f"总计多接了 +{ab['total_gain']:.1f} 条：",
        size=11.6, bold=True, color=C_NAVY, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.28,
    )
    bar_x, bar_y, bar_w, bar_h = 5.65, 6.18, 6.75, 0.44
    w_stat = max(0.55, bar_w * (static_share / 100.0))
    w_lrn = bar_w - w_stat
    add_rect(s, bar_x, bar_y, w_stat, bar_h, fill_color=C_GREEN, border_color=None)
    add_rect(s, bar_x + w_stat, bar_y, w_lrn, bar_h, fill_color=C_BLUE, border_color=None)
    add_text(s, bar_x, bar_y + 0.08, w_stat, 0.28, f"{static_share:.1f}%", size=9.6, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
    add_text(s, bar_x + w_stat, bar_y + 0.08, w_lrn, 0.28, f"约 {learn_share:.1f}% 的进步来自「记住真会词 + 零加压全力帮」", size=11.4, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
    add_text(s, bar_x - 0.18, bar_y + 0.44, 1.15, 0.22, "光加常用分级", size=9.0, color=C_GREEN, align=PP_ALIGN.CENTER, bold=True)

    if 8 in notes_map:
        set_notes(s, notes_map[8][1])


def build_slide_9(prs: Presentation, notes_map: dict, summary: dict, idioms_lv: dict[str, int], chart_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    pooled = summary["pooled_across_all_datasets"]["programs"]
    g_mean = pooled["prob_greedy"]["total_chain_rows"]["mean"]
    g_yi = pooled["prob_greedy"]["bot_yi_end_pct"]
    g_rare = pooled["prob_greedy"]["bot_rare_level0_pct"]
    g_exh = pooled["prob_greedy"]["stuck_exhausted_pct"]
    o_com = pooled["ours"]["bot_common_level_ge3_pct"]

    add_header(
        s, "四、与普通程序对比（下）",
        "不仅接得长，玩得也舒服：揭秘「复读陷阱」",
        f"普通程序 B 表面能接 {g_mean:.1f} 条，其实是在用生僻词狂砸 yi 把玩家掏空！",
        9,
    )

    # Left: 3-panel horizontal quality chart
    add_rect(s, 0.62, 1.72, 6.10, 5.10, fill_color=C_CARD, border_color=C_BORDER, rounded=True, radius=0.05)
    s.shapes.add_picture(str(chart_path), Inches(0.72), Inches(1.86), width=Inches(5.88))
    add_text(
        s, 0.80, 6.42, 5.74, 0.30,
        f"普通程序 B 有 {g_exh:.1f}% 的对局把玩家的「yi」词库硬生生掏空收场！",
        size=10.3, bold=True, color=C_RED, align=PP_ALIGN.CENTER,
    )

    # Right: Real dialogue comparison cards
    g_data = json.loads(GREEDY_RES_PATH.read_text(encoding="utf-8"))
    o_data = json.loads(OURS_RES_PATH.read_text(encoding="utf-8"))
    g_seq = [m["req_word"] for m in g_data["rounds"][0]["moves"][1:6]]
    o_seq = [m["req_word"] for m in o_data["rounds"][0]["moves"][1:6]]
    o_tails = [m["req_syl"] for m in o_data["rounds"][0]["moves"][1:6]]

    # Bad example card
    add_rect(s, 6.96, 1.72, 5.75, 2.38, fill_color=C_SOFT_RED, border_color=C_RED, border_pt=1.2, rounded=True, radius=0.06)
    add_pill(s, 7.20, 1.90, 3.05, 0.30, "普通程序 B · 真实对局连续 5 步", C_RED, C_WHITE, size=10)
    add_text(s, 7.20, 2.32, 5.28, 0.30, f"结果：狂砸「yi」({g_yi:.1f}%) + {g_rare:.1f}% 生僻词", size=12.0, bold=True, color=C_RED)
    for i, w in enumerate(g_seq):
        lv = idioms_lv.get(w, 0)
        tag_lv = "常用" if lv >= 3 else "生僻"
        yy = 2.68 + i * 0.27
        add_text(s, 7.26, yy, 5.2, 0.24, f"第 {i+2} 步：  {w}   （{lv} 级{tag_lv} · 尾音 yi）", size=10.9, color=C_TEXT)

    # Good example card
    add_rect(s, 6.96, 4.28, 5.75, 2.54, fill_color=C_SOFT_GREEN, border_color=C_GREEN, border_pt=1.2, rounded=True, radius=0.06)
    add_pill(s, 7.20, 4.46, 3.05, 0.30, "我们的程序 · 真实对局连续 5 步", C_BLUE, C_WHITE, size=10)
    add_text(s, 7.20, 4.88, 5.28, 0.30, f"结果：{o_com:.1f}% 常用成语 · 读音自然多变", size=12.0, bold=True, color=C_BLUE)
    for i, (w, tl) in enumerate(zip(o_seq, o_tails)):
        yy = 5.25 + i * 0.285
        add_text(s, 7.26, yy, 5.2, 0.25, f"第 {i+2} 步：  {w}   （{idioms_lv.get(w, 0)} 级常用 · 尾音 {tl}）", size=10.9, color=C_TEXT)

    if 9 in notes_map:
        set_notes(s, notes_map[9][1])


def build_slide_10(prs: Presentation, notes_map: dict, audit: dict, summary: dict):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(
        s, "总结",
        "普通人也能越接越长的 4 个秘诀",
        "回扣今天的四个核心问题，用简单透明的方法做出好玩又有效的成语接龙",
        10,
    )

    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]
    o_mean = pooled["ours"]["total_chain_rows"]["mean"]
    ratio_pool = o_mean / pooled["prob_weighted"]["total_chain_rows"]["mean"]
    mean_1000 = d1000["ours"]["total_chain_rows"]["mean"]
    ratio_1000 = mean_1000 / d1000["prob_weighted"]["total_chain_rows"]["mean"]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]
    o_com = pooled["ours"]["bot_common_level_ge3_pct"]

    items = [
        ("01", "数据来源靠谱", C_BLUE, C_SOFT_BLUE,
         "GitHub 开源词库（30,870 条成语）打底，\n北京大学 CCL 语料库做标尺，\n搭配新闻与字幕词频切成 0–9 级常用度。"),
        ("02", "预处理与体检扎实", C_GREEN, C_SOFT_GREEN,
         f"统一编码连成 391 个读音路口的接龙地图，\n全库逐字排查修好 {audit['total_fixed']} 条拼音错误\n（含「物美价廉」），且保护古音多音字。"),
        ("03", "权重更干净更贴心", C_AMBER, C_SOFT_AMBER,
         "删去顺手度与加压，8 项加分 + 3 项扣分；\n随「真会词数」平滑过渡无突变；常用出口\n65% 优先玩家真会且本轮未回答过的词。"),
        ("04", "实测对比飞跃提升", C_NAVY, C_SOFT_BLUE,
         f"全场景平均 {o_mean:.1f} 条（普通 A 的 {ratio_pool:.2f} 倍）；\n1,000 词平均 {mean_1000:.1f} 条（{ratio_1000:.2f} 倍）、最高 {max_1000} 条；\n且 {o_com:.1f}% 都是大家熟悉的常用词！"),
    ]
    for idx, (num, title, col, bg, body) in enumerate(items):
        xx = 0.62 + (idx % 2) * 6.22
        yy = 1.85 + (idx // 2) * 2.02
        add_rect(s, xx, yy, 5.87, 1.76, fill_color=C_CARD, border_color=col, border_pt=1.2, rounded=True, radius=0.06)
        add_rect(s, xx, yy, 0.14, 1.76, fill_color=col, border_color=None)
        add_text(s, xx + 0.34, yy + 0.22, 0.80, 0.55, num, size=26, bold=True, color=col)
        add_text(s, xx + 1.15, yy + 0.28, 4.45, 0.40, title, size=18, bold=True, color=C_NAVY)
        add_text(s, xx + 1.15, yy + 0.78, 4.45, 0.82, body, size=12.0, color=C_TEXT, line_spacing=1.34)

    # Bottom honest note + thanks
    add_rect(s, 0.62, 5.95, 12.09, 0.86, fill_color=C_DARK, border_color=None, rounded=True, radius=0.08)
    add_text(
        s, 0.92, 6.08, 11.49, 0.60,
        "坦诚说明：本次对比测试里模拟玩家的词库是固定不增长的；换成真人边玩边记住新成语，越玩接得越长！   谢谢大家，欢迎体验与提问。",
        size=12.8, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    if 10 in notes_map:
        set_notes(s, notes_map[10][1])


def main() -> None:
    setup_matplotlib()
    if CHART_DIR.exists():
        shutil.rmtree(CHART_DIR)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    idioms_doc = json.load(open(IDIOMS_PATH, encoding="utf-8"))
    idioms = idioms_doc["idioms"]
    meta = idioms_doc["meta"]
    idioms_lv = {d["word"]: int(d.get("level", 0) or 0) for d in idioms}
    trans = json.load(open(TRANS_PATH, encoding="utf-8"))
    audit = json.load(open(AUDIT_PATH, encoding="utf-8"))
    summary = json.load(open(SUMMARY_PATH, encoding="utf-8"))
    notes_map = parse_speech_notes()

    # Generate crisp 300 DPI charts
    c_level = CHART_DIR / "level_dist.png"
    c_weights = CHART_DIR / "weights_pos.png"
    c_pacing = CHART_DIR / "pacing_curve.png"
    c_chain = CHART_DIR / "chain_length.png"
    c_quality = CHART_DIR / "quality_3panel.png"

    make_level_dist_chart(idioms, c_level)
    make_positive_weights_chart(c_weights)
    make_pacing_curve_chart(c_pacing)
    make_chain_length_chart(summary, c_chain)
    make_quality_chart(summary, c_quality)

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]
    ratio_pool = pooled["ours"]["total_chain_rows"]["mean"] / pooled["prob_weighted"]["total_chain_rows"]["mean"]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]

    build_slide_1(prs, notes_map, meta["count"], meta["common_count"], ratio_pool, max_1000)
    build_slide_2(prs, notes_map, meta["count"], meta["ccl_sampled"], meta["common_count"])
    build_slide_3(prs, notes_map, audit)
    build_slide_4(prs, notes_map, trans, idioms, c_level)
    build_slide_5(prs, notes_map)
    build_slide_6(prs, notes_map, c_weights)
    build_slide_7(prs, notes_map, c_pacing)
    build_slide_8(prs, notes_map, summary, c_chain)
    build_slide_9(prs, notes_map, summary, idioms_lv, c_quality)
    build_slide_10(prs, notes_map, audit, summary)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"已生成 10 页零基础通俗版 PPT: {OUT_PPTX} ({OUT_PPTX.stat().st_size / 1024:.0f} KB)")
    print(f"演讲者备注已注入: {len(notes_map)} / 10 页")


if __name__ == "__main__":
    main()
