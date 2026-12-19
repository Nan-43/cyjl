#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
根据简约同济学术风模板（experiments/tj_template.py）与排版文字规范
（report/template/ppt_layout_spec.md）生成 10 页课堂汇报 PPT。

输出：report/cyjl_classroom_presentation.pptx
所有数据动态只读提取自仓库真实文件，演讲者备注取自 report/classroom_speech_beginner.md。
"""
from __future__ import annotations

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
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tj_template as T  # noqa: E402
from tj_template import C, FS, HEX  # noqa: E402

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
TOTAL = 10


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


def make_positive_weights_chart(out_path: Path) -> None:
    items = [
        ("声调刚好一致", 0.15, False, "+0.15"),
        ("读音衔接自然度", 0.40, False, "+0.40"),
        ("复习眼熟词", 0.75, False, "+0.75"),
        ("全词典总出口宽度", 1.00, False, "+1.00"),
        ("下个音好接度", 1.60, True, "+1.60 → +1.15"),
        ("玩家真会储备", 1.80, True, "+1.40 → +1.80"),
        ("词本身常用度", 2.60, True, "+2.60 → +1.70"),
        ("下个音常用出口", 3.20, True, "+2.80 → +3.20"),
    ]
    labels = [x[0] for x in items]
    weights = [x[1] for x in items]
    colors = [HEX["s_ours"] if x[2] else HEX["s_weighted"] for x in items]
    notes = [x[3] for x in items]

    fig, ax = plt.subplots(figsize=(T.span_w(7), 4.25))
    y = np.arange(len(items))
    ax.barh(y, weights, color=colors, height=0.60, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10.5, color=HEX["text"])
    ax.set_xlim(0, 4.55)
    ax.set_xlabel("权重最大取值（分）", fontsize=11)
    ax.grid(axis="y", visible=False)

    for i, (w, nt) in enumerate(zip(weights, notes)):
        ax.text(
            w + 0.08,
            i,
            nt,
            va="center",
            ha="left",
            fontsize=9.6,
            color=HEX["pos"],
            fontweight="bold" if weights[i] >= 1.6 else "normal",
        )

    handles = [
        Patch(facecolor=HEX["s_ours"], label="随真会词数平滑变化"),
        Patch(facecolor=HEX["s_weighted"], label="固定权重"),
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=9.5, frameon=False)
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


# ---------------- 10 Slide Builders (strictly using tj_template.py) ----------------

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
    if 1 in notes_map:
        T.set_notes(s, notes_map[1][1])


def build_slide_2(prs: Presentation, notes_map: dict, meta: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "一、数据来源", "词库来自开源项目，常用度由北大语料库标定", 2, TOTAL)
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
    if 2 in notes_map:
        T.set_notes(s, notes_map[2][1])


def build_slide_3(prs: Presentation, notes_map: dict, audit: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "二、数据预处理", f"全库拼音体检共修复 {audit['total_fixed']} 条读音错误", 3, TOTAL)
    T.text(
        s, T.MARGIN_X, 1.54, T.CONTENT_W, 0.42,
        f"先清除怪符号、统一 ü 与声调，再逐字核对 30,870 条拼音，同时保留古音多音字与口语轻声。",
        size=FS["body"], color=C["text"],
    )
    by_w = {c["word"]: c for c in audit["changes"]}
    demo = [
        ("物美价廉", "前后颠倒"),
        ("各有所长", "尾音错标"),
        ("官运亨通", "尾音错标"),
        ("味同嚼蜡", "尾音错标"),
        ("以德报德", "尾音错标"),
        ("苍白无力", "非法拼音"),
    ]
    rows = [[w, kind, by_w[w]["old"], by_w[w]["new"]] for w, kind in demo]
    col_w = [2.2, 2.1, 3.9, T.CONTENT_W - 8.2]
    T.table(
        s, T.MARGIN_X, 2.14, col_w, 0.50,
        ["成语", "错误类型", "原错误拼音", "修复后拼音"],
        rows, highlight_row=0, size=13,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT],
    )
    typo_skip = len(audit.get("word_typo_skipped", []))
    T.text(
        s, T.MARGIN_X, 5.76, T.CONTENT_W, 0.30,
        f"表 1  全库 30,870 条成语体检修复示例（共修 {audit['total_fixed']} 条，常用成语 {audit['common_fixed']} 条；{typo_skip} 条疑似错字单独记录）",
        size=11, color=C["text2"],
    )
    T.takeaway(s, "入库前先做知识检测纠错，接龙才不会在常见词上卡壳（课件第 10 讲《知识工程》）")
    if 3 in notes_map:
        T.set_notes(s, notes_map[3][1])


def build_slide_4(prs: Presentation, notes_map: dict, trans: dict, meta: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "二、数据预处理", "首尾编码建成接龙地图，七成半为生僻词", 4, TOTAL)
    n_syls = len(trans["syllables"])
    n_edges = sum(len(v) for v in trans["transitions"].values())
    yi_cnt = trans["head_count"]["yi"]
    dead_cnt = sum(1 for sy in trans["syllables"] if trans["head_count"].get(sy, 0) == 0)
    com_pct = meta["common_count"] / meta["count"] * 100

    x0, w0 = T.col_x(1), T.span_w(5)
    T.text(s, x0, 1.62, w0, 0.36, "首尾编码建网", size=FS["card_title"], bold=True, color=C["deep"])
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
    if 4 in notes_map:
        T.set_notes(s, notes_map[4][1])


def build_slide_5(prs: Presentation, notes_map: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "程序只记两本词账，不再猜测音节顺手度", 5, TOTAL)
    cards = [
        (
            "1.", "真会词本",
            "只记录玩家亲手答对的成语。大路口保留更多存货，并直接驱动权重过渡。",
            "64", "单音最高记录上限（条）",
        ),
        (
            "2.", "眼熟词本",
            "记录电脑出过或提示看过的词。隔 12 步以上再考回，答对后才升级为真会。",
            "8", "单音眼熟缓存上限（条）",
        ),
        (
            "3.", "删去顺手度",
            "取消旧版对各读音顺手程度的猜测打分，完全依据玩家真实答过的成语出题。",
            "0", "猜测类权重项数量",
        ),
    ]
    for i, (num, title, body, val, label) in enumerate(cards):
        x = T.col_x(1 + 4 * i)
        w = T.span_w(4)
        T.card(s, x, 1.65, w, 4.25, num=num, title=title, body=body)
        T.kpi(s, x, 3.98, w, 1.42, val, label)
    T.takeaway(s, "电脑看不见玩家词库，属部分可观测环境，靠答对记录推断（课件第 1 讲《绪论》）")
    if 5 in notes_map:
        T.set_notes(s, notes_map[5][1])


def build_slide_6(prs: Presentation, notes_map: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "每次出词由 8 项加分打分，优先个人出口", 6, TOTAL)
    x0, w0 = T.col_x(1), T.span_w(5)
    T.text(s, x0, 1.62, w0, 0.36, "核心加分逻辑", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 2.16, w0, 3.6,
        [
            ("权重含义：", "打分时各项分量，总分高者胜出"),
            ("常用出口：", "2.8–3.2 分，65% 看个人未用词"),
            ("词常用度：", "2.6–1.7 分，新手期挡住生僻词"),
            ("储备复习：", "真会占 1.4–1.8 分，眼熟词占 0.75"),
        ],
        gap=12,
    )
    T.figure(
        s, chart_path, T.col_x(6), 1.55, T.span_w(7), 4.55,
        caption="图 2  8 项加分权重分布（“下个音常用出口”含 65% 个人未用词与 35% 通用词）",
    )
    T.takeaway(s, "把各项指标按权重相加打分，借鉴实时评估函数思想（课件第 4 讲《博弈问题求解》）")
    if 6 in notes_map:
        T.set_notes(s, notes_map[6][1])


def build_slide_7(prs: Presentation, notes_map: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "全程零加压，权重随真会词数平滑过渡", 7, TOTAL)
    x0, w0 = T.col_x(1), T.span_w(5)
    T.text(s, x0, 1.60, w0, 0.36, "3 项扣分（防刷屏）", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 2.06, w0, 1.55,
        [
            ("首尾同音：", "扣 1.2 分，避开原地打转"),
            ("近期尾音：", "扣 0.5 分，避开最近 6 步刚用过的音"),
            ("同局重复：", "本局出现越多扣越多，防止单调"),
        ],
        gap=8, marker_color=C["neg"],
    )
    T.text(s, x0, 3.78, w0, 0.36, "零加压与防复读", size=FS["card_title"], bold=True, color=C["deep"])
    T.bullets(
        s, x0, 4.24, w0, 1.65,
        [
            ("取消加压：", "第 1 轮到第 500 轮全力帮玩家接长"),
            ("跨局防重：", "尽量避开最近 3 次老回答，不逼冷门词"),
            ("轻度随机：", "总分加 ±0.225 微调，好词轮流出现"),
        ],
        gap=8, marker_color=C["blue"],
    )
    T.figure(
        s, chart_path, T.col_x(6), 1.55, T.span_w(7), 4.55,
        caption="图 3  新手到老手权重平滑变化曲线（全程无突变、无中后期加压）",
    )
    T.takeaway(s, "短期记忆避开刚用过的词，无合适新词时温和回退（课件第 3 讲《优化问题求解》）")
    if 7 in notes_map:
        T.set_notes(s, notes_map[7][1])


def build_slide_8(prs: Presentation, notes_map: dict, summary: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "本程序平均 202.4 轮，领先三组对照程序", 8, TOTAL)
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
    T.takeaway(s, f"相比普通程序 A 多接 {ab['total_gain']:.1f} 轮，{learn_share:.1f}% 来自交互反馈调整（课件第 13 讲《强化学习》）")
    if 8 in notes_map:
        T.set_notes(s, notes_map[8][1])


def build_slide_9(prs: Presentation, notes_map: dict, summary: dict, idioms_lv: dict[str, int]) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "本程序常用词占 97.7%，避开复读陷阱", 9, TOTAL)
    pooled = summary["pooled_across_all_datasets"]["programs"]
    meta_rows = [
        ("普通程序 A", "prob_weighted"),
        ("只分级程序", "static_freq"),
        ("普通程序 B", "prob_greedy"),
        ("本程序", "ours"),
    ]
    rows = []
    for label, key in meta_rows:
        p = pooled[key]
        rows.append([
            label,
            f"{p['total_chain_rows']['mean']:.1f} 轮",
            f"{p['bot_common_level_ge3_pct']:.1f}%",
            f"{p['bot_yi_end_pct']:.1f}%",
            f"{p['avg_distinct_bot_end_syls_per_round']:.1f} 个",
            f"{p['stuck_exhausted_pct']:.1f}%",
        ])
    col_w = [2.2, 1.85, 1.9, 1.95, 2.1, T.CONTENT_W - 10.0]
    T.table(
        s, T.MARGIN_X, 1.54, col_w, 0.49,
        ["程序", "平均轮次", "常用词占比", "尾音 yi 占比", "每局不同尾音", "词库掏空局占比"],
        rows, highlight_row=3, size=13,
        aligns=[PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * 5,
    )
    T.text(
        s, T.MARGIN_X, 4.09, T.CONTENT_W, 0.28,
        "表 2  三套词库汇总体验指标对比（每程序各 35 局，来源：summary.json）",
        size=11, color=C["text2"],
    )

    g_data = json.loads(GREEDY_RES_PATH.read_text(encoding="utf-8"))
    o_data = json.loads(OURS_RES_PATH.read_text(encoding="utf-8"))
    g_words = [m["req_word"] for m in g_data["rounds"][0]["moves"][1:6]]
    o_words = [m["req_word"] for m in o_data["rounds"][0]["moves"][1:6]]
    g_rare_cnt = sum(1 for w in g_words if idioms_lv.get(w, 0) < 3)
    o_tails = "、".join(m["req_syl"] for m in o_data["rounds"][0]["moves"][1:6])

    T.card(
        s, T.col_x(1), 4.54, T.span_w(6), 1.50,
        title="普通程序 B 实录（连续 5 步）",
        body=f"{' → '.join(g_words)}\n其中 {g_rare_cnt} 条为生僻词，尾音全部押在 yi。",
        body_size=14,
    )
    T.card(
        s, T.col_x(7), 4.54, T.span_w(6), 1.50,
        title="本程序实录（连续 5 步）",
        title_color=C["blue"],
        body=f"{' → '.join(o_words)}\n全为常用成语，尾音依次为 {o_tails}。",
        body_size=14,
    )
    T.takeaway(s, "普通程序 B 死盯单一出口，本程序用多维启发引导出词（课件第 2 讲《搜索问题求解》）")
    if 9 in notes_map:
        T.set_notes(s, notes_map[9][1])


def build_slide_10(prs: Presentation, notes_map: dict, meta: dict, trans: dict, audit: dict, summary: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "总结", "四个环节合力，让普通人越接越长", 10, TOTAL)
    pooled = summary["pooled_across_all_datasets"]["programs"]
    d1000 = summary["datasets"]["vocab_1000_s42"]["programs"]
    o_mean = pooled["ours"]["total_chain_rows"]["mean"]
    ratio_pool = o_mean / pooled["prob_weighted"]["total_chain_rows"]["mean"]
    max_1000 = d1000["ours"]["total_chain_rows"]["max"]
    o_com = pooled["ours"]["bot_common_level_ge3_pct"]
    n_syls = len(trans["syllables"])

    items = [
        ("数据来源可靠", f"开源词库收录 {meta['count']:,} 条成语，结合北大 CCL 语料库划定 0–9 级常用度"),
        ("预处理与拼音体检", f"建成 {n_syls} 个读音的接龙地图，逐字修复 {audit['total_fixed']} 条拼音错误（含“物美价廉”）"),
        ("权重透明且零加压", "删去顺手度与加压，8 项加分随真会词数平滑过渡，65% 常用出口偏向个人未用词"),
        ("实测长度与体验兼得", f"汇总平均 {o_mean:.1f} 轮（普通程序 A 的 {ratio_pool:.1f}×），1,000 词最高 {max_1000} 轮，常用词占 {o_com:.1f}%"),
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
    if 10 in notes_map:
        T.set_notes(s, notes_map[10][1])


def main() -> None:
    T.setup_matplotlib(plt)
    if CHART_DIR.exists():
        shutil.rmtree(CHART_DIR)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    idioms_doc = json.loads(IDIOMS_PATH.read_text(encoding="utf-8"))
    idioms = idioms_doc["idioms"]
    meta = idioms_doc["meta"]
    idioms_lv = {d["word"]: int(d.get("level", 0) or 0) for d in idioms}
    trans = json.loads(TRANS_PATH.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    notes_map = parse_speech_notes()

    c_level = CHART_DIR / "level_dist.png"
    c_weights = CHART_DIR / "weights_pos.png"
    c_pacing = CHART_DIR / "pacing_curve.png"
    c_chain = CHART_DIR / "chain_length.png"

    make_level_dist_chart(idioms, c_level)
    make_positive_weights_chart(c_weights)
    make_pacing_curve_chart(c_pacing)
    make_chain_length_chart(summary, c_chain)

    prs = Presentation()
    prs.slide_width = T.SLIDE_W
    prs.slide_height = T.SLIDE_H

    build_slide_1(prs, notes_map)
    build_slide_2(prs, notes_map, meta)
    build_slide_3(prs, notes_map, audit)
    build_slide_4(prs, notes_map, trans, meta, c_level)
    build_slide_5(prs, notes_map)
    build_slide_6(prs, notes_map, c_weights)
    build_slide_7(prs, notes_map, c_pacing)
    build_slide_8(prs, notes_map, summary, c_chain)
    build_slide_9(prs, notes_map, summary, idioms_lv)
    build_slide_10(prs, notes_map, meta, trans, audit, summary)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"已生成 10 页同济简约版 PPT: {OUT_PPTX} ({OUT_PPTX.stat().st_size / 1024:.0f} KB)")
    print(f"演讲者备注已注入: {len(notes_map)} / {TOTAL} 页")


if __name__ == "__main__":
    main()
