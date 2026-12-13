# -*- coding: utf-8 -*-
"""只调 level 6 这一档的阈值，看能不能既保持金标准命中率、又把 3 964 条的堆积拆开。"""
import json, math, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
TEMP = ROOT + r"\temp"
DATA = ROOT + r"\data"

th = {}
for line in open(TEMP + r"\THUOCL_chengyu.txt", encoding="utf-8"):
    p = [x.strip() for x in line.split("\t") if x.strip()]
    if len(p) >= 2:
        try:
            th[p[0]] = int(p[1])
        except ValueError:
            pass
su = {r["Word"]: r["WCount"]
      for r in json.load(open(TEMP + r"\subtlex-ch-wf.json", encoding="utf-8"))["data"] if r.get("Word")}
ccl = json.load(open(DATA + r"\idiom_ccl.json", encoding="utf-8"))
grade = {g["word"]: g["code"] for g in json.load(open(TEMP + r"\grade_rows.json", encoding="utf-8"))}
idioms = [d["word"] for d in json.load(open(DATA + r"\idiom_clean.json", encoding="utf-8"))]
tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
CCL_CUTS = [(20000, 9), (12000, 8), (8000, 7), (5000, 6), (3000, 5), (1800, 4), (1000, 3), (400, 2), (100, 1)]

def ccl_level(n):
    if not n: return 0
    for c, lv in CCL_CUTS:
        if n >= c: return lv
    return 1

def ladder_level(t, s, lad):
    for lv, a, b in lad:
        if t >= a or s >= b: return lv
    return 0

sample = [(th.get(w,0), su.get(w,0), tgt[c]) for w, c in grade.items()
          if w in set(idioms) and w not in ccl]
print("拟合样本", len(sample))

base = [(9, 8000, 500), (8, 6000, 400), (7, 5000, 300)]
tail = [(5, 150, 200), (4, 100, 150), (3, 80, 10), (2, 40, 5), (1, 1, 1)]

best = None
for a6 in [4000, 3000, 2500, 2000, 1500, 1200, 1000, 800, 600, 400, 300, 200]:
    for b6 in [400, 350, 300, 250, 200, 180, 160, 140, 120, 100, 80, 60]:
        lad = base + [(6, a6, b6)] + tail
        ok = ok1 = 0
        for t, s, g in sample:
            d = abs(ladder_level(t, s, lad) - g)
            if d == 0: ok += 1
            if d <= 1: ok1 += 1
        strict, tol1 = ok/len(sample), ok1/len(sample)
        # 分布（只统计有信号的）
        dist = collections.Counter()
        for w in idioms:
            if w in ccl:
                dist[ccl_level(ccl[w])] += 1
            else:
                dist[ladder_level(th.get(w,0), su.get(w,0), lad)] += 1
        n_sig = sum(dist.values())
        common = sum(v for k, v in dist.items() if k >= 3)
        inner = [dist.get(k,0) for k in range(3, 10)]
        mx = max(inner)/max(1, common)
        # 惩罚：最大档占比超过 40% 就扣分
        obj = strict * 2 + tol1 - max(0, mx - 0.40) * 3
        if best is None or obj > best[0]:
            best = (obj, a6, b6, strict, tol1, dict(dist), n_sig, common, mx)

_, a6, b6, strict, tol1, dist, n_sig, common, mx = best
print(f"最优 L6 阈值 THUOCL>={a6} 或 SUBTLEX>={b6}")
print(f"  严格 {strict*100:.1f}%  ±1 {tol1*100:.1f}%  常用 {common}/{n_sig}  最大档占比 {mx*100:.0f}%")
print("  分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))

lad = base + [(6, a6, b6)] + tail
print("\n完整 LADDER:")
for x in lad:
    print(f"  {x},")

# 用这个 ladder 看各档样例
print("\n各档样例")
for L in range(9, 0, -1):
    p = [w for w in idioms if (ccl_level(ccl[w]) if w in ccl else ladder_level(th.get(w,0), su.get(w,0), lad)) == L]
    if p:
        print(f"  L{L} (n={len(p)}): {' '.join(p[:8])}")
