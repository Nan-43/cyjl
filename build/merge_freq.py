# -*- coding: utf-8 -*-
"""把三份证据合成成语熟悉度等级（0..9），产出 data/idiom_freq.json 与 data/idiom_common.json。

三份证据，可靠性从高到低：
  1) CCL 语料库实测频次（build/fetch_ccl.py）——北大 CCL 现代汉语语料，最权威。
     但每次查询要下 450 KB 命中全文，全库 30 870 条要下 14 GB，只抽样查了 855 条。
  2) 五级分级表（temp/grade.xlsx，唐雪凝五级框架复刻版）——696 条人工判定的金标准。
  3) THUOCL 成语词表频次 + SUBTLEX-CH 字幕词频——覆盖广（7 679 条），但语料偏新闻/字幕。

核心思路：先算一个连续的「熟悉度分数」，再一次性切档。

    分数 = 有 CCL 实测频次 → 就用实测频次
           没有            → 用回归预测的 CCL 频次
                            log(CCL+1) = 0.5202·log(THUOCL+1) + 0.2593·log(SUBTLEX+1) + 4.1983
                            （在 855 条实测样本上拟合，log 域中位误差 0.356，约 1.43 倍）
           两样都没有      → 0，判为「查不到的生僻词」

切档阈值不是拍脑袋，是在 7 790 条有分数的词上做的「有序序列最优分段」：
  目标函数 = 贴合五级分级表（软先验，判错一档罚一点）
           + 让「人人皆知」的成语别掉到低档（第二组软先验）
           + 各档条数别失衡（避免某一档吞掉半个词库）
  用坐标下降求解，详见 temp/fit_final.py。

为什么五级表只当软先验：表自己声明「频次区间是原研究口径、非本表实测」。
实测 T4 的 CCL 中位 6 594、T5 中位 2 026，而 T3 中位 10 470 —— 档位与频次并不严格单调。
硬拟合的结果是某档只剩 200 条、另一档塞进 4 000 条，分布塌缩，游戏里没法用。
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = os.path.join(ROOT, "temp")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "idiom_freq.json")
OUT_COMMON = os.path.join(DATA, "idiom_common.json")

# 回归系数（temp/an_reg.py 在 855 条 CCL 实测样本上拟合）
REG_A, REG_B, REG_C = 0.5202, 0.2593, 4.1983

# 切档阈值（升序 8 个），把连续分数切成 9 档：1..8 之间各一个分界，>=15458 为 9 档
CUTS = [147, 367, 441, 683, 1173, 3122, 7273, 16464]

COMMON_LEVEL = 3


def predict_ccl(t, s):
    """用 THUOCL / SUBTLEX 频次预测 CCL 频次（log 域线性回归）。"""
    import math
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


def main():
    import math

    th = {}
    path = os.path.join(TEMP, "THUOCL_chengyu.txt")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            p = [x.strip() for x in line.split("\t") if x.strip()]
            if len(p) >= 2:
                try:
                    th[p[0]] = int(p[1])
                except ValueError:
                    pass
    su = {}
    path = os.path.join(TEMP, "subtlex-ch-wf.json")
    if os.path.exists(path):
        su = {r["Word"]: r["WCount"]
              for r in json.load(open(path, encoding="utf-8"))["data"] if r.get("Word")}

    ccl_path = os.path.join(DATA, "idiom_ccl.json")
    ccl = json.load(open(ccl_path, encoding="utf-8")) if os.path.exists(ccl_path) else {}

    idioms = [d["word"] for d in json.load(open(os.path.join(DATA, "idiom_clean.json"),
                                                encoding="utf-8"))]
    th_max = math.log(1 + max(th.values())) if th else 1.0
    su_max = math.log(1 + max(su.values())) if su else 1.0

    rows = {}
    src_cnt = {"ccl": 0, "pred": 0, "none": 0}
    for w in idioms:
        t, s = th.get(w, 0), su.get(w, 0)
        n = ccl.get(w)
        if n is not None:
            score, src = float(n), "ccl"
        else:
            score = predict_ccl(t, s)
            src = "pred" if score > 0 else "none"
        src_cnt[src] += 1
        # f 保留旧字段（THUOCL/SUBTLEX 归一化混合分），供 UI 调试用
        f = 1.0 * math.log(1 + t) / th_max + 0.55 * math.log(1 + s) / su_max
        rows[w] = {"t": t, "s": s, "f": round(f, 6),
                   "l": level_of(score), "c": n if n is not None else -1}

    # 词频表里同一个成语可能同时有「带标点」与「不带标点」两条记录
    # （如「挂羊头，卖狗肉」与「挂羊头卖狗肉」），而 encode.py 会先去掉标点。
    # 这里把两者对齐，取等级高的那条，免得带标点的版本把常用度丢了。
    by_clean = {}
    for w in idioms:
        cw = re.sub(r"[^\u4e00-\u9fff]", "", w)
        if cw != w and rows[w]["l"] > by_clean.get(cw, {}).get("l", 0):
            by_clean[cw] = rows[w]
    for w in idioms:
        cw = re.sub(r"[^\u4e00-\u9fff]", "", w)
        alt = by_clean.get(cw)
        if alt and alt["l"] > rows[w]["l"]:
            rows[w] = dict(alt)

    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"输出 {OUT} ({os.path.getsize(OUT)/1024:.0f} KB)  来源: {src_cnt}")

    dist = {}
    for w in idioms:
        dist[rows[w]["l"]] = dist.get(rows[w]["l"], 0) + 1
    print("等级分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))

    common = [w for w in idioms if rows[w]["l"] >= COMMON_LEVEL]
    json.dump({"level": COMMON_LEVEL, "words": common},
              open(OUT_COMMON, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"常用库 level>={COMMON_LEVEL}: {len(common)} 条 ({len(common)/len(idioms)*100:.1f}%) "
          f"→ {OUT_COMMON} ({os.path.getsize(OUT_COMMON)/1024:.0f} KB)")

    # 自检：五级分级表 683 条落在哪一档（软先验，仅作参考）
    gp = os.path.join(TEMP, "grade_rows.json")
    if os.path.exists(gp):
        tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
        ok = ok1 = tot = 0
        for g in json.load(open(gp, encoding="utf-8")):
            w = g["word"]
            if w not in rows or rows[w]["l"] == 0:
                continue
            tot += 1
            d = abs(rows[w]["l"] - tgt[g["code"]])
            if d == 0:
                ok += 1
            if d <= 1:
                ok1 += 1
        if tot:
            print(f"分级表校验: 严格 {ok/tot*100:.1f}%  容差±1 {ok1/tot*100:.1f}%  (n={tot})")


if __name__ == "__main__":
    main()
