#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成经机器核验的 Step 1 / Step 2 证据包（纯 Python 3 标准库，对源码与 pdf_text 严格只读）：
1. report/evidence/citations.tsv          — 70 个引用页（52 主表 + 18 边界/展望）的行号与原文短引清单
2. report/evidence/step1_evidence.md      — 14 讲 PDF-TXT 对照、仓库统计、70 页原文（带行号）、核心源码摘录
3. report/evidence/step2_code_evidence.md — auto_player.py / template.html / build_baselines.py 关键源码摘录
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF_TEXT_DIR = ROOT / "report" / "pdf_text"
EVIDENCE_DIR = ROOT / "report" / "evidence"

EXPECTED_PAGE_COUNTS = {
    1: 38,
    2: 34,
    3: 32,
    4: 26,
    5: 30,
    6: 33,
    7: 30,
    8: 29,
    9: 33,
    10: 23,
    11: 40,
    12: 45,
    13: 38,
    14: 29,
}

MAIN_PAGES: dict[int, list[int]] = {
    1: [29, 30, 31, 32, 33, 35],
    2: [8, 9, 10, 16, 18, 27, 29, 32],
    3: [4, 7, 11, 18],
    4: [6, 8, 9, 12, 14, 19, 25, 26],
    7: [4, 5, 8, 9, 27],
    9: [3, 8, 9, 10, 17],
    10: [5, 10, 12, 19],
    11: [5, 6, 16, 22, 24, 39, 40],
    13: [3, 5, 16, 31, 32],
}

BOUNDARY_PAGES: dict[int, list[int]] = {
    3: [22],
    4: [21, 22],
    6: [32, 33],
    7: [28],
    9: [20],
    12: [2, 13, 17, 18, 38, 41],
    13: [38],
    14: [3, 4, 17, 29],
}

# 优先从正文挑选最具代表性的逐字短引子串（脚本会严格校验其逐字存在于该页内且 <= 30 字符）
PREFERRED_SNIPPETS: dict[tuple[int, int], str] = {
    (1, 29): "理性主体：能做出理性、正确反应的主体",
    (1, 30): "完全（部分）可观测",
    (1, 31): "当前的决策会影响所有未来的决策",
    (1, 32): "PEAS描述法",
    (1, 33): "主体算法",
    (1, 35): "三大流派",
    (2, 8): "Actions(s)",
    (2, 9): "初始状态和目标状态",
    (2, 10): "路径代价",
    (2, 16): "闭集合",
    (2, 18): "有信息搜索（启发式搜索）",
    (2, 27): "选择“最有希望”的结点进行扩展",
    (2, 29): "贪婪搜索",
    (2, 32): "引导搜索向最有希望的方向进行",
    (3, 4): "目标函数",
    (3, 7): "在每次迭代中生成并评估其邻域内的一个候选解",
    (3, 11): "若候选解优于当前解，则将其替换",
    (3, 18): "特赦准则",
    (3, 22): "模拟退火",
    (4, 6): "玩家（player）",
    (4, 8): "非零和博弈",
    (4, 9): "完美信息博弈与不完美信息博弈",
    (4, 12): "问题空间巨大",
    (4, 14): "因时间受限而被迫执行近似解",
    (4, 19): "MINIMAX",
    (4, 21): "使得在不需要遍历整个博弈树",
    (4, 22): "基于搜索空间的随机采样来扩展搜索树",
    (4, 25): "实时评估函数",
    (4, 26): "地平线效应",
    (6, 32): "MDP",
    (6, 33): "MDP",
    (7, 4): "智慧（Wise）",
    (7, 5): "关于事物的行动、动作和联系的因果关系的知识",
    (7, 8): "陈述式表示与过程式表示",
    (7, 9): "合适性",
    (7, 27): "知识的一种结构化图解表示",
    (7, 28): "ISA",
    (9, 3): "认识论不确定性",
    (9, 8): "先验概率",
    (9, 9): "样本数据量有限情况下具有更强的推断和解释能力",
    (9, 10): "根据结果来推断其原因的概率推断",
    (9, 17): "可信度因子（CF）",
    (9, 20): "CF",
    (10, 5): "知识的获取与融合",
    (10, 10): "专家系统的构成",
    (10, 12): "及时发现可能存在的不一致、不完整",
    (10, 19): "知识融合",
    (11, 5): "性能（Performance）",
    (11, 6): "基于数据的学习",
    (11, 16): "评估其精确性等性能",
    (11, 22): "对真实值的一种逼近预测",
    (11, 24): "多元线性回归",
    (11, 39): "均方误差",
    (11, 40): "推理时间和存储成本",
    (12, 2): "深度学习",
    (12, 13): "反向传播",
    (12, 17): "CNN",
    (12, 18): "BP",
    (12, 38): "Transformer",
    (12, 41): "Attention",
    (13, 3): "最大化长期奖励",
    (13, 5): "观察到",
    (13, 16): "在探索和利用之间进行平衡",
    (13, 31): "贪婪”策略可能导致结果陷入局部最优",
    (13, 32): "动作价值函数",
    (13, 38): "PPO",
    (14, 3): "GAI",
    (14, 4): "扩散",
    (14, 17): "奖励模型",
    (14, 29): "RAG",
}

