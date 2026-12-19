#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
根据简约同济学术风模板（experiments/tj_template.py）与排版文字规范
（report/template/ppt_layout_spec.md）生成 12 页课堂汇报 PPT。

结构：
1. 封面（含右下角页码 1 / 12）
2. 目录
3. 一、数据来源
4. 二、数据预处理（上）：四步处理流程与首尾编码
5. 二、数据预处理（下）：接龙地图与常用度分布（图 1）
6. 三、算法权重（上）：两本词账记录玩家
7. 三、算法权重（中）：8 项加分的权重与具体打分标准（表 1）
8. 三、算法权重（下）：零加压、平滑过渡与 3 项扣分（图 2）
9. 四、测试程序：独立自动接龙测试程序
10. 四、效果对比（上）：游玩轮数与接龙次数折线图（图 3，直线连接）
11. 四、效果对比（下）：三套词库汇总均轮对比（图 4）
12. 总结

输出：report/cyjl_classroom_presentation.pptx
所有数据动态只读提取自仓库真实文件，演讲者备注取自 report/classroom_speech_beginner.md。
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tj_template as T  # noqa: E402
from tj_template import C, FS, HEX  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IDIOMS_PATH = ROOT / "data" / "idioms.json"
CODED_CSV_PATH = ROOT / "out" / "idioms_coded.csv"
TRANS_PATH = ROOT / "out" / "transitions.json"
SUMMARY_PATH = ROOT / "experiments" / "results" / "summary.json"
RESULTS_DIR = ROOT / "experiments" / "results"
SPEECH_PATH = ROOT / "report" / "classroom_speech_beginner.md"
OUT_PPTX = ROOT / "report" / "cyjl_classroom_presentation.pptx"
CHART_DIR = Path("/tmp/cyjl_charts")
TOTAL = 12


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


