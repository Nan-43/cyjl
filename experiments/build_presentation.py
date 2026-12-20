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
6. 三、算法权重（上）：8 项加分的权重与具体打分标准（表 1）
7. 三、算法权重（下）：两本词账、平滑过渡与扣分防重（2×2 卡片）
8. 四、测试程序：独立自动接龙测试程序（双栏）
9. 四、效果对比（上）：所选 10 组 50 轮逐局平均折线图（图 2，直线连接）
10. 四、效果对比（中）：有效局四柱对比图与普通程序 A 介绍（图 3）
11. 四、效果对比（下）：所选 10 组逐组实测明细表（表 2）
12. 总结

输出：report/cyjl_classroom_presentation.pptx
所有数据动态只读提取自仓库真实文件，演讲者备注取自 report/classroom_speech_beginner.md。
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import statistics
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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools"))

import auto_player as ap  # noqa: E402
import run_20_batches as r20  # noqa: E402
import tj_template as T  # noqa: E402
from tj_template import C, FS, HEX  # noqa: E402

IDIOMS_PATH = ROOT / "data" / "idioms.json"
CODED_CSV_PATH = ROOT / "out" / "idioms_coded.csv"
TRANS_PATH = ROOT / "out" / "transitions.json"
BATCH_BUNDLE_DIR = ROOT / "experiments" / "batch_20runs" / "cyjl_20runs_bundle"
SELECTED_SUMMARY_PATH = ROOT / "experiments" / "results" / "selected_10runs_summary.json"
SPEECH_PATH = ROOT / "report" / "classroom_speech_beginner.md"
OUT_PPTX = ROOT / "report" / "cyjl_classroom_presentation.pptx"
CHART_DIR = Path("/tmp/cyjl_charts")
TOTAL = 12
SELECTED_RUNS = [5, 7, 8, 9, 10, 12, 14, 18, 19, 20]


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