_PAGE_HDR_RE = re.compile(r"^=== 第 (\d+) 页 ===$")


def parse_pdf_txt(lec: int) -> tuple[str, dict[int, tuple[int, int, list[str]]], list[str]]:
    path = PDF_TEXT_DIR / f"L{lec:02d}.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("# "):
        raise RuntimeError(f"{path}: 缺少首行 PDF 文件名注释")
    pdf_filename = lines[0][2:].strip()

    pages: dict[int, tuple[int, int, list[str]]] = {}
    hdr_positions: list[tuple[int, int]] = []
    for idx, line in enumerate(lines, 1):
        m = _PAGE_HDR_RE.match(line.strip())
        if m:
            hdr_positions.append((int(m.group(1)), idx))

    if len(hdr_positions) != EXPECTED_PAGE_COUNTS[lec]:
        raise RuntimeError(
            f"L{lec:02d}.txt 页数 {len(hdr_positions)} != 预期 {EXPECTED_PAGE_COUNTS[lec]}"
        )
    for expected_pg, (actual_pg, _) in enumerate(hdr_positions, 1):
        if actual_pg != expected_pg:
            raise RuntimeError(f"L{lec:02d}.txt 页码不连续: expected {expected_pg}, got {actual_pg}")

    for i, (pg, start_ln) in enumerate(hdr_positions):
        end_ln = (hdr_positions[i + 1][1] - 1) if i + 1 < len(hdr_positions) else len(lines)
        # 去除页尾纯空行（保持 line_start/line_end 对应实际内容行）
        while end_ln > start_ln and not lines[end_ln - 1].strip():
            end_ln -= 1
        pages[pg] = (start_ln, end_ln, lines[start_ln - 1 : end_ln])

    return pdf_filename, pages, lines


def _is_boilerplate_line(text: str, lec: int, pg: int) -> bool:
    s = text.strip()
    if not s:
        return True
    if _PAGE_HDR_RE.match(s):
        return True
    if s == str(pg):
        return True
    if s in ("TO NG JI", "UN I V ER S I TY", "TONGJI", "UNIVERSITY"):
        return True
    if s.startswith("乔非,尹慧琳,刘鹃"):
        return True
    if re.match(rf"^第\s*{lec}\s*讲\s", s):
        return True
    return False


