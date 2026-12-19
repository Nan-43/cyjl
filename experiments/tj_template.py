# -*- coding: utf-8 -*-
"""
同济学术风 PPT 模板：设计令牌（颜色 / 字号 / 网格）+ 可复用版式组件。

规范说明见 report/template/ppt_layout_spec.md。
build_template.py（模板样张）与 build_presentation.py（正式汇报）共用本文件，
保证两者排版完全一致。
"""
from __future__ import annotations

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt


def _rgb(h: str) -> RGBColor:
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------------- 1. 颜色 ----------------
# 同济蓝标准色 C100 M60 Y0 K0，屏幕显示近似换算为 #0066B3
HEX = {
    "blue": "#0066B3",      # 同济蓝：强调、页码、图表「本程序」
    "deep": "#003F7F",      # 深同济蓝：标题、封面底色
    "tint": "#E8F1F9",      # 浅蓝底：要点条、卡片底
    "tint2": "#F5F8FC",     # 更浅蓝：表格斑马纹
    "accent": "#E5862F",    # 橙色点睛：每页最多 1 处
    "text": "#1F2933",      # 正文
    "text2": "#5F6B7A",     # 次要文字 / 注释
    "line": "#D5DDE6",      # 分隔线 / 卡片边框
    "white": "#FFFFFF",
    "pos": "#2E8B57",       # 仅用于“加分 / 正确”
    "neg": "#C0392B",       # 仅用于“扣分 / 错误”
    # 图表数据色：本程序用同济蓝，对照组用灰阶，一眼看出主角
    "s_ours": "#0066B3",
    "s_static": "#7FA7D3",
    "s_weighted": "#B0B7C1",
    "s_greedy": "#6B7785",
}
C = {k: _rgb(v) for k, v in HEX.items()}

# ---------------- 2. 字体与字号（pt） ----------------
FONT = "Noto Sans CJK SC"       # 思源黑体
FONT_MONO = "Noto Sans Mono CJK SC"
FS = {
    "cover_title": 40,
    "cover_sub": 18,
    "title": 26,        # 每页标题：一句话结论
    "section": 12,      # 章节标签
    "card_title": 16,
    "body": 14,         # 正文最小 14
    "small": 12,        # 表格 / 图注最小 12
    "kpi": 40,          # 关键数字
    "footer": 10,
}

# ---------------- 3. 网格（英寸） ----------------
SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5
MARGIN_X = 0.6
CONTENT_W = SLIDE_W_IN - 2 * MARGIN_X        # 12.133
GUTTER = 0.2
COLS = 12
COL_W = (CONTENT_W - GUTTER * (COLS - 1)) / COLS   # ≈ 0.828
HEADER_BOTTOM = 1.30
CONTENT_TOP = 1.50
CONTENT_BOTTOM = 6.75
CONTENT_H = CONTENT_BOTTOM - CONTENT_TOP     # 5.25
FOOTER_Y = 7.00

SLIDE_W = Inches(SLIDE_W_IN)
SLIDE_H = Inches(SLIDE_H_IN)

DECK_NAME = "成语接龙智能陪练 · 课堂汇报"
COURSE_NAME = "同济大学 · 人工智能导论"


def col_x(start_col: int) -> float:
    """第 start_col 列（1 起）左边界 x。"""
    return MARGIN_X + (start_col - 1) * (COL_W + GUTTER)


def span_w(n_cols: int) -> float:
    """跨 n_cols 列的宽度（含中间栏距）。"""
    return n_cols * COL_W + (n_cols - 1) * GUTTER


# ---------------- 4. 基础图元 ----------------
def disable_shadow(shape) -> None:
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
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def rect(slide, x, y, w, h, fill=None, line=None, line_pt=0.75, rounded=False, radius=0.05):
    shp = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shp, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            sh.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_pt)
    disable_shadow(sh)
    return sh