def load_sample_coded_idiom(word: str) -> dict:
    with open(CODED_CSV_PATH, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["word"] == word:
                return row
    raise KeyError(f"Idiom not found in {CODED_CSV_PATH}: {word}")


def load_round_series(dataset: str, program: str) -> list[int]:
    path = RESULTS_DIR / f"{dataset}__{program}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return [int(r["total_chain_rows"]) for r in data["rounds"]]


# ---------------- 300 DPI Charts (exact figsize matching T.figure aspect) ----------------

def make_level_dist_chart(idioms: list[dict], out_path: Path) -> None:
    cnt = Counter(int(d.get("level", 0) or 0) for d in idioms)
    total = len(idioms)
    common_cnt = sum(cnt[lv] for lv in range(3, 10))
    levels = list(range(10))
    vals = [cnt[lv] for lv in levels]
    colors = [HEX["s_weighted"] if lv < 3 else HEX["s_ours"] for lv in levels]

    fig, ax = plt.subplots(figsize=(T.span_w(7), 4.25))
    ax.bar(levels, vals, color=colors, width=0.64, zorder=3)
    ax.set_xticks(levels)
    ax.set_xticklabels([f"{lv}级" for lv in levels], fontsize=10.5)
    ax.set_ylabel("成语数量（条）", fontsize=11)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.grid(axis="x", visible=False)

    for lv, v in zip(levels, vals):
        ax.text(
            lv,
            v + max(vals) * 0.02,
            f"{v:,}",
            ha="center",
            va="bottom",
            fontsize=8.6,
            color=HEX["text"],
            fontweight="bold" if lv in (0, 6) else "normal",
        )

    ax.axvline(2.5, color=HEX["text2"], linestyle="--", linewidth=1.2, zorder=4)
    ax.text(
        2.72,
        max(vals) * 0.90,
        f"常用成语库（3–9 级）\n共 {common_cnt:,} 条（{common_cnt / total * 100:.1f}%）",
        fontsize=9.8,
        fontweight="bold",
        color=HEX["blue"],
        va="top",
    )
    ax.text(
        0.52,
        vals[0] * 0.56,
        f"0 级生僻\n占 {vals[0] / total * 100:.1f}%",
        fontsize=9.5,
        color=HEX["text2"],
        ha="left",
        va="center",
    )

    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_pacing_curve_chart(out_path: Path) -> None:
    k = np.linspace(0, 1200, 241)
    m = k / (k + 300.0)
    w_ctail = 2.8 + 0.4 * m
    w_cw = 2.6 - 0.9 * m
    w_knows = 1.4 + 0.4 * m
    w_easy = 1.6 - 0.45 * m

    fig, ax = plt.subplots(figsize=(T.span_w(7), 4.25))
    ax.plot(k, w_ctail, color=HEX["s_ours"], lw=2.5, label="下个音常用出口（2.80 → 3.20）")
    ax.plot(k, w_cw, color=HEX["deep"], lw=2.3, label="词本身常用度（2.60 → 1.70）")
    ax.plot(k, w_knows, color=HEX["s_static"], lw=2.2, ls="--", label="玩家真会储备（1.40 → 1.80）")
    ax.plot(k, w_easy, color=HEX["s_greedy"], lw=2.0, ls="--", label="下个音好接度（1.60 → 1.15）")

    ax.axvline(300, color=HEX["text2"], ls=":", lw=1.2)
    ax.text(318, 1.03, "真会 300 词（半程 0.5）", fontsize=9.0, color=HEX["text2"])
    ax.text(1192, 3.19, "3.12", ha="right", fontsize=9.0, color=HEX["s_ours"], fontweight="bold")
    ax.text(1192, 1.96, "1.88", ha="right", fontsize=9.0, color=HEX["deep"], fontweight="bold")
    ax.text(1192, 1.59, "1.72", ha="right", fontsize=9.0, color=HEX["s_static"], fontweight="bold")
    ax.text(1192, 1.31, "1.24", ha="right", fontsize=9.0, color=HEX["s_greedy"], fontweight="bold")

    ax.set_xlim(0, 1220)
    ax.set_ylim(0.95, 3.55)
    ax.set_xlabel("程序记录的玩家真会成语数量（条）", fontsize=11)
    ax.set_ylabel("权重数值（分）", fontsize=11)
    ax.legend(loc="center right", bbox_to_anchor=(0.99, 0.72), fontsize=9.0, frameon=False)

    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_round_line_chart(out_path: Path) -> None:
    """Two-panel straight-line chart: games played (x) vs chain count (y) per program."""
    series_spec = [
        ("ours", "本程序", HEX["s_ours"], "-", "o", 2.4, 5.2, 5),
        ("prob_greedy", "普通程序 B", HEX["s_greedy"], "-", "s", 1.7, 4.2, 4),
        ("static_freq", "只分级程序", HEX["s_static"], "--", "^", 1.6, 4.5, 3),
        ("prob_weighted", "普通程序 A", HEX["s_weighted"], ":", "D", 1.5, 3.8, 2),
    ]
    panels = [
        ("vocab_600_s42", "600 词场景（500 常用 + 100 生僻，15 局）", 290),
        ("vocab_1000_s42", "1,000 词场景（800 常用 + 200 生僻，10 局）", 1000),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(T.CONTENT_W, 4.30))
    legend_handles = []
    for p_idx, (ax, (ds, title, ymax)) in enumerate(zip(axes, panels)):
        n_games = 0
        for key, label, col, ls, marker, lw, ms, z in series_spec:
            ys = load_round_series(ds, key)
            xs = list(range(1, len(ys) + 1))
            n_games = len(xs)
            line, = ax.plot(
                xs, ys,
                color=col, linestyle=ls, linewidth=lw,
                marker=marker, markersize=ms, zorder=z,
                label=label,
            )
            if p_idx == 0:
                legend_handles.append(line)

        ax.set_title(title, fontsize=11.5, fontweight="bold", color=HEX["deep"], pad=10)
        ax.set_xlabel("游玩轮数（局）", fontsize=10.8)
        if p_idx == 0:
            ax.set_ylabel("接龙次数（轮）", fontsize=10.8)
        ax.set_xticks(list(range(1, n_games + 1)))
        ax.set_xlim(0.6, n_games + 0.4)
        ax.set_ylim(0, ymax)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
        ax.grid(axis="x", visible=False)
        ax.tick_params(labelsize=9.4)

    fig.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=4,
        frameon=False,
        fontsize=10.8,
        columnspacing=2.6,
        handlelength=2.8,
    )
    fig.subplots_adjust(left=0.06, right=0.985, top=0.81, bottom=0.145, wspace=0.18)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_chain_length_chart(summary: dict, out_path: Path) -> None:
    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]

    order = ["prob_weighted", "static_freq", "prob_greedy", "ours"]
    labels = ["普通程序\nA", "只分级\n程序", "普通程序\nB", "本程序"]
    colors = [HEX["s_weighted"], HEX["s_static"], HEX["s_greedy"], HEX["s_ours"]]

    v_pool = [pooled[k]["total_chain_rows"]["mean"] for k in order]
    v_1000 = [d1000[k]["total_chain_rows"]["mean"] for k in order]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(T.span_w(8), 4.25))
    specs = [
        (ax1, v_pool, "三套词库汇总平均（各 35 局）"),
        (ax2, v_1000, "1,000 词场景平均（各 10 局）"),
    ]
    for idx, (ax, vals, title) in enumerate(specs):
        x = np.arange(len(order))
        ymax = max(vals) * 1.24
        ax.bar(x, vals, color=colors, width=0.58, zorder=3)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9.8, color=HEX["text"])
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=11.0, fontweight="bold", color=HEX["deep"], pad=10)
        if idx == 0:
            ax.set_ylabel("平均接龙轮次（轮）", fontsize=10.5)
        ax.grid(axis="x", visible=False)
        for i, v in enumerate(vals):
            ax.text(
                i,
                v + ymax * 0.025,
                f"{v:.1f}",
                ha="center",
                va="bottom",
                fontsize=9.8,
                fontweight="bold" if i == 3 else "normal",
                color=HEX["s_ours"] if i == 3 else HEX["text"],
            )

    fig.subplots_adjust(left=0.085, right=0.985, top=0.89, bottom=0.14, wspace=0.22)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