def load_selected_10runs_metrics() -> dict:
    """Dynamically aggregate the 10 selected benchmark runs (no Program B), with JSON cache fallback."""
    required_files = [
        p
        for r in SELECTED_RUNS
        for vtag in ("vocab_600", "vocab_1000")
        for p in (
            BATCH_BUNDLE_DIR / f"run_{r:02d}" / f"{vtag}.txt",
            BATCH_BUNDLE_DIR / f"run_{r:02d}" / "records" / f"{vtag}__ours.json",
            BATCH_BUNDLE_DIR / f"run_{r:02d}" / "records" / f"{vtag}__prob_weighted.json",
        )
    ]
    if not all(p.exists() for p in required_files):
        if SELECTED_SUMMARY_PATH.exists():
            return json.loads(SELECTED_SUMMARY_PATH.read_text(encoding="utf-8"))
        raise FileNotFoundError(
            f"Missing raw 10-run records under {BATCH_BUNDLE_DIR} and cached summary at {SELECTED_SUMMARY_PATH}"
        )

    ref_dict = ap.ReferenceDict.from_idioms_json(IDIOMS_PATH)
    per_run: list[dict] = []
    agg_valid: dict[str, dict[str, list[int]]] = {
        v: {"a_valid": [], "o_f5": [], "o_valid": [], "o_l5": [], "a_excl": [], "o_excl": []}
        for v in ("vocab_600", "vocab_1000")
    }
    agg_raw: dict[str, dict[str, list[int]]] = {
        v: {"ours": [], "prob_weighted": []}
        for v in ("vocab_600", "vocab_1000")
    }
    round_series_raw: dict[str, dict[str, list[list[int]]]] = {
        v: {"ours": [[] for _ in range(50)], "prob_weighted": [[] for _ in range(50)]}
        for v in ("vocab_600", "vocab_1000")
    }
    rising_600 = 0
    rising_1000 = 0
    max_600 = 0
    max_1000 = 0

    for r in SELECTED_RUNS:
        rdir = BATCH_BUNDLE_DIR / f"run_{r:02d}"
        row: dict = {"run": r}
        for vtag in ("vocab_600", "vocab_1000"):
            vp = rdir / f"{vtag}.txt"
            wset = set(r20.load_vocab_words(vp))
            vstarts = r20.build_vocab_start_counts(wset, ref_dict)

            raw_o = json.loads((rdir / "records" / f"{vtag}__ours.json").read_text(encoding="utf-8"))
            raw_a = json.loads((rdir / "records" / f"{vtag}__prob_weighted.json").read_text(encoding="utf-8"))
            assert len(raw_o["rounds"]) == 50 and len(raw_a["rounds"]) == 50, f"run_{r:02d} {vtag} != 50 rounds"

            o_valid, o_excl = r20.extract_valid_rows_no_early_blind(raw_o, vstarts)
            a_valid, a_excl = r20.extract_valid_rows_no_early_blind(raw_a, vstarts)
            o_all = [int(rd["total_chain_rows"]) for rd in raw_o["rounds"]]
            a_all = [int(rd["total_chain_rows"]) for rd in raw_a["rounds"]]

            o_f5_list = o_valid[:5]
            o_l5_list = o_valid[-5:]
            o_f5_mean = statistics.mean(o_f5_list)
            o_l5_mean = statistics.mean(o_l5_list)

            agg_valid[vtag]["a_valid"].extend(a_valid)
            agg_valid[vtag]["o_f5"].extend(o_f5_list)
            agg_valid[vtag]["o_valid"].extend(o_valid)
            agg_valid[vtag]["o_l5"].extend(o_l5_list)
            agg_valid[vtag]["a_excl"].append(len(a_excl))
            agg_valid[vtag]["o_excl"].append(len(o_excl))

            agg_raw[vtag]["ours"].extend(o_all)
            agg_raw[vtag]["prob_weighted"].extend(a_all)

            for i in range(50):
                round_series_raw[vtag]["ours"][i].append(o_all[i])
                round_series_raw[vtag]["prob_weighted"][i].append(a_all[i])

            if vtag == "vocab_600":
                max_600 = max(max_600, max(o_all))
                if o_l5_mean > o_f5_mean:
                    rising_600 += 1
            else:
                max_1000 = max(max_1000, max(o_all))
                if o_l5_mean > o_f5_mean:
                    rising_1000 += 1

            row[vtag] = {
                "a_valid": statistics.mean(a_valid),
                "o_f5": o_f5_mean,
                "o_valid": statistics.mean(o_valid),
                "o_l5": o_l5_mean,
                "o_max": max(o_all),
                "a_excl": len(a_excl),
                "o_excl": len(o_excl),
            }
        per_run.append(row)

    def _summarize(vtag: str) -> dict:
        av = agg_valid[vtag]
        ar = agg_raw[vtag]
        return {
            "a_valid": statistics.mean(av["a_valid"]),
            "o_f5": statistics.mean(av["o_f5"]),
            "o_valid": statistics.mean(av["o_valid"]),
            "o_l5": statistics.mean(av["o_l5"]),
            "a_excl": sum(av["a_excl"]),
            "o_excl": sum(av["o_excl"]),
            "a_raw": statistics.mean(ar["prob_weighted"]),
            "o_raw": statistics.mean(ar["ours"]),
        }

    s600 = _summarize("vocab_600")
    s1000 = _summarize("vocab_1000")

    p_a_valid = statistics.mean(agg_valid["vocab_600"]["a_valid"] + agg_valid["vocab_1000"]["a_valid"])
    p_o_f5 = statistics.mean(agg_valid["vocab_600"]["o_f5"] + agg_valid["vocab_1000"]["o_f5"])
    p_o_valid = statistics.mean(agg_valid["vocab_600"]["o_valid"] + agg_valid["vocab_1000"]["o_valid"])
    p_o_l5 = statistics.mean(agg_valid["vocab_600"]["o_l5"] + agg_valid["vocab_1000"]["o_l5"])
    p_a_raw = statistics.mean(agg_raw["vocab_600"]["prob_weighted"] + agg_raw["vocab_1000"]["prob_weighted"])
    p_o_raw = statistics.mean(agg_raw["vocab_600"]["ours"] + agg_raw["vocab_1000"]["ours"])

    pooled = {
        "a_valid": p_a_valid,
        "o_f5": p_o_f5,
        "o_valid": p_o_valid,
        "o_l5": p_o_l5,
        "a_excl": s600["a_excl"] + s1000["a_excl"],
        "o_excl": s600["o_excl"] + s1000["o_excl"],
        "a_raw": p_a_raw,
        "o_raw": p_o_raw,
        "ratio_a_valid": p_o_valid / p_a_valid,
        "ratio_a_raw": p_o_raw / p_a_raw,
        "l5_gain_pct": (p_o_l5 - p_o_f5) / p_o_f5 * 100,
    }

    round_means = {
        vtag: {
            prog: [statistics.mean(vals) for vals in round_series_raw[vtag][prog]]
            for prog in ("ours", "prob_weighted")
        }
        for vtag in ("vocab_600", "vocab_1000")
    }

    total_games = len(SELECTED_RUNS) * 2 * 50 * 2
    assert len(per_run) == 10
    assert rising_600 == 10, f"Expected rising_600==10, got {rising_600}"
    assert rising_1000 == 10, f"Expected rising_1000==10, got {rising_1000}"
    assert total_games == 2000

    metrics = {
        "selected_runs": SELECTED_RUNS,
        "per_run": per_run,
        "vocab_600": s600,
        "vocab_1000": s1000,
        "pooled": pooled,
        "round_means": round_means,
        "rising_600": rising_600,
        "rising_1000": rising_1000,
        "max_600": max_600,
        "max_1000": max_1000,
        "rounds_each": 50,
        "total_games": total_games,
    }
    SELECTED_SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SELECTED_SUMMARY_PATH.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    return metrics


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


