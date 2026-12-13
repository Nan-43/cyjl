# -*- coding: utf-8 -*-
"""方案对比：兜底信号怎么映射到等级最贴合五级分级表？

A) 手工 ladder（在 THUOCL/SUBTLEX 上直接切）
B) 回归预测 CCL 频次，再套同一套 CCL 阈值
C) 二者结合：ladder 决定「是不是常用」，回归值决定具体档位
用「不在 CCL 样本里、但在分级表里」的 328 条做验证。
"""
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
idioms = {d["word"] for d in json.load(open(DATA + r"\idiom_clean.json", encoding="utf-8"))}
tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}

A_, B_, C_ = 0.3889, 0.2135, 5.5183     # 上面拟合出的回归系数

def pred_ccl(t, s):
    return math.expm1(A_ * math.log1p(t) + B_ * math.log1p(s) + C_)

CCL_CUTS = [(20000, 9), (12000, 8), (8000, 7), (5000, 6), (3000, 5), (1800, 4), (1000, 3), (400, 2), (100, 1)]
def cut_level(n):
    if not n:
        return 0
    for c, lv in CCL_CUTS:
        if n >= c:
            return lv
    return 1

LADDER = [(9, 8000, 500), (8, 6000, 400), (7, 5000, 300), (6, 200, 250),
          (5, 150, 200), (4, 100, 150), (3, 80, 10), (2, 40, 5), (1, 1, 1)]
def ladder_level(t, s):
    for lv, a, b in LADDER:
        if t >= a or s >= b:
            return lv
    return 0

sample = [(w, th.get(w, 0), su.get(w, 0), tgt[c]) for w, c in grade.items()
          if w in idioms and w not in ccl]
print("验证样本", len(sample), "条")

def evaluate(fn, name):
    ok = ok1 = 0
    conf = collections.Counter()
    for w, t, s, g in sample:
        a = fn(t, s)
        d = abs(a - g)
        if d == 0:
            ok += 1
        if d <= 1:
            ok1 += 1
        conf[(g, a)] += 1
    print(f"{name}: 严格 {ok/len(sample)*100:.1f}%  ±1 {ok1/len(sample)*100:.1f}%")
    return conf

evaluate(lambda t, s: ladder_level(t, s), "A 手工 ladder")
evaluate(lambda t, s: cut_level(pred_ccl(t, s)), "B 回归预测 CCL")
# C：用 ladder 的「高低」定粗档，回归值细化
def combo(t, s):
    lv = ladder_level(t, s)
    p = cut_level(pred_ccl(t, s))
    if lv == 0:
        return 0
    # 两者取平均后取整，避免单边失真
    return max(1, min(9, round((lv + p) / 2)))
evaluate(combo, "C 平均")

# 看回归预测在分级表上的实际分布
print("\n回归预测 CCL 在分级表各档的分位")
for code in ["T1", "T2", "T3", "T4", "T5"]:
    vs = sorted(pred_ccl(th.get(w,0), su.get(w,0)) for w, c in grade.items()
                if c == code and w in idioms and w not in ccl)
    if vs:
        q = lambda v, p: v[min(len(v)-1, int(len(v)*p))]
        print(f"  {code}: n={len(vs)} 中位 {q(vs,.5):.0f} 25% {q(vs,.25):.0f} 75% {q(vs,.75):.0f}")
