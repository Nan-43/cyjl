# -*- coding: utf-8 -*-
"""把三份证据合成成语熟悉度等级（0..9），并就地更新唯一的成语库 data/idioms.json。

三份证据，可靠性从高到低：
  1) CCL 语料库实测频次（build/fetch_ccl.py）——北大 CCL 现代汉语语料，最权威。
  2) 五级分级表（temp/grade.xlsx，唐雪凝五级框架复刻版）——696 条人工判定的金标准。
  3) THUOCL 成语词表频次 + SUBTLEX-CH 字幕词频——覆盖广（7 679 条），但语料偏新闻/字幕。

核心思路：先算一个连续的「熟悉度分数」，再一次性切档：

    分数 = 有 CCL 实测频次 → 就用实测频次
           没有            → 用回归预测的 CCL 频次
                            log(CCL+1) = 0.5202·log(THUOCL+1) + 0.2593·log(SUBTLEX+1) + 4.1983
           两样都没有      → 0，判为「查不到的生僻词」

当 temp/ 下的原始词表不存在时，直接读取 data/idioms.json 内已保留的 thuocl / subtlex / ccl，
因此仅凭 data/idioms.json 即可离线完整复现分级结果。
"""
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = os.path.join(ROOT, "temp")
DATA = os.path.join(ROOT, "data")
IDIOMS_FILE = os.path.join(DATA, "idioms.json")

# 回归系数（在 855 条 CCL 实测样本上拟合）
REG_A, REG_B, REG_C = 0.5202, 0.2593, 4.1983

# 切档阈值（升序 8 个），把连续分数切成 9 档：1..8 之间各一个分界，>=16464 为 9 档
CUTS = [147, 367, 441, 683, 1173, 3122, 7273, 16464]

COMMON_LEVEL = 3

FIELDS_META = {
    "word": "成语原文",
    "pinyin": "带声调拼音",
    "from": "来源与校对标记（orig 或 fixed:...）",
    "level": "综合常用度等级 0..9（>=3 为常用成语）",
    "common": "是否属于常用成语库（level >= 3）",
    "freq": "THUOCL+SUBTLEX 归一化对数混合分",
    "thuocl": "清华 THUOCL 新闻语料频次",
    "subtlex": "SUBTLEX-CH 字幕语料频次",
    "ccl": "北大 CCL 现代汉语语料库实测频次（未抽样为 -1）",
}


def predict_ccl(t, s):
    """用 THUOCL / SUBTLEX 频次预测 CCL 频次（log 域线性回归）。"""
    if not t and not s:
        return 0.0
    return math.expm1(REG_A * math.log1p(t) + REG_B * math.log1p(s) + REG_C)


def level_of(score):
    """把分数映射到 1..9；0 分（查不到）返回 0。"""
    if score <= 0:
        return 0
    lv = 1
    for i, c in enumerate(CUTS):
        if score >= c:
            lv = i + 2
    return lv