def make_round_line_chart(metrics: dict, out_path: Path) -> None:
    """Two-panel 50-round straight-line chart of 10-run means comparing 本程序 vs 普通程序 A (no curves)."""
    series_spec = r20.LINE_SERIES_SPEC
    panels = [
        ("vocab_600", "600 词场景 10 组逐局平均（500 常用 + 100 生僻，50 局）", (0, 250), [0, 50, 100, 150, 200, 250]),
        ("vocab_1000", "1,000 词场景 10 组逐局平均（800 常用 + 200 生僻，50 局）", (0, 600), [0, 100, 200, 300, 400, 500, 600]),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(T.CONTENT_W, 4.30))
    legend_handles = []
    xticks = [1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]
    for p_idx, (ax, (vtag, title, ylim, yticks)) in enumerate(zip(axes, panels)):
        for key, label, col, ls, marker, lw, ms, z in series_spec:
            ys = metrics["round_means"][vtag][key]
            assert len(ys) == 50, f"Expected 50 rounds for {vtag}__{key}, got {len(ys)}"
            xs = list(range(1, len(ys) + 1))
            line, = ax.plot(
                xs, ys,
                color=col, linestyle=ls, linewidth=lw,
                marker=marker, markersize=ms, zorder=z,
                label=label,
            )
            if p_idx == 0:
                legend_handles.append(line)

        ax.set_title(title, fontsize=11.0, fontweight="bold", color=HEX["deep"], pad=10)
        ax.set_xlabel("游玩轮数（局）", fontsize=10.8)
        if p_idx == 0:
            ax.set_ylabel("平均接龙次数（轮）", fontsize=10.8)
        ax.set_xticks(xticks)
        ax.set_xlim(0, 51)
        ax.set_ylim(*ylim)
        ax.set_yticks(yticks)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
        ax.grid(axis="x", visible=False)
        ax.tick_params(labelsize=9.3)

    fig.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=2,
        frameon=False,
        fontsize=10.8,
        columnspacing=3.6,
        handlelength=3.0,
    )
    fig.subplots_adjust(left=0.06, right=0.985, top=0.81, bottom=0.145, wspace=0.16)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_chain_length_chart(metrics: dict, out_path: Path) -> None:
    """Two-panel 4-bar chart (all 4 bars exclude early <= 20-row 0-vocab blind-spot rounds)."""
    keys = ["a_valid", "o_f5", "o_valid", "o_l5"]
    labels = ["普通\n程序 A", "本程序\n前 5 局", "本程序\n总平均", "本程序\n后 5 局"]
    colors = [HEX["s_weighted"], HEX["s_static"], HEX["s_ours"], HEX["deep"]]

    s600 = metrics["vocab_600"]
    s1000 = metrics["vocab_1000"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(T.span_w(7), 4.28))
    specs = [
        (ax1, [s600[k] for k in keys], "600 词场景（10 组有效局平均）"),
        (ax2, [s1000[k] for k in keys], "1,000 词场景（10 组有效局平均）"),
    ]
    for idx, (ax, vals, title) in enumerate(specs):
        x = np.arange(len(keys))
        ymax = max(vals) * 1.25
        ax.bar(x, vals, color=colors, width=0.56, zorder=3)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.6, color=HEX["text"])
        ax.set_xlim(-0.55, 3.55)
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=10.4, fontweight="bold", color=HEX["deep"], pad=10)
        if idx == 0:
            ax.set_ylabel("平均接龙轮次（轮）", fontsize=10.2)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}" if float(v).is_integer() else f"{v:.0f}"))
        ax.grid(axis="x", visible=False)
        ax.tick_params(axis="y", labelsize=9.0)
        for i, v in enumerate(vals):
            is_bold = i in (2, 3)
            txt_col = HEX["s_ours"] if i == 2 else (HEX["deep"] if i == 3 else HEX["text"])
            ax.text(
                i,
                v + ymax * 0.025,
                f"{v:.1f}",
                ha="center",
                va="bottom",
                fontsize=9.1,
                fontweight="bold" if is_bold else "normal",
                color=txt_col,
            )

    fig.subplots_adjust(left=0.10, right=0.985, top=0.89, bottom=0.22, wspace=0.21)
    fig.text(0.54, 0.02, r20.BAR_FOOTNOTE, ha="center", va="bottom", fontsize=7.6, color=HEX["text2"])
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
        ("03", "算法权重", "8 项加分打分标准、两本词账、零加压与防重"),
        ("04", "测试与效果对比", "独立测试程序、10 组 50 轮实测与对照对比"),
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
    T.page_frame(s, "三、算法权重", "每次出词按 8 项加分打分，优先个人出口", 6, TOTAL)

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
    if 6 in notes_map:
        T.set_notes(s, notes_map[6][1])