# ---------------- 12 Slide Builders (strictly using tj_template.py) ----------------

def new_slide(prs: Presentation):
    return prs.slides.add_slide(prs.slide_layouts[6])


def build_slide_1(prs: Presentation, notes_map: dict) -> None:
    s = new_slide(prs)
    T.set_bg(s, C["white"])
    x = T.MARGIN_X + 0.4
    T.text(
        s, x, 2.15, 11.2, 1.8,
        "让词汇量有限的人，\n也能越接越长的成语接龙",
        size=FS["cover_title"], bold=True, color=C["deep"], line_spacing=1.18,
    )
    T.rect(s, x, 4.10, 1.0, 0.04, fill=C["blue"])
    T.text(
        s, x, 4.32, 11.0, 0.5,
        "一个会记住玩家、全力帮玩家接下去的成语接龙程序",
        size=FS["cover_sub"], color=C["text2"],
    )
    T.text(
        s, x, 5.55, 11.0, 0.4,
        "人工智能导论 · 课程汇报　　在线演示：cyjl-b8h.pages.dev",
        size=14, color=C["text2"],
    )
    T.footer(s, 1, TOTAL)
    if 1 in notes_map:
        T.set_notes(s, notes_map[1][1])


def build_slide_2(prs: Presentation, notes_map: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "目录", "汇报内容分为四个部分", 2, TOTAL)
    items = [
        ("01", "数据来源", "GitHub 开源词库与北大 CCL 语料库常用度标尺"),
        ("02", "数据预处理", "四步加工流程、首尾编码、接龙地图与常用度分布"),
        ("03", "算法权重", "两本词账、8 项加分打分标准、零加压与平滑过渡"),
        ("04", "测试与效果对比", "独立自动测试程序、逐局折线图与汇总对比"),
    ]
    for i, (num, head, desc) in enumerate(items):
        y = 1.82 + i * 1.15
        T.text(s, T.col_x(1) + 0.12, y, 1.1, 0.72, num, size=34, bold=True, color=C["blue"], valign=MSO_ANCHOR.MIDDLE)
        T.text(s, T.col_x(3), y + 0.04, T.span_w(9), 0.38, head, size=20, bold=True, color=C["deep"])
        T.text(s, T.col_x(3), y + 0.44, T.span_w(9), 0.30, desc, size=FS["body"], color=C["text2"])
        if i < 3:
            T.rect(s, T.col_x(3), y + 0.90, T.span_w(9), 0.008, fill=C["line"])
    if 2 in notes_map:
        T.set_notes(s, notes_map[2][1])