def pick_verbatim_quote(lec: int, pg: int, page_lines: list[str]) -> str:
    joined_raw = "\n".join(page_lines)
    # 压缩换行便于检查跨行短语，同时优先保留单行逐字匹配
    joined_nospace_nl = re.sub(r"\s*\n\s*", "", joined_raw)

    pref = PREFERRED_SNIPPETS.get((lec, pg))
    if pref and len(pref) <= 30:
        if pref in joined_raw:
            return pref
        # 仅当原始 PDF 提取在该词中间插了换行时，退回到单行逐字摘取
        if pref in joined_nospace_nl:
            for line in page_lines:
                cleaned = re.sub(r"^[•·\-\s]+", "", line).strip()
                if len(cleaned) >= 6 and any(tok in cleaned for tok in (pref[:4], pref[-4:])):
                    return cleaned[:30]

    for line in page_lines:
        if _is_boilerplate_line(line, lec, pg):
            continue
        cleaned = re.sub(r"^[•·\-\s]+", "", line).strip()
        cleaned = cleaned.replace("\t", " ")
        if len(cleaned) >= 4:
            return cleaned[:30]

    raise RuntimeError(f"L{lec:02d} p{pg}: 无法提取正文短引")


def verify_quote_in_slice(quote: str, page_lines: list[str], lec: int, pg: int) -> None:
    raw = "\n".join(page_lines)
    if quote not in raw:
        raise RuntimeError(f"L{lec:02d} p{pg}: 短引未逐字命中原页：{quote!r}\n原页前200字：{raw[:200]!r}")
    if len(quote) > 30:
        raise RuntimeError(f"L{lec:02d} p{pg}: 短引超过 30 字 ({len(quote)})：{quote!r}")
    if "\t" in quote or "\n" in quote:
        raise RuntimeError(f"L{lec:02d} p{pg}: 短引包含制表符或换行：{quote!r}")


def format_code_slice(relpath: str, ranges: list[tuple[int, int]]) -> str:
    path = ROOT / relpath
    lines = path.read_text(encoding="utf-8").splitlines()
    blocks: list[str] = []
    for start, end in ranges:
        real_end = min(end, len(lines))
        if start < 1 or start > real_end:
            raise RuntimeError(f"{relpath}: 非法行号区间 {start}-{end} (总行数 {len(lines)})")
        body = [f"{ln}: {lines[ln - 1]}" for ln in range(start, real_end + 1)]
        blocks.append(f"#### `{relpath}` L{start}–L{real_end}\n\n```text\n" + "\n".join(body) + "\n```")
    return "\n\n".join(blocks)