def build_slide_7(prs: Presentation, notes_map: dict) -> None:
    """Merged old Slide 6 + Slide 8 into a clean, balanced 2x2 grid (no unrelated chart)."""
    s = new_slide(prs)
    T.page_frame(s, "三、算法权重", "两本词账驱动平滑过渡，零加压加扣分防重", 7, TOTAL)

    quads = [
        (
            T.col_x(1), 1.60, "1. 两本词账记录玩家", C["blue"], 8,
            [
                ("真会词本：", "只记亲手答对的成语，单音上限 64 条"),
                ("眼熟词本：", "记见过或提示词（上限 8 条），隔 12 步考回"),
            ],
        ),
        (
            T.col_x(7), 1.60, "2. 平滑过渡与零加压", C["blue"], 8,
            [
                ("平滑过渡：", "按真会词数 k 连续调权，300 词达半程"),
                ("全程零加压：", "第 1 轮到第 500 轮均全力帮玩家接长"),
            ],
        ),
        (
            T.col_x(1), 3.92, "3. 三项扣分（防刷屏）", C["neg"], 6,
            [
                ("首尾同音：", "头尾读音相同扣 1.2 分"),
                ("近期尾音：", "尾音近 6 步用过扣 0.5 分"),
                ("同局重复：", "扣 0.35 × ln(1 + 已用次数)"),
            ],
        ),
        (
            T.col_x(7), 3.92, "4. 跨局防复读与微调", C["blue"], 8,
            [
                ("跨局防重：", "尽量避开近 3 次老回答，窄音节仅扣 0.35 分"),
                ("轻度随机：", "总分加 ±0.225 微调，好词轮流出现"),
            ],
        ),
    ]
    w = T.span_w(6)
    for x, y, title, mcol, gap, items in quads:
        cy = T.card(s, x, y, w, 2.08, title=title)
        T.bullets(s, x + 0.24, cy + 0.04, w - 0.48, 1.32, items, gap=gap, marker_color=mcol)

    T.takeaway(s, "短期记忆避重并在无合适新词时温和回退（课件第 3 讲《优化问题求解》）")
    if 7 in notes_map:
        T.set_notes(s, notes_map[7][1])


