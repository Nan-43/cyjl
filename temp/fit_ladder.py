# -*- coding: utf-8 -*-
"""标定 THUOCL/SUBTLEX 兜底阈值，使其尽量贴合五级分级表。

只对「不在 CCL、但在分级表里」的词做拟合——这批词是唯一能同时看到
兜底信号（THUOCL/SUBTLEX 频次）和真值（T 档）的样本。
"""
import json, os, math, collections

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
idioms = {d["word"] for d in json.load(open(DATA + r"\idiom_clean.json", encoding="utf-8"))}

tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}
sample = [(th.get(w, 0), su.get(w, 0), tgt[c]) for w, c in grade.items()
          if w in idioms and w not in ccl]
print("拟合样本", len(sample), "条")

# 各 T 档的 THUOCL / SUBTLEX 频次分位
for code in ["T1", "T2", "T3", "T4", "T5"]:
    ts = sorted(th.get(w, 0) for w, c in grade.items() if c == code and w in idioms and w not in ccl)
    ss = sorted(su.get(w, 0) for w, c in grade.items() if c == code and w in idioms and w not in ccl)
    if ts:
        q = lambda v, p: v[min(len(v)-1, int(len(v)*p))]
        print(f"  {code}: n={len(ts)} THUOCL 中位 {q(ts,.5)} 25% {q(ts,.25)} | SUBTLEX 中位 {q(ss,.5)} 25% {q(ss,.25)}")


def ladder_level(t, s, ladder):
    for lv, a, b in ladder:
        if t >= a or s >= b:
            return lv
    return 0


def score(ladder, tol=1):
    ok = ok1 = 0
    for t, s, g in sample:
        d = abs(ladder_level(t, s, ladder) - g)
        if d == 0:
            ok += 1
        if d <= tol:
            ok1 += 1
    return ok / len(sample), ok1 / len(sample)


base = [(9, 5000, 300), (8, 2000, 150), (7, 1000, 100), (6, 600, 60),
        (5, 300, 35), (4, 150, 20), (3, 80, 10), (2, 40, 5), (1, 1, 1)]
print("基线 严格 %.1f%%  ±1 %.1f%%" % tuple(x*100 for x in score(base)))

# 逐档独立搜索：每档的 THUOCL 下限、SUBTLEX 下限各在候选集里挑，让该档命中率最高
# 顺序从高到低，保证单调（高档阈值必须 > 低档）
cur = [list(x) for x in base]
best = score([tuple(x) for x in cur])
TH_CANDS = [8000, 6000, 5000, 4000, 3000, 2500, 2000, 1600, 1200, 1000, 800, 600, 450, 300, 200, 150, 100, 80, 40, 20, 1]
SU_CANDS = [500, 400, 300, 250, 200, 150, 120, 100, 80, 60, 50, 40, 35, 30, 25, 20, 15, 12, 10, 8, 5, 3, 1]
for sweep in range(4):
    improved = False
    for i in range(9):
        for a in TH_CANDS:
            for b in SU_CANDS:
                trial = [list(x) for x in cur]
                trial[i] = [trial[i][0], a, b]
                # 单调性检查
                okmono = True
                for j in range(8):
                    if trial[j][1] <= trial[j+1][1] or trial[j][2] <= trial[j+1][2]:
                        okmono = False
                        break
                if not okmono:
                    continue
                sc = score([tuple(x) for x in trial])
                if sc > best:
                    best, cur, improved = sc, trial, True
    print(f"  sweep {sweep}: 严格 {best[0]*100:.1f}%  ±1 {best[1]*100:.1f}%")
    if not improved:
        break
print("最优 ladder:")
for lv, a, b in cur:
    print(f"  ({lv}, {a}, {b}),")
print("严格 %.1f%%  ±1 %.1f%%" % tuple(x*100 for x in best))