def text(slide, x, y, w, h, s, size=FS["body"], bold=False, color=None, align=PP_ALIGN.LEFT,
         valign=MSO_ANCHOR.TOP, font=FONT, line_spacing=1.2, space_after=0):
    """多行文本；s 中用 \\n 分段。"""
    color = color or C["text"]
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    for side in ("left", "right"):
        setattr(tf, f"margin_{side}", Inches(0.03))
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for i, line in enumerate(s.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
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


def rich(slide, x, y, w, h, segs, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.2):
    """单段富文本：segs = [(文字, 字号, 加粗, 颜色), ...]"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    for s, sz, b, col in segs:
        r = p.add_run()
        r.text = s
        r.font.name = FONT
        r.font.size = Pt(sz)
        r.font.bold = b
        r.font.color.rgb = col
    return tb


def bullets(slide, x, y, w, h, items, size=FS["body"], color=None, gap=6, marker_color=None):
    """项目符号列表：蓝色方块符号 + 文本；items 元素可为 str 或 (粗体前缀, 正文)。"""
    color = color or C["text"]
    marker_color = marker_color or C["blue"]
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.03)
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.2
        p.space_after = Pt(gap)
        r = p.add_run()
        r.text = "■  "
        r.font.name = FONT
        r.font.size = Pt(size - 4)
        r.font.color.rgb = marker_color
        if isinstance(it, tuple):
            head, body = it
            r = p.add_run()
            r.text = head
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.bold = True
            r.font.color.rgb = C["deep"]
            it = body
        r = p.add_run()
        r.text = it
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.color.rgb = color
    return tb


# ---------------- 5. 页面框架（简约版） ----------------
def page_frame(slide, section: str, title: str, page: int, total: int) -> None:
    """标准内容页：白底 + 灰色小章节名 + 标题 + 一条细灰线 + 右下页码。无色条、无装饰。"""
    set_bg(slide, C["white"])
    text(slide, MARGIN_X, 0.32, 8.0, 0.28, section, size=FS["section"], color=C["text2"])
    text(slide, MARGIN_X, 0.58, CONTENT_W, 0.58, title, size=FS["title"], bold=True, color=C["deep"],
         valign=MSO_ANCHOR.MIDDLE)
    rect(slide, MARGIN_X, HEADER_BOTTOM - 0.01, CONTENT_W, 0.01, fill=C["line"])
    footer(slide, page, total)


def footer(slide, page: int, total: int, on_dark: bool = False) -> None:
    """页脚只有页码。"""
    text(slide, SLIDE_W_IN - MARGIN_X - 1.5, FOOTER_Y, 1.5, 0.28, f"{page} / {total}",
         size=FS["footer"], color=C["white"] if on_dark else C["text2"], align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, title=None, body=None, num=None, fill=None, strip=False, title_color=None,
         body_size=FS["body"], border=True):
    """卡片：白底 + 细灰边框，无色条、无阴影。返回内容起始 y。"""
    rect(slide, x, y, w, h, fill=fill or C["white"], line=C["line"] if border else None)
    cy = y + 0.22
    tx = x + 0.24
    tw = w - 0.48
    head = (f"{num}  " if num else "") + (title or "")
    if head:
        text(slide, tx, cy, tw, 0.36, head, size=FS["card_title"], bold=True, color=title_color or C["deep"])
        cy += 0.48
    if body:
        text(slide, tx, cy, tw, y + h - cy - 0.12, body, size=body_size, color=C["text"], line_spacing=1.25)
    return cy


def takeaway(slide, s: str, y: float = 6.25, h: float = 0.45, x: float = MARGIN_X, w: float = CONTENT_W) -> None:
    """页底一句话结论：细灰线 + 深蓝文字，无底色。"""
    rect(slide, x, y, w, 0.01, fill=C["line"])
    text(slide, x, y + 0.06, w, h, s, size=FS["body"], bold=True, color=C["deep"], valign=MSO_ANCHOR.MIDDLE)


def kpi(slide, x, y, w, h, value: str, label: str, color=None, fill=None, value_size=FS["kpi"]):
    """关键数字：大号同济蓝数字 + 灰色说明，无底色块。"""
    if fill is not None:
        rect(slide, x, y, w, h, fill=fill)
    text(slide, x, y, w, h * 0.62, value, size=value_size, bold=True, color=color or C["blue"],
         align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM)
    text(slide, x + 0.1, y + h * 0.64, w - 0.2, h * 0.34, label, size=FS["small"], color=C["text2"],
         align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.TOP)


def figure(slide, img_path, x, y, w, h, caption: str | None = None) -> None:
    """图片 + 下方灰色图注，无边框。"""
    cap_h = 0.30 if caption else 0
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h - cap_h))
    if caption:
        text(slide, x, y + h - cap_h, w, cap_h, caption, size=11, color=C["text2"],
             align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def table(slide, x, y, col_w: list[float], row_h: float, header: list[str], rows: list[list[str]],
          highlight_row: int | None = None, size=FS["small"], aligns=None, colors=None):
    """三线表：表头粗体 + 上下深蓝线 + 行间细灰线；强调行用同济蓝粗体。"""
    aligns = aligns or [PP_ALIGN.CENTER] * len(header)
    tw = sum(col_w)
    rect(slide, x, y, tw, 0.02, fill=C["deep"])
    cx = x
    for j, hd in enumerate(header):
        text(slide, cx + 0.06, y, col_w[j] - 0.12, row_h, hd, size=size, bold=True, color=C["deep"],
             align=aligns[j], valign=MSO_ANCHOR.MIDDLE)
        cx += col_w[j]
    rect(slide, x, y + row_h, tw, 0.012, fill=C["deep"])
    for i, row in enumerate(rows):
        ry = y + row_h * (i + 1)
        if i > 0:
            rect(slide, x, ry, tw, 0.008, fill=C["line"])
        hl = highlight_row == i
        cx = x
        for j, cell in enumerate(row):
            col = colors[i][j] if colors and colors[i][j] is not None else (C["blue"] if hl else C["text"])
            text(slide, cx + 0.06, ry, col_w[j] - 0.12, row_h, cell, size=size, bold=hl, color=col,
                 align=aligns[j], valign=MSO_ANCHOR.MIDDLE)
            cx += col_w[j]
    rect(slide, x, y + row_h * (len(rows) + 1), tw, 0.02, fill=C["deep"])


def set_notes(slide, s: str) -> None:
    slide.notes_slide.notes_text_frame.text = s


def setup_matplotlib(plt) -> None:
    plt.rcParams["font.sans-serif"] = [FONT, "WenQuanYi Zen Hei", "DejaVu Sans"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["savefig.dpi"] = 300
    plt.rcParams["figure.facecolor"] = "#FFFFFF"
    plt.rcParams["axes.facecolor"] = "#FFFFFF"
    plt.rcParams["axes.edgecolor"] = HEX["line"]
    plt.rcParams["axes.labelcolor"] = HEX["text"]
    plt.rcParams["xtick.color"] = HEX["text2"]
    plt.rcParams["ytick.color"] = HEX["text2"]
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.color"] = "#EEF2F6"
    plt.rcParams["grid.linewidth"] = 0.8