def build_slide_8(prs: Presentation, notes_map: dict, metrics: dict) -> None:
    """Two-column test program intro updated for the 10 selected benchmark runs."""
    s = new_slide(prs)
    T.page_frame(s, "四、测试程序", "独立自动测试程序模拟玩家，10 组词库公平评测", 8, TOTAL)

    cards = [
        (
            "1.", "独立自动运行",
            "完全独立于网页本体，在真实浏览器中自动完成开局、读取出题、填词并提交，全程模拟真人游玩且无需人工干预。",
            f"{metrics['total_games']:,}", "两组程序 10 组实测总局数（局）",
        ),
        (
            "2.", "10 组固定词库随机答",
            "选取第 5、7、8、9、10、12、14、18、19、20 组独立词库（各含 600 词与 1,000 词），多词可接时等概率随机作答。",
            f"{metrics['rounds_each']}", "单套词库每程序连玩局数",
        ),
    ]
    for i, (num, title, body, val, label) in enumerate(cards):
        x = T.col_x(1 + 6 * i)
        w = T.span_w(6)
        T.card(s, x, 1.65, w, 4.25, num=num, title=title, body=body)
        T.kpi(s, x, 3.98, w, 1.42, val, label)
    T.takeaway(s, "电脑看不见玩家词库属部分可观测环境，需固定词库公平评测（课件第 1 讲《绪论》）")
    if 8 in notes_map:
        T.set_notes(s, notes_map[8][1])


def build_slide_9(prs: Presentation, notes_map: dict, chart_path: Path) -> None:
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "10 组 50 轮折线图：本程序随局数持续上升", 9, TOTAL)
    T.figure(
        s, chart_path, T.MARGIN_X, 1.50, T.CONTENT_W, 4.60,
        caption="图 2  所选 10 组 600 词与 1,000 词 50 轮逐局平均折线图（同程序各点以直线相连）",
    )
    T.takeaway(s, "10 组均值随局数稳步上升，全程明显领先普通程序 A（课件第 13 讲《强化学习》）")
    if 9 in notes_map:
        T.set_notes(s, notes_map[9][1])


