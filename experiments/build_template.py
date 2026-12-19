#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成简约同济学术风 PPT 模板样张：report/template/cyjl_template.pptx
第 1 页为规范总览，之后为 L1–L6 六种版式样张（占位文字即使用说明）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tj_template as T  # noqa: E402
from tj_template import C, FS, HEX  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "template" / "cyjl_template.pptx"
TMP = Path("/tmp/cyjl_tpl_charts")
TOTAL = 7


def sample_bar(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    names = ["普通程序 A", "普通程序 B", "只分级", "本程序"]
    vals = [36, 82, 51, 202]
    cols = [HEX["s_weighted"], HEX["s_greedy"], HEX["s_static"], HEX["s_ours"]]
    bars = ax.bar(names, vals, color=cols, width=0.55, zorder=3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 4, str(v), ha="center", fontsize=11, color=HEX["text"])
    ax.set_ylabel("平均接龙轮次（示意数据）", fontsize=11)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def sample_line(path: Path) -> None:
    k = np.linspace(0, 1200, 300)
    m = k / (k + 300)
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(k, 2.8 + 0.4 * m, color=HEX["s_ours"], lw=2.4, label="主要曲线（同济蓝）")
    ax.plot(k, 2.6 - 0.9 * m, color=HEX["s_greedy"], lw=2.0, label="对照曲线（灰）")
    ax.set_xlabel("横轴说明（单位）", fontsize=11)
    ax.set_ylabel("纵轴说明", fontsize=11)
    ax.legend(fontsize=10, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def new(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def slide_spec(prs) -> None:
    s = new(prs)
    T.page_frame(s, "模板说明", "排版规范：白底、同济蓝、少即是多", 1, TOTAL)
    x0, y0 = T.col_x(1), T.CONTENT_TOP + 0.1
    T.text(s, x0, y0, T.span_w(5), 0.34, "颜色（只用 4 种）", size=FS["card_title"], bold=True, color=C["deep"])
    for i, (nm, key, use) in enumerate([("同济蓝", "blue", "强调、关键数字、本程序"), ("深同济蓝", "deep", "标题"),
                                        ("正文黑", "text", "正文"), ("次要灰", "text2", "注释、页码、对照组")]):
        by = y0 + 0.55 + i * 0.7
        T.rect(s, x0, by, 0.45, 0.45, fill=C[key])
        T.text(s, x0 + 0.6, by - 0.02, 4.0, 0.26, f"{nm}  {HEX[key]}", size=13, bold=True)
        T.text(s, x0 + 0.6, by + 0.23, 4.0, 0.24, use, size=11, color=C["text2"])
    x1 = T.col_x(7)
    T.text(s, x1, y0, T.span_w(6), 0.34, "字号（思源黑体）", size=FS["card_title"], bold=True, color=C["deep"])
    yy = y0 + 0.55
    for label, sz, b, col in [("页面标题 26", 26, True, C["deep"]), ("小标题 16", 16, True, C["deep"]),
                              ("正文 14（最小）", 14, False, C["text"]), ("图注 / 表格 12（最小）", 12, False, C["text2"])]:
        T.text(s, x1, yy, T.span_w(6), sz / 72 * 1.5, label, size=sz, bold=b, color=col)
        yy += sz / 72 * 1.5 + 0.1
    T.text(s, x1, yy + 0.2, T.span_w(6), 1.6,
           "不使用：阴影、渐变、色块背景、图标、动画、\n装饰线条、多种强调色。\n每页一个结论，内容区最多 3 栏。",
           size=13, color=C["text2"], line_spacing=1.4)
    T.set_notes(s, "模板说明页：仅用于展示排版规范，正式汇报中不出现。")


def slide_cover(prs) -> None:
    s = new(prs)
    T.set_bg(s, C["white"])
    T.text(s, T.MARGIN_X + 0.4, 2.2, 11.0, 1.8, "封面主标题（40 pt）\n不超过两行", size=FS["cover_title"],
           bold=True, color=C["deep"], line_spacing=1.15)
    T.rect(s, T.MARGIN_X + 0.4, 4.15, 1.0, 0.04, fill=C["blue"])
    T.text(s, T.MARGIN_X + 0.4, 4.35, 11.0, 0.5, "副标题（18 pt）：一句话说明这项工作解决了什么问题",
           size=FS["cover_sub"], color=C["text2"])
    T.text(s, T.MARGIN_X + 0.4, 5.6, 11.0, 0.4, "人工智能导论 · 课程汇报　　2026 年 12 月", size=14, color=C["text2"])
    T.set_notes(s, "L1 封面：只有标题、副标题、一行信息。")


def slide_l2(prs, img: Path) -> None:
    s = new(prs)
    T.page_frame(s, "L2 左文右图", "页面标题写一句结论，不超过 20 字", 3, TOTAL)
    T.text(s, T.col_x(1), T.CONTENT_TOP + 0.1, T.span_w(5), 0.36, "小标题（16 pt）", size=FS["card_title"], bold=True,
           color=C["deep"])
    T.bullets(s, T.col_x(1), T.CONTENT_TOP + 0.6, T.span_w(5), 3.0,
              [("关键词一：", "解释文字，每条不超过两行"), ("关键词二：", "解释文字"), ("关键词三：", "解释文字")], gap=10)
    T.figure(s, img, T.col_x(6), T.CONTENT_TOP, T.span_w(7), 4.4, caption="图 1  图注 11 pt：说明这张图看什么")
    T.takeaway(s, "需要时，在页底用一句话总结本页结论。")
    T.set_notes(s, "L2 左文右图：5:7 分栏。")


def slide_l3(prs) -> None:
    s = new(prs)
    T.page_frame(s, "L3 三栏", "三个并列要点，用三栏等宽排列", 4, TOTAL)
    for i in range(3):
        x = T.col_x(1 + 4 * i)
        T.card(s, x, T.CONTENT_TOP + 0.1, T.span_w(4), 4.3, num=f"{i + 1}.", title=f"小标题 {i + 1}",
               body="正文 14 pt，2–4 行即可。")
        T.kpi(s, x, T.CONTENT_TOP + 2.4, T.span_w(4), 1.4, ["30,870", "983", "0–9"][i], "可选：一个关键数字")
    T.set_notes(s, "L3 三栏：4:4:4 分栏，细灰边框。")


def slide_l4(prs, img: Path) -> None:
    s = new(prs)
    T.page_frame(s, "L4 图 + 数字", "实验结果页：图在左，关键数字在右", 5, TOTAL)
    T.figure(s, img, T.col_x(1), T.CONTENT_TOP, T.span_w(8), 4.5, caption="图 2  本程序为同济蓝，对照组为灰色")
    x = T.col_x(9)
    for i, (v, lb) in enumerate([("5.7×", "比普通程序多接的倍数"), ("202", "平均接龙轮次"), ("97.7%", "常用成语占比")]):
        T.kpi(s, x, T.CONTENT_TOP + 0.1 + i * 1.45, T.span_w(4), 1.35, v, lb)
    T.set_notes(s, "L4 图 + 数字：8:4 分栏。")


def slide_l5(prs) -> None:
    s = new(prs)
    T.page_frame(s, "L5 表格", "表格页：三线表，只强调一行", 6, TOTAL)
    hdr = ["列 1（名称）", "列 2", "列 3", "列 4", "列 5（说明）"]
    rows = [["示例行 1", "数值", "数值", "数值", "说明文字 12 pt"],
            ["示例行 2（强调）", "数值", "数值", "数值", "需要强调的一行用同济蓝粗体"],
            ["示例行 3", "数值", "数值", "数值", "说明文字"],
            ["示例行 4", "数值", "数值", "数值", "说明文字"]]
    cw = [2.6, 1.8, 1.8, 1.8, T.CONTENT_W - 8.0]
    T.table(s, T.MARGIN_X, T.CONTENT_TOP + 0.2, cw, 0.55, hdr, rows, highlight_row=1,
            aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT], size=13)
    T.text(s, T.MARGIN_X, T.CONTENT_TOP + 3.1, T.CONTENT_W, 0.3, "表注 11 pt：数据来源与口径说明。", size=11,
           color=C["text2"])
    T.set_notes(s, "L5 三线表。")


def slide_l6(prs) -> None:
    s = new(prs)
    T.page_frame(s, "L6 总结", "总结页：四条结论", 7, TOTAL)
    for i in range(4):
        y = T.CONTENT_TOP + 0.15 + i * 0.95
        T.text(s, T.col_x(1), y, 0.8, 0.6, f"{i + 1}", size=30, bold=True, color=C["blue"], valign=MSO_ANCHOR.MIDDLE)
        T.text(s, T.col_x(2), y + 0.02, T.span_w(10), 0.34, f"结论 {i + 1}（16 pt）", size=FS["card_title"], bold=True,
               color=C["deep"])
        T.text(s, T.col_x(2), y + 0.36, T.span_w(10), 0.3, "一句话解释 + 一个支撑数字（14 pt）", size=FS["body"],
               color=C["text2"])
    T.text(s, T.MARGIN_X, 5.9, T.CONTENT_W, 0.6, "谢谢聆听，欢迎提问", size=20, bold=True, color=C["deep"],
           align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    T.set_notes(s, "L6 总结页。")


def main() -> None:
    T.setup_matplotlib(plt)
    TMP.mkdir(parents=True, exist_ok=True)
    bar, line = TMP / "bar.png", TMP / "line.png"
    sample_bar(bar)
    sample_line(line)
    prs = Presentation()
    prs.slide_width, prs.slide_height = T.SLIDE_W, T.SLIDE_H
    slide_spec(prs)
    slide_cover(prs)
    slide_l2(prs, line)
    slide_l3(prs)
    slide_l4(prs, bar)
    slide_l5(prs)
    slide_l6(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print("模板样张已生成:", OUT, f"({len(prs.slides)} 页)")


if __name__ == "__main__":
    main()