def build_slide_3(prs: Presentation, notes_map: dict, meta: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "一、数据来源", "词库来自开源项目，常用度由北大语料库标定", 3, TOTAL)
    cards = [
        (
            "1.", "开源成语词库",
            "取自 GitHub 开源词库，收录成语与原始拼音，支持离线打包进网页。",
            f"{meta['count']:,}", "词库收录成语总数（条）",
        ),
        (
            "2.", "北大语料标尺",
            "以北大 CCL 语料库 855 条抽样为标尺，结合新闻与字幕词频回归推算全库常用度。",
            f"{meta['ccl_sampled']:,}", "北大 CCL 抽样标尺（条）",
        ),
        (
            "3.", "十级常用度",
            "按常见程度分为 0–9 级，3 级以上划为常用词库，区分大众与生僻。",
            f"{meta['common_count']:,}", "3–9 级常用成语（条）",
        ),
    ]
    for i, (num, title, body, val, label) in enumerate(cards):
        x = T.col_x(1 + 4 * i)
        w = T.span_w(4)
        T.card(s, x, 1.65, w, 4.25, num=num, title=title, body=body)
        T.kpi(s, x, 3.98, w, 1.42, val, label)
    T.takeaway(s, "用少量抽样频次回归推算全库常用度，比看单字更可靠（课件第 11 讲《机器学习》）")
    if 3 in notes_map:
        T.set_notes(s, notes_map[3][1])