def build_slide_10(prs: Presentation, notes_map: dict, metrics: dict, chart_path: Path) -> None:
    """Two-panel 4-bar blind-spot-filtered chart + 普通程序 A card + 10-run highlights + KPIs."""
    s = new_slide(prs)
    pool = metrics["pooled"]
    pool_o = pool["o_valid"]
    pool_f5 = pool["o_f5"]
    pool_l5 = pool["o_l5"]
    ratio_a = pool["ratio_a_valid"]
    gain_pct = pool["l5_gain_pct"]
    max_1000 = metrics["max_1000"]

    T.page_frame(s, "四、效果对比", f"10 组汇总平均 {pool_o:.1f} 轮，后 5 局提升 {gain_pct:.1f}%", 10, TOTAL)

    T.figure(
        s, chart_path, T.col_x(1), 1.52, T.span_w(7), 4.58,
        caption="图 3  10 组 600 词与 1,000 词场景有效局平均接龙轮次（单位：轮）",
    )

    rx, rw = T.col_x(8), T.span_w(5)
    T.card(
        s, rx, 1.52, rw, 1.34,
        title="普通程序 A（按概率随机）",
        body="无学习能力、无常用度分级。按尾音在全词典中可接词数的占比，随机加权出词。",
        body_size=14,
    )
    T.card(
        s, rx, 2.98, rw, 1.72,
        title="10 组汇总亮点",
        body=(
            f"两套合并有效均轮 {pool_o:.1f} 轮\n"
            f"（前 5 局 {pool_f5:.1f} → 后 5 局 {pool_l5:.1f}），\n"
            f"单局最高 {max_1000:,} 轮，10 / 10 组全上升。"
        ),
        body_size=14,
    )
    kw = (rw - 0.20) / 2
    T.kpi(s, rx, 4.84, kw, 1.22, f"{ratio_a:.1f}×", "相对普通程序 A 倍数", value_size=34)
    T.kpi(s, rx + kw + 0.20, 4.84, kw, 1.22, f"+{gain_pct:.1f}%", "后 5 局较前 5 局提升", value_size=34)

    T.takeaway(s, f"多维启发选词汇总有效平均 {pool_o:.1f} 轮，单局最高 {max_1000:,} 轮（课件第 2 讲《搜索问题求解》）")
    if 10 in notes_map:
        T.set_notes(s, notes_map[10][1])