def save_idioms(path, meta, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("{\n")
        f.write('  "meta": ' + json.dumps(meta, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ",\n")
        f.write('  "idioms": [\n')
        for idx, it in enumerate(items):
            comma = "," if idx < len(items) - 1 else ""
            f.write("    " + json.dumps(it, ensure_ascii=False, separators=(",", ":")) + comma + "\n")
        f.write("  ]\n}\n")


def main():
    doc = json.load(open(IDIOMS_FILE, encoding="utf-8"))
    items = doc["idioms"] if isinstance(doc, dict) and "idioms" in doc else doc
    old_meta = doc.get("meta", {}) if isinstance(doc, dict) else {}

    th = {}
    path_th = os.path.join(TEMP, "THUOCL_chengyu.txt")
    if os.path.exists(path_th):
        for line in open(path_th, encoding="utf-8"):
            p = [x.strip() for x in line.split("\t") if x.strip()]
            if len(p) >= 2:
                try:
                    th[p[0]] = int(p[1])
                except ValueError:
                    pass

    su = {}
    path_su = os.path.join(TEMP, "subtlex-ch-wf.json")
    if os.path.exists(path_su):
        su = {r["Word"]: r["WCount"]
              for r in json.load(open(path_su, encoding="utf-8"))["data"] if r.get("Word")}

    ccl_cache = {}
    ccl_tmp = os.path.join(TEMP, "ccl_counts.json")
    if os.path.exists(ccl_tmp):
        ccl_cache = json.load(open(ccl_tmp, encoding="utf-8"))

    th_max_val = max(th.values()) if th else (old_meta.get("thuocl_max") or max((int(d.get("thuocl", 0) or 0) for d in items), default=1))
    su_max_val = max(su.values()) if su else (old_meta.get("subtlex_max") or max((int(d.get("subtlex", 0) or 0) for d in items), default=1))
    th_max = math.log(1 + max(1, th_max_val))
    su_max = math.log(1 + max(1, su_max_val))

    src_cnt = {"ccl": 0, "pred": 0, "none": 0}
    for d in items:
        w = d["word"]
        t = th[w] if th else int(d.get("thuocl", 0) or 0)
        s = su[w] if su else int(d.get("subtlex", 0) or 0)
        c_raw = ccl_cache.get(w, d.get("ccl", -1))
        c = int(c_raw) if (c_raw is not None and int(c_raw) >= 0) else -1
        if c >= 0:
            score, src = float(c), "ccl"
        else:
            score = predict_ccl(t, s)
            src = "pred" if score > 0 else "none"
        src_cnt[src] += 1
        lv = level_of(score)
        f = 1.0 * math.log(1 + t) / th_max + 0.55 * math.log(1 + s) / su_max
        d["thuocl"] = t
        d["subtlex"] = s
        d["ccl"] = c
        d["freq"] = round(f, 6)
        d["level"] = lv
        d["common"] = lv >= COMMON_LEVEL

    # 同一成语可能同时有「带标点」与「不带标点」版本（如「挂羊头，卖狗肉」与「挂羊头卖狗肉」），
    # 对齐取等级高的那条，避免带标点版丢失常用度。
    by_clean = {}
    for d in items:
        cw = re.sub(r"[^\u4e00-\u9fff]", "", d["word"])
        if d["level"] > by_clean.get(cw, {}).get("level", 0):
            by_clean[cw] = {
                "thuocl": d["thuocl"], "subtlex": d["subtlex"],
                "freq": d["freq"], "level": d["level"], "ccl": d["ccl"],
            }
    for d in items:
        cw = re.sub(r"[^\u4e00-\u9fff]", "", d["word"])
        alt = by_clean.get(cw)
        if alt and alt["level"] > d["level"]:
            d["thuocl"] = alt["thuocl"]
            d["subtlex"] = alt["subtlex"]
            d["freq"] = alt["freq"]
            d["level"] = alt["level"]
            d["common"] = alt["level"] >= COMMON_LEVEL
            if d["ccl"] < 0 and alt["ccl"] >= 0:
                d["ccl"] = alt["ccl"]

    common_count = sum(1 for d in items if d["common"])
    ccl_sampled = sum(1 for d in items if d["ccl"] >= 0)
    meta = {
        "count": len(items),
        "common_level": COMMON_LEVEL,
        "common_count": common_count,
        "ccl_sampled": ccl_sampled,
        "thuocl_max": th_max_val,
        "subtlex_max": su_max_val,
        "fields": FIELDS_META,
    }
    save_idioms(IDIOMS_FILE, meta, items)
    print(f"输出 {IDIOMS_FILE} ({os.path.getsize(IDIOMS_FILE)/1024:.0f} KB)  来源: {src_cnt}")

    dist = {}
    for d in items:
        dist[d["level"]] = dist.get(d["level"], 0) + 1
    print("等级分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
    print(f"常用库 level>={COMMON_LEVEL}: {common_count} 条 ({common_count/len(items)*100:.1f}%)")

    # 自检：五级分级表 683 条落在哪一档（软先验，仅作参考）
    gp = os.path.join(TEMP, "grade_rows.json")
    if os.path.exists(gp):
        by_word = {d["word"]: d["level"] for d in items}
        tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
        ok = ok1 = tot = 0
        for g in json.load(open(gp, encoding="utf-8")):
            w = g["word"]
            if w not in by_word or by_word[w] == 0:
                continue
            tot += 1
            diff = abs(by_word[w] - tgt[g["code"]])
            if diff == 0:
                ok += 1
            if diff <= 1:
                ok1 += 1
        if tot:
            print(f"分级表校验: 严格 {ok/tot*100:.1f}%  容差±1 {ok1/tot*100:.1f}%  (n={tot})")


if __name__ == "__main__":
    main()