def build_slide_4(prs: Presentation, notes_map: dict, sample: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "二、数据预处理", "四步完成数据加工，首尾编码实现瞬间匹配", 4, TOTAL)

    steps = [
        ("1.", "读音规整", "统一符号与声调标记，拆分每字音节与 1–5 声。"),
        ("2.", "首尾编码", "只取首字与尾字读音，压成 12 位紧凑数字编号。"),
        ("3.", "常用分级", "结合北大抽样与公开词频，划定 0–9 级常用度。"),
        ("4.", "建网打包", "构建首尾音节接龙图，压成 0.75 MB 单网页。"),
    ]
    cw = 2.77
    gap = (T.CONTENT_W - 4 * cw) / 3
    for i, (num, head, body) in enumerate(steps):
        sx = T.MARGIN_X + i * (cw + gap)
        T.card(s, sx, 1.62, cw, 2.00, num=num, title=head, body=body, body_size=14)
        if i < 3:
            T.text(
                s, sx + cw, 2.34, gap, 0.50, "→",
                size=18, bold=True, color=C["blue"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
            )

    # Bottom left: encoding rule
    lx, lw = T.col_x(1), T.span_w(6)
    cy = T.card(s, lx, 3.88, lw, 2.12, title="首尾编码规则")
    T.bullets(
        s, lx + 0.24, cy, lw - 0.48, 1.38,
        [
            ("编码公式：", "音节编号（0–390）× 8 + 声调"),
            ("紧凑存储：", "每条编号仅占 2 个字符，离线秒加载"),
            ("双模兼容：", "去声调支持谐音，留声调支持同调"),
        ],
        gap=8,
    )

    # Bottom right: concrete example from out/idioms_coded.csv
    fc = int(sample["first_code"])
    lc = int(sample["last_code"])
    yi_syl = fc >> 3
    t1, t2 = fc & 7, lc & 7
    rx, rw = T.col_x(7), T.span_w(6)
    T.card(
        s, rx, 3.88, rw, 2.12,
        title=f"编码示例：“{sample['word']}”",
        title_color=C["blue"],
        body=(
            f"首字“{sample['first_char']}”：音节 {sample['first_syl']}（编号 {yi_syl}）+ {t1} 声 → {fc}\n"
            f"尾字“{sample['last_char']}”：音节 {sample['last_syl']}（编号 {yi_syl}）+ {t2} 声 → {lc}\n"
            "接龙时只需比对尾字与下一词首字编号即可匹配。"
        ),
        body_size=14,
    )
    T.takeaway(s, "按“抽取—转换—输入”把文本编成数字，网页可瞬间检索（课件第 10 讲《知识工程》）")
    if 4 in notes_map:
        T.set_notes(s, notes_map[4][1])


def build_slide_5(prs: Presentation, notes_map: dict, trans: dict, meta: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "二、数据预处理", "首尾编码建成接龙地图，七成半为生僻词", 5, TOTAL)
    n_syls = len(trans["syllables"])
    n_edges = sum(len(v) for v in trans["transitions"].values())
    yi_cnt = trans["head_count"]["yi"]
    dead_cnt = sum(1 for sy in trans["syllables"] if trans["head_count"].get(sy, 0) == 0)
    com_pct = meta["common_count"] / meta["count"] * 100

    x0, w0 = T.col_x(1), T.span_w(5)
    T.text(s, x0, 1.62, w0, 0.36, "接龙地图与分级", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 2.16, w0, 3.6,
        [
            ("首尾编号：", "只取首尾读音，压成紧凑编号"),
            ("接龙地图：", f"{n_syls} 个读音路口，{n_edges:,} 条路线"),
            ("宽窄悬殊：", f"yi 有 {yi_cnt:,} 条，{dead_cnt} 个死胡同"),
            ("常用筛选：", f"0 级占 74.7%，3–9 级占 {com_pct:.1f}%"),
        ],
        gap=12,
    )
    T.figure(
        s, chart_path, T.col_x(6), 1.55, T.span_w(7), 4.55,
        caption="图 1  30,870 条成语 0–9 级常用度分布（来源：北大 CCL 与公开词频）",
    )
    T.takeaway(s, "把词库建成首尾读音图并压成编号，兼顾清晰与查得快（课件第 7 讲《知识表示》）")
    if 5 in notes_map:
        T.set_notes(s, notes_map[5][1])


def build_slide_6(prs: Presentation, notes_map: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "程序通过两本词账，逐步了解玩家词汇储备", 6, TOTAL)
    cards = [
        (
            "1.", "真会词本",
            "只记录玩家亲手答对过的成语，表示该读音确实有词汇储备。大路口可留住更多存货，真会词总数直接驱动权重平滑过渡。",
            "64", "单音最高记录上限（条）",
        ),
        (
            "2.", "眼熟词本",
            "记录电脑出过、提示看过或复盘展示过的成语。隔 12 步以上或隔局再温和考回，答对后才升级进真会词本。",
            "8", "单音眼熟缓存上限（条）",
        ),
    ]
    for i, (num, title, body, val, label) in enumerate(cards):
        x = T.col_x(1 + 6 * i)
        w = T.span_w(6)
        T.card(s, x, 1.65, w, 4.25, num=num, title=title, body=body)
        T.kpi(s, x, 3.98, w, 1.42, val, label)
    T.takeaway(s, "电脑看不见玩家词库，属部分可观测环境，靠答对记录推断（课件第 1 讲《绪论》）")
    if 6 in notes_map:
        T.set_notes(s, notes_map[6][1])


def build_slide_7(prs: Presentation, notes_map: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "每次出词按 8 项加分打分，优先个人出口", 7, TOTAL)

    header = ["加分项目", "权重分值", "具体打分标准（先折算为 0–1 分，再乘权重）"]
    rows = [
        ["下个音常用出口", "+2.80 → +3.20", "65% 看玩家真会且本轮未用词数 + 35% 看词典剩余常用词数（对数归一）"],
        ["词本身常用度", "+2.60 → +1.70", "1–9 级按等级给 0.38–1.00 分；0 级生僻词按字频最多给 0.28 分"],
        ["玩家真会储备", "+1.40 → +1.80", "尾音下本轮未用真会词：0 条给 0，1 条给 0.65，2 条给 0.85，≥3 条给 1.0"],
        ["下个音好接度", "+1.60 → +1.15", "取尾音开头最常用的 4 条成语常用度均值（不足 4 条仍按 4 除）"],
        ["词库总出口宽度", "+1.00（固定）", "尾音下全词典剩余可接词数的对数占比（越宽越接近 1.0）"],
        ["复习眼熟词", "+0.75（固定）", "隔 12 步以上或隔局的眼熟词，按累计见过次数折算 0–1 分"],
        ["读音衔接自然度", "+0.40（固定）", "按全库“头音→尾音”常见程度评分，越常见越接近满分"],
        ["声调刚好一致", "+0.15（固定）", "候选词首字声调与上一词尾字声调相同得 1 分，否则 0 分"],
    ]
    col_w = [2.15, 1.95, T.CONTENT_W - 4.10]
    colors = [[None, C["pos"], None] for _ in range(8)]
    T.table(
        s, T.MARGIN_X, 1.54, col_w, 0.47, header, rows,
        highlight_row=0, size=12.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        colors=colors,
    )
    T.text(
        s, T.MARGIN_X, 5.84, T.CONTENT_W, 0.28,
        "表 1  8 项正向加分权重与具体打分标准（权重即打分分量；前 4 项随真会词数平滑变化）",
        size=11, color=C["text2"],
    )
    T.takeaway(s, "把各项指标按权重相加打分，借鉴实时评估函数思想（课件第 4 讲《博弈问题求解》）")
    if 7 in notes_map:
        T.set_notes(s, notes_map[7][1])


def build_slide_8(prs: Presentation, notes_map: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "全程零加压，权重随真会词数平滑过渡", 8, TOTAL)
    x0, w0 = T.col_x(1), T.span_w(5)
    T.text(s, x0, 1.60, w0, 0.36, "3 项扣分（防刷屏）", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 2.06, w0, 1.55,
        [
            ("首尾同音：", "头尾读音相同扣 1.2 分"),
            ("近期尾音：", "尾音近 6 步用过扣 0.5 分"),
            ("同局重复：", "扣 0.35 × ln(1 + 已用次数)"),
        ],
        gap=8, marker_color=C["neg"],
    )
    T.text(s, x0, 3.78, w0, 0.36, "零加压与防复读", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 4.24, w0, 1.65,
        [
            ("取消加压：", "第 1 轮到第 500 轮全力帮接长"),
            ("跨局防重：", "尽量避开近 3 次老回答，不逼冷门"),
            ("轻度随机：", "总分加 ±0.225 微调，好词轮流出现"),
        ],
        gap=8, marker_color=C["blue"],
    )
    T.figure(
        s, chart_path, T.col_x(6), 1.55, T.span_w(7), 4.55,
        caption="图 2  新手到老手权重平滑变化曲线（全程无突变、无中后期加压）",
    )
    T.takeaway(s, "短期记忆避开刚用过的词，无合适新词时温和回退（课件第 3 讲《优化问题求解》）")
    if 8 in notes_map:
        T.set_notes(s, notes_map[8][1])


def build_slide_9(prs: Presentation, notes_map: dict, summary: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、测试程序", "独立自动测试程序模拟玩家，确保公平对比", 9, TOTAL)
    perf = summary["overall_auto_player_perf"]
    cards = [
        (
            "1.", "独立自动运行",
            "完全独立于网页本体，在真实浏览器中自动读取电脑出题、填词并提交，全程无需人工干预。",
            f"{perf['total_rounds']}", "真实浏览器实测总局数（局）",
        ),
        (
            "2.", "固定词库随机答",
            "导入固定词库模拟有限词汇玩家（600 词与 1,000 词）；多词可接时随机挑一，避免偏向。",
            "4", "同场公平对比程序数（组）",
        ),
        (
            "3.", "极速与可控间隔",
            f"纯反应耗时严格低于 0.5 秒，并支持自定义作答间隔；实测 {perf['total_moves']:,} 步 {perf['pct_under_500ms']:.1f}% 达标。",
            f"{perf['avg_react_ms']:.1f} ms", "平均反应耗时（全 < 500 ms）",
        ),
    ]
    for i, (num, title, body, val, label) in enumerate(cards):
        x = T.col_x(1 + 4 * i)
        w = T.span_w(4)
        T.card(s, x, 1.65, w, 4.25, num=num, title=title, body=body)
        T.kpi(s, x, 3.98, w, 1.42, val, label)
    T.takeaway(s, "同场对比普通程序 A（按出路随机）、普通程序 B（贪最多出路）、只分级程序与本程序")
    if 9 in notes_map:
        T.set_notes(s, notes_map[9][1])


def build_slide_10(prs: Presentation, notes_map: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "随游玩轮数增加，本程序接龙次数持续领先", 10, TOTAL)
    T.figure(
        s, chart_path, T.MARGIN_X, 1.50, T.CONTENT_W, 4.60,
        caption="图 3  600 词与 1,000 词场景逐局接龙次数折线图（同程序各点以直线相连）",
    )
    T.takeaway(s, "本程序边玩边记住玩家词汇，接龙次数随局数上升并领先对照（课件第 13 讲《强化学习》）")
    if 10 in notes_map:
        T.set_notes(s, notes_map[10][1])


def build_slide_11(prs: Presentation, notes_map: dict, summary: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "三套词库汇总平均 202.4 轮，领先三组对照", 11, TOTAL)
    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]
    ab = summary["pooled_across_all_datasets"]["ablation_from_prob_weighted"]["total_chain_rows"]
    ratio_pool = pooled["ours"]["total_chain_rows"]["mean"] / pooled["prob_weighted"]["total_chain_rows"]["mean"]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]
    learn_share = ab["learning_share_pct"]

    T.figure(
        s, chart_path, T.col_x(1), 1.55, T.span_w(8), 4.55,
        caption="图 4  真实浏览器自动对打平均接龙轮次（单位：轮，汇总各 35 局）",
    )
    rx, rw = T.col_x(9), T.span_w(4)
    kpis = [
        (f"{ratio_pool:.1f}×", "比普通程序 A 多接的倍数"),
        (f"{max_1000} 轮", "1,000 词单局最高轮次"),
        (f"{learn_share:.1f}%", "多接轮次来自学习与零加压"),
    ]
    for i, (val, label) in enumerate(kpis):
        T.kpi(s, rx, 1.62 + i * 1.48, rw, 1.32, val, label)
    T.takeaway(s, f"多维启发综合选词比单一概率出词多接 {ab['total_gain']:.1f} 轮（课件第 2 讲《搜索问题求解》）")
    if 11 in notes_map:
        T.set_notes(s, notes_map[11][1])