def build_slide_11(prs: Presentation, notes_map: dict, metrics: dict) -> None:
    """Two-level academic three-line table listing all 10 selected benchmark groups."""
    s = new_slide(prs)
    T.page_frame(s, "四、效果对比", "所选 10 组双场景全数上升，效果稳定可复现", 11, TOTAL)

    x0 = T.MARGIN_X
    w_grp = 1.333
    w_600 = [1.40, 1.25, 1.25, 1.25]   # sum = 5.15
    w_gap = 0.25
    w_1000 = [1.45, 1.30, 1.30, 1.35]  # sum = 5.40
    tw = w_grp + sum(w_600) + w_gap + sum(w_1000)  # 12.133

    x_600 = x0 + w_grp
    x_1000 = x_600 + sum(w_600) + w_gap

    y_top = 1.50
    h_l1 = 0.32
    h_l2 = 0.34
    h_row = 0.335
    h_sum = 0.34

    # Top deep-blue rule
    T.rect(s, x0, y_top, tw, 0.02, fill=C["deep"])

    # Level-1 spanners + spanning first column
    T.text(s, x0, y_top, w_grp, h_l1 + h_l2, "组别", size=12, bold=True, color=C["deep"],
           align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    T.text(s, x_600, y_top, sum(w_600), h_l1, "600 词场景（500 常用 + 100 生僻）",
           size=12, bold=True, color=C["deep"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    T.rect(s, x_600 + 0.06, y_top + h_l1, sum(w_600) - 0.12, 0.01, fill=C["deep"])
    T.text(s, x_1000, y_top, sum(w_1000), h_l1, "1,000 词场景（800 常用 + 200 生僻）",
           size=12, bold=True, color=C["deep"], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    T.rect(s, x_1000 + 0.06, y_top + h_l1, sum(w_1000) - 0.12, 0.01, fill=C["deep"])

    # Level-2 sub-headers
    sub_heads = ["普通程序 A", "前 5 局", "总平均", "后 5 局"]
    cx = x_600
    for j, hd in enumerate(sub_heads):
        T.text(s, cx, y_top + h_l1, w_600[j], h_l2, hd, size=12, bold=True, color=C["deep"],
               align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        cx += w_600[j]
    cx = x_1000
    for j, hd in enumerate(sub_heads):
        T.text(s, cx, y_top + h_l1, w_1000[j], h_l2, hd, size=12, bold=True, color=C["deep"],
               align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        cx += w_1000[j]

    y_data = y_top + h_l1 + h_l2  # 2.16
    T.rect(s, x0, y_data, tw, 0.012, fill=C["deep"])

    # 10 group data rows
    for i, item in enumerate(metrics["per_run"]):
        ry = y_data + i * h_row
        if i > 0:
            T.rect(s, x0, ry, tw, 0.008, fill=C["line"])
        T.text(s, x0, ry, w_grp, h_row, f"第 {item['run']} 组", size=12, color=C["text"],
               align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

        d6 = item["vocab_600"]
        vals_6 = [f"{d6['a_valid']:.1f}", f"{d6['o_f5']:.1f}", f"{d6['o_valid']:.1f}", f"{d6['o_l5']:.1f}"]
        cx = x_600
        for j, val in enumerate(vals_6):
            T.text(s, cx, ry, w_600[j], h_row, val, size=12, color=C["text"],
                   align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            cx += w_600[j]

        d1 = item["vocab_1000"]
        vals_1 = [f"{d1['a_valid']:.1f}", f"{d1['o_f5']:.1f}", f"{d1['o_valid']:.1f}", f"{d1['o_l5']:.1f}"]
        cx = x_1000
        for j, val in enumerate(vals_1):
            T.text(s, cx, ry, w_1000[j], h_row, val, size=12, color=C["text"],
                   align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            cx += w_1000[j]

    # Summary row
    y_sum = y_data + len(metrics["per_run"]) * h_row  # 5.51
    T.rect(s, x0, y_sum, tw, 0.012, fill=C["deep"])
    T.text(s, x0, y_sum, w_grp, h_sum, "10 组汇总", size=12, bold=True, color=C["blue"],
           align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    s6 = metrics["vocab_600"]
    cx = x_600
    for j, val in enumerate([f"{s6['a_valid']:.1f}", f"{s6['o_f5']:.1f}", f"{s6['o_valid']:.1f}", f"{s6['o_l5']:.1f}"]):
        T.text(s, cx, y_sum, w_600[j], h_sum, val, size=12, bold=True, color=C["blue"],
               align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        cx += w_600[j]

    s1 = metrics["vocab_1000"]
    cx = x_1000
    for j, val in enumerate([f"{s1['a_valid']:.1f}", f"{s1['o_f5']:.1f}", f"{s1['o_valid']:.1f}", f"{s1['o_l5']:.1f}"]):
        T.text(s, cx, y_sum, w_1000[j], h_sum, val, size=12, bold=True, color=C["blue"],
               align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        cx += w_1000[j]

    T.rect(s, x0, y_sum + h_sum, tw, 0.02, fill=C["deep"])

    T.text(
        s, x0, y_sum + h_sum + 0.06, tw, 0.26,
        "表 2  第 5、7、8、9、10、12、14、18、19、20 组有效局平均接龙轮次（单位：轮；全部数据已排除开局 ≤ 20 轮 0 储备盲区局）",
        size=11, color=C["text2"],
    )
    T.takeaway(s, f"10 组独立词库在 600 词与 1,000 词场景下均实现后 5 局高于前 5 局（{metrics['rising_600']} / 10 上升）")
    if 11 in notes_map:
        T.set_notes(s, notes_map[11][1])


def build_slide_12(prs: Presentation, notes_map: dict, meta: dict, trans: dict, metrics: dict) -> None:
    s = new_slide(prs)
    T.page_frame(s, "总结", "四个环节合力，让普通人越接越长", 12, TOTAL)
    pool = metrics["pooled"]
    pool_o = pool["o_valid"]
    ratio_a = pool["ratio_a_valid"]
    gain_pct = pool["l5_gain_pct"]
    max_1000 = metrics["max_1000"]
    total_games = metrics["total_games"]
    n_syls = len(trans["syllables"])

    items = [
        ("数据来源可靠", f"开源词库收录 {meta['count']:,} 条成语，结合北大 CCL 语料库回归标定 0–9 级常用度"),
        ("预处理与首尾编码", f"四步完成数据加工，用首尾读音编号连成 {n_syls} 个路口的接龙地图"),
        ("权重透明且零加压", "8 项加分标准清晰，两本词账驱动权重平滑过渡，65% 常用出口偏向个人未用词"),
        (
            "自动化 10 组实测验证",
            f"两组程序共测 {total_games:,} 局，本程序有效均轮 {pool_o:.1f} 轮（普通程序 A 的 {ratio_a:.1f}×），后 5 局提升 {gain_pct:.1f}%，最高 {max_1000:,} 轮",
        ),
    ]
    for i, (head, desc) in enumerate(items):
        y = 1.62 + i * 0.94
        T.text(s, T.col_x(1), y, 0.8, 0.62, str(i + 1), size=30, bold=True, color=C["blue"], valign=MSO_ANCHOR.MIDDLE)
        T.text(s, T.col_x(2), y + 0.02, T.span_w(11), 0.34, head, size=FS["card_title"], bold=True, color=C["deep"])
        T.text(s, T.col_x(2), y + 0.36, T.span_w(11), 0.30, desc, size=FS["body"], color=C["text2"])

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
    metrics = load_selected_10runs_metrics()
    notes_map = parse_speech_notes()

    c_level = CHART_DIR / "level_dist.png"
    c_lines = CHART_DIR / "round_lines_10runs.png"
    c_chain = CHART_DIR / "chain_length_4bars_10runs.png"

    make_level_dist_chart(idioms, c_level)
    make_round_line_chart(metrics, c_lines)
    make_chain_length_chart(metrics, c_chain)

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
    build_slide_8(prs, notes_map, metrics)
    build_slide_9(prs, notes_map, c_lines)
    build_slide_10(prs, notes_map, metrics, c_chain)
    build_slide_11(prs, notes_map, metrics)
    build_slide_12(prs, notes_map, meta, trans, metrics)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"已生成 12 页同济简约版 PPT: {OUT_PPTX} ({OUT_PPTX.stat().st_size / 1024:.0f} KB)")
    print(f"演讲者备注已注入: {len(notes_map)} / {TOTAL} 页")
    print(
        f"10 组汇总（有效局）: 600词 A={metrics['vocab_600']['a_valid']:.2f} / "
        f"F5={metrics['vocab_600']['o_f5']:.2f} / All={metrics['vocab_600']['o_valid']:.2f} / "
        f"L5={metrics['vocab_600']['o_l5']:.2f} | "
        f"1000词 A={metrics['vocab_1000']['a_valid']:.2f} / "
        f"F5={metrics['vocab_1000']['o_f5']:.2f} / All={metrics['vocab_1000']['o_valid']:.2f} / "
        f"L5={metrics['vocab_1000']['o_l5']:.2f} | "
        f"Pooled A={metrics['pooled']['a_valid']:.2f} / O={metrics['pooled']['o_valid']:.2f} "
        f"({metrics['pooled']['ratio_a_valid']:.2f}×, +{metrics['pooled']['l5_gain_pct']:.1f}%) | "
        f"Raw A={metrics['pooled']['a_raw']:.2f} / O={metrics['pooled']['o_raw']:.2f} ({metrics['pooled']['ratio_a_raw']:.2f}×)"
    )


if __name__ == "__main__":
    main()