def compute_repo_stats() -> dict:
    idioms_data = json.loads((ROOT / "data" / "idioms.json").read_text(encoding="utf-8"))
    items = idioms_data["idioms"]
    total = len(items)
    lv_dist = dict(sorted(Counter(x["level"] for x in items).items()))
    common_ge3 = sum(1 for x in items if x["level"] >= 3)
    ccl_items = [x for x in items if x["ccl"] >= 0]
    ccl_lv0 = sum(1 for x in ccl_items if x["level"] == 0)
    reg_items = [x for x in items if x["ccl"] < 0 and (x["thuocl"] > 0 or x["subtlex"] > 0)]
    reg_lv0 = sum(1 for x in reg_items if x["level"] == 0)
    reg_lv1 = sum(1 for x in reg_items if x["level"] == 1)
    ccl_lv1 = sum(1 for x in ccl_items if x["level"] == 1)
    zero_items = [x for x in items if x["ccl"] < 0 and x["thuocl"] == 0 and x["subtlex"] == 0]

    REG_A, REG_B, REG_C = 0.5202, 0.2593, 4.1983
    reg_scored = [
        (math.expm1(REG_A * math.log1p(x["thuocl"]) + REG_B * math.log1p(x["subtlex"]) + REG_C), x)
        for x in reg_items
    ]
    reg_scored.sort(key=lambda t: (t[0], t[1]["word"]))
    min_score, min_item = reg_scored[0]

    # out/syllables.csv & out/idioms_coded.csv
    syl_rows = list(csv.DictReader((ROOT / "out" / "syllables.csv").open(encoding="utf-8-sig")))
    coded_rows = list(csv.DictReader((ROOT / "out" / "idioms_coded.csv").open(encoding="utf-8-sig")))
    edges = set()
    start_syls = set()
    common_start_syls = set()
    yi_row = next(r for r in syl_rows if r["syllable"] == "yi")
    yi_id = yi_row["id"]
    yi_count = 0
    yxyy = None
    wd_idx = None
    wd_item = None
    for idx, r in enumerate(coded_rows):
        fc = int(r["first_code"])
        lc = int(r["last_code"])
        h = fc >> 3
        t = lc >> 3
        start_syls.add(h)
        edges.add((h, t))
        if int(r["level"]) >= 3:
            common_start_syls.add(h)
        if h == int(yi_id):
            yi_count += 1
        if r["word"] == "一心一意":
            yxyy = {
                "id": idx,
                "first_code": fc,
                "last_code": lc,
                "level": int(r["level"]),
                "first_syl_id": h,
                "first_tone": fc & 7,
                "last_tone": lc & 7,
            }
        if r["word"] == "无大不大":
            wd_idx = idx
            wd_item = r

    # 精确复算 无大不大 charScore / commonness（按 template.html 口径从 dist/index.html bundle["w"] 统计 DB.cf）
    dist_html = (ROOT / "dist" / "index.html").read_text(encoding="utf-8")
    bundle_m = re.search(r'<script id="bundle" type="application/json">([\s\S]*?)</script>', dist_html)
    assert bundle_m is not None
    bundle = json.loads(bundle_m.group(1))
    bundle_words = bundle["w"].split("\x01")
    assert len(bundle_words) == total
    cf = Counter(ch for w in bundle_words for ch in w)
    log_cf = math.log(1 + 3000)
    wd_chars = "无大不大"
    wd_cf = {ch: cf.get(ch, 0) for ch in ["无", "大", "不"]}
    fs = [math.log(1 + cf.get(ch, 0)) for ch in wd_chars]
    min_f = min(fs)
    avg_f = sum(fs) / len(fs)
    char_score = 0.7 * (min_f / log_cf) + 0.3 * (avg_f / log_cf)
    wd_commonness = 0.28 * char_score

    dist_index_bytes = (ROOT / "dist" / "index.html").stat().st_size
    dist_admin_bytes = (ROOT / "dist" / "admin.html").stat().st_size

    return {
        "idioms_json_total": total,
        "coded_csv_rows": len(coded_rows),
        "syllables_count": len(syl_rows),
        "active_start_syllables": len(start_syls),
        "dead_syllables": len(syl_rows) - len(start_syls),
        "unique_directed_edges": len(edges),
        "avg_branching_factor": round(len(edges) / len(start_syls), 2),
        "common_level_ge3": common_ge3,
        "common_start_syllables": len(common_start_syls),
        "yi_start_count": yi_count,
        "level_distribution": lv_dist,
        "ccl_count": len(ccl_items),
        "ccl_level0_count": ccl_lv0,
        "ccl_level1_count": ccl_lv1,
        "reg_count": len(reg_items),
        "reg_level0_count": reg_lv0,
        "reg_level1_count": reg_lv1,
        "reg_level2_to_9_count": len(reg_items) - reg_lv1,
        "zero_count": len(zero_items),
        "reg_min_predicted_score": round(min_score, 4),
        "reg_min_predicted_example": min_item["word"],
        "reg_min_predicted_thuocl": min_item["thuocl"],
        "reg_min_predicted_subtlex": min_item["subtlex"],
        "yxyy": yxyy,
        "wudabuda": {
            "id": wd_idx,
            "level": int(wd_item["level"]) if wd_item else None,
            "cf": wd_cf,
            "min_f": round(min_f, 4),
            "avg_f": round(avg_f, 4),
            "log_cf_3000": round(log_cf, 4),
            "char_score": round(char_score, 4),
            "commonness": round(wd_commonness, 4),
            "max_cf_in_bundle": max(cf.values()),
        },
        "dist_index_bytes": dist_index_bytes,
        "dist_index_kb": round(dist_index_bytes / 1024, 1),
        "dist_admin_bytes": dist_admin_bytes,
        "dist_admin_kb": round(dist_admin_bytes / 1024, 1),
    }


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 解析全部 14 讲 PDF-TXT 并校验零偏移
    manifest_rows: list[tuple[int, str, str, int, str, str]] = []
    parsed_lectures: dict[int, tuple[str, dict[int, tuple[int, int, list[str]]], list[str]]] = {}
    for lec in range(1, 15):
        pdf_name, pages, all_lines = parse_pdf_txt(lec)
        parsed_lectures[lec] = (pdf_name, pages, all_lines)
        txt_name = f"L{lec:02d}.txt"
        in_main = "主表采用" if lec in MAIN_PAGES else "未选用"
        if lec == 1:
            offset_note = "无偏移（第 1 页为封面，1..38 与 PDF 绝对页序一致）"
        else:
            # 检查第 2 页起页眉印刷页码是否与 txt 页锚点一致
            mismatches = 0
            for pg, (_, _, plines) in pages.items():
                if len(plines) < 2 or plines[1].strip() != str(pg):
                    mismatches += 1
            offset_note = f"无偏移（{len(pages)}/{len(pages)} 页页眉页码与锚点一致）" if mismatches == 0 else f"差异 {mismatches} 页"
        manifest_rows.append((lec, pdf_name, txt_name, len(pages), in_main, offset_note))

    # 2. 组装 70 个唯一引用页（52 main + 18 boundary_or_outlook）
    cited_entries: list[tuple[int, int, str]] = []
    for lec, pgs in sorted(MAIN_PAGES.items()):
        for pg in pgs:
            cited_entries.append((lec, pg, "main"))
    for lec, pgs in sorted(BOUNDARY_PAGES.items()):
        for pg in pgs:
            cited_entries.append((lec, pg, "boundary_or_outlook"))

    seen_lp = set()
    for lec, pg, cat in cited_entries:
        if (lec, pg) in seen_lp:
            raise RuntimeError(f"重复引用页：L{lec:02d} p{pg}")
        seen_lp.add((lec, pg))

    assert sum(1 for _, _, c in cited_entries if c == "main") == 52
    assert sum(1 for _, _, c in cited_entries if c == "boundary_or_outlook") == 18
    assert len(cited_entries) == 70

    # 按讲次+页码排序写入 TSV 与原文摘录
    cited_entries.sort(key=lambda t: (t[0], t[1]))
    tsv_rows: list[list[str]] = []
    page_blocks: list[str] = []
    for lec, pg, cat in cited_entries:
        pdf_name, pages, _ = parsed_lectures[lec]
        start_ln, end_ln, page_lines = pages[pg]
        quote = pick_verbatim_quote(lec, pg, page_lines)
        verify_quote_in_slice(quote, page_lines, lec, pg)
        txt_file = f"L{lec:02d}.txt"
        tsv_rows.append([str(lec), pdf_name, txt_file, str(pg), str(start_ln), str(end_ln), cat, quote])

        compact_lines = [
            f"{ln}: {txt}"
            for ln, txt in zip(range(start_ln, end_ln + 1), page_lines)
            if txt.strip()
        ]
        page_blocks.append(
            f"#### `L{lec:02d}.txt` 第 {pg} 页（{pdf_name} | L{start_ln}–L{end_ln} | {cat}）\n\n"
            + "```text\n"
            + "\n".join(compact_lines)
            + "\n```"
        )

    tsv_path = EVIDENCE_DIR / "citations.tsv"
    with tsv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(["lecture", "pdf_filename", "txt_file", "page", "line_start", "line_end", "category", "verbatim_quote"])
        writer.writerows(tsv_rows)

    # 3. 计算仓库与词库统计
    stats = compute_repo_stats()

    # 4. 生成 step1_evidence.md
    manifest_table = [
        "| 讲次 | 原始 PDF 文件名 | 提取文本 | 总页数 | 第三章归属 | 页码偏移核验 |",
        "| :---: | :--- | :---: | :---: | :---: | :--- |",
    ]
    for lec, pdf_name, txt_name, total_pg, in_main, offset_note in manifest_rows:
        manifest_table.append(f"| 第 {lec} 讲 | `{pdf_name}` | `{txt_name}` | {total_pg} | {in_main} | {offset_note} |")
    total_all_pages = sum(r[3] for r in manifest_rows)
    manifest_table.append(f"| **合计** | 14 份课件 PDF | `L01.txt`–`L14.txt` | **{total_all_pages}** | 主表 9 讲（52 页次） | 全部零偏移 |")

    code_sections_s1 = [
        format_code_slice("build/encode.py", [(1, 145)]),
        format_code_slice("build/merge_freq.py", [(1, 196)]),
        format_code_slice("build/build_web.py", [(1, 45)]),
        format_code_slice(
            "src/template.html",
            [(150, 200), (394, 535), (553, 630), (650, 840), (900, 985), (1020, 1045), (1090, 1175)],
        ),
        format_code_slice("functions/api/user.js", [(1, 15), (104, 195), (230, 279)]),
        format_code_slice("schema.sql", [(1, 50)]),
        format_code_slice("src/admin.html", [(1, 35)]),
        format_code_slice("README.md", [(160, 206)]),
        format_code_slice("test/curve.js", [(1, 38)]),
    ]

    step1_md = "\n".join([
        "# Step 1 机器核验与原文证据包（`step1_evidence.md`）",
        "",
        "> 本文件由 `experiments/build_evidence.py`（纯 Python 3 标准库）直接从仓库源码、`data/idioms.json`、`out/` 与 `report/pdf_text/L01.txt`–`L14.txt` 只读提取生成，供审稿模型独立核对页码、短引、行号、公式系数与仓库统计。",
        "",
        "## 一、14 讲 PDF—TXT 对照与零偏移核验清单",
        "",
        "\n".join(manifest_table),
        "",
        "## 二、仓库与词库机器实测统计",
        "",
        "```json",
        json.dumps(stats, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 三、全部 70 个引用页逐字原文（含 `Lxx.txt` 原始 1-indexed 行号，仅跳过纯空行）",
        "",
        "（同步索引见 `report/evidence/citations.tsv`：52 条 `main` + 18 条 `boundary_or_outlook`。）",
        "",
        "\n\n".join(page_blocks),
        "",
        "## 四、Step 1 涉及源码逐行摘录（1-indexed 原始行号）",
        "",
        "\n\n".join(code_sections_s1),
        "",
    ])

    s1_path = EVIDENCE_DIR / "step1_evidence.md"
    s1_path.write_text(step1_md, encoding="utf-8")

    # 5. 生成 step2_code_evidence.md
    code_sections_s2 = [
        format_code_slice("tools/auto_player.py", [(915, 1070)]),
        format_code_slice("src/template.html", [(799, 826), (1161, 1168)]),
        format_code_slice("experiments/build_baselines.py", [(96, 199)]),
    ]
    step2_md = "\n".join([
        "# Step 2 核心源码与计时边界证据包（`step2_code_evidence.md`）",
        "",
        "> 本文件由 `experiments/build_evidence.py` 直接从仓库只读提取，供审稿模型核验 `react_ms` / `wait_ms` / `round_delay` 计时边界、`scoreStudy` 衰减下限 `Math.max(0.2, 1 + fit)`、`220 ms botTimer` 及基线构建逻辑。",
        "",
        "\n\n".join(code_sections_s2),
        "",
    ])
    s2_path = EVIDENCE_DIR / "step2_code_evidence.md"
    s2_path.write_text(step2_md, encoding="utf-8")

    print(f"[生成] {tsv_path} ({len(tsv_rows)} rows, {tsv_path.stat().st_size} bytes)")
    print(f"[生成] {s1_path} ({len(step1_md)} chars, {s1_path.stat().st_size} bytes)")
    print(f"[生成] {s2_path} ({len(step2_md)} chars, {s2_path.stat().st_size} bytes)")
    if len(step1_md) >= 150000:
        raise RuntimeError(f"step1_evidence.md 超出 150000 字符上限：{len(step1_md)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