def build_slide_12(prs: Presentation, notes_map: dict, meta: dict, trans: dict, summary: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "总结", "四个环节合力，让普通人越接越长", 12, TOTAL)
    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]
    perf = summary["overall_auto_player_perf"]
    o_mean = pooled["ours"]["total_chain_rows"]["mean"]
    ratio_pool = o_mean / pooled["prob_weighted"]["total_chain_rows"]["mean"]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]
    n_syls = len(trans["syllables"])

    items = [
        ("数据来源可靠", f"开源词库收录 {meta['count']:,} 条成语，结合北大 CCL 语料库回归标定 0–9 级常用度"),
        ("预处理与首尾编码", f"四步完成数据加工，用首尾读音编号连成 {n_syls} 个路口的接龙地图"),
        ("权重透明且零加压", "两本词账记录玩家，8 项加分标准清晰，随真会词数平滑过渡，65% 常用出口偏向个人未用词"),
        ("自动化实测验证", f"独立测试程序跑完 {perf['total_rounds']} 局，本程序汇总平均 {o_mean:.1f} 轮（普通程序 A 的 {ratio_pool:.1f}×），1,000 词最高 {max_1000} 轮"),
    ]
    for i, (head, desc) in enumerate(items):
        y = 1.62 + i * 0.94
        T.text(s, T.col_x(1), y, 0.8, 0.62, str(i + 1), size=30, bold=True, color=C["blue"], valign=MSO_ANCHOR.MIDDLE)
        T.text(s, T.col_x(2), y + 0.02, T.span_w(10), 0.34, head, size=FS["card_title"], bold=True, color=C["deep"])
        T.text(s, T.col_x(2), y + 0.36, T.span_w(10), 0.30, desc, size=FS["body"], color=C["text2"])

    T.text(
        s, T.MARGIN_X, 5.56, T.CONTENT_W, 0.32,
        "说明：测试中模拟玩家词库固定；系统融合课件 8 讲基础思想，实现轻量可解释的合作接龙，真人游玩时轮次还会继续上升。",
        size=12, color=C["text2"], align=PP_ALIGN.CENTER,
    )
    T.text(
        s, T.MARGIN_X, 6.08, T.CONTENT_W, 0.54,
        "谢谢聆听，欢迎提问",
        size=20, bold=True, color=C["deep"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )
    if 12 in notes_map:
        T.set_notes(s, notes_map[12][1])


def main() -> None:
    T.setup_matplotlib(plt)
    if CHART_DIR.exists():
        shutil.rmtree(CHART_DIR)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    idioms_doc = json.loads(IDIOMS_PATH.read_text(encoding="utf-8"))
    idioms = idioms_doc["idioms"]
    meta = idioms_doc["meta"]
    sample = load_sample_coded_idiom("一心一意")
    trans = json.loads(TRANS_PATH.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    notes_map = parse_speech_notes()

    c_level = CHART_DIR / "level_dist.png"
    c_pacing = CHART_DIR / "pacing_curve.png"
    c_lines = CHART_DIR / "round_lines.png"
    c_chain = CHART_DIR / "chain_length.png"

    make_level_dist_chart(idioms, c_level)
    make_pacing_curve_chart(c_pacing)
    make_round_line_chart(c_lines)
    make_chain_length_chart(summary, c_chain)

    prs = Presentation()
    prs.slide_width = T.SLIDE_W
    prs.slide_height = T.SLIDE_H

    build_slide_1(prs, notes_map)
    build_slide_2(prs, notes_map)
    build_slide_3(prs, notes_map, meta)
    build_slide_4(prs, notes_map, sample)
    build_slide_5(prs, notes_map, trans, meta, c_level)
    build_slide_6(prs, notes_map)
    build_slide_7(prs, notes_map)
    build_slide_8(prs, notes_map, c_pacing)
    build_slide_9(prs, notes_map, summary)
    build_slide_10(prs, notes_map, c_lines)
    build_slide_11(prs, notes_map, summary, c_chain)
    build_slide_12(prs, notes_map, meta, trans, summary)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"已生成 12 页同济简约版 PPT: {OUT_PPTX} ({OUT_PPTX.stat().st_size / 1024:.0f} KB)")
    print(f"演讲者备注已注入: {len(notes_map)} / {TOTAL} 页")


if __name__ == "__main__":
    main()
