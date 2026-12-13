# -*- coding: utf-8 -*-
"""重新标定兜底 ladder：既要贴合五级分级表，又不能让某一档吞掉大半个常用库。

上一版拟合只追求「严格命中率」，结果 level 6 的阈值 (200,250) 太松，
3 964 条全挤进去，分布畸形。这里加一个「档位规模」惩罚项再搜索。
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
idioms = [d["word"] for d in json.load(open(DATA + r"\idiom_clean.json", encoding="utf-8"))]
idiomset = set(idioms)
tgt = {"T1": 9, "T2": 8, "T3": 7, "T4": 6, "T5": 5}

# 拟合样本：在分级表里、没有 CCL 的词（唯一能同时看到兜底信号与真值的）
sample = [(th.get(w, 0), su.get(w, 0), tgt[c]) for w, c in grade.items()
          if w in idiomset and w not in ccl]
# 分布样本：全库里没有 CCL、也不在分级表的词（占绝大多数）
dist_words = [(th.get(w, 0), su.get(w, 0)) for w in idioms if w not in ccl and w not in grade]
print("拟合样本", len(sample), "分布样本", len(dist_words))

def ladder_level(t, s, ladder):
    for lv, a, b in ladder:
        if t >= a or s >= b:
            return lv
    return 0

def evaluate(ladder):
    ok = ok1 = 0
    for t, s, g in sample:
        d = abs(ladder_level(t, s, ladder) - g)
        if d == 0: ok += 1
        if d <= 1: ok1 += 1
    strict, tol1 = ok / len(sample), ok1 / len(sample)
    # 分布：只看有信号的
    dist = collections.Counter(ladder_level(t, s, ladder) for t, s in dist_words if t or s)
    n = sum(dist.values())
    common = sum(v for k, v in dist.items() if k >= 3)
    # 常用库内部各档占比，最大一档越小越好
    inner = [v / common for k, v in dist.items() if k >= 3] if common else [0]
    return strict, tol1, dist, n, common, max(inner)

# 候选阈值：按 THUOCL / SUBTLEX 的分位取，保证每档规模可控
TH = sorted(v for v in th.values() if v > 0)
SU = sorted(v for v in su.values() if v > 0)
def q(v, p):
    return v[min(len(v) - 1, int(len(v) * p))]

# 逐档：第 k 档的 THUOCL 阈值取全库分位 p，SUBTLEX 取分位 q
# 让常用库（>=3）约占 18-20%，其中 3..9 七档尽量均匀
CANDS = []
for p in [0.9995, 0.999, 0.998, 0.995, 0.99, 0.98, 0.97, 0.96, 0.95, 0.93, 0.90, 0.87, 0.84, 0.80, 0.76, 0.72, 0.68, 0.64]:
    CANDS.append(max(1, int(q(TH, p))))
CANDS = sorted(set(CANDS), reverse=True)
SCANDS = [max(1, int(q(SU, p))) for p in [0.9999, 0.9995, 0.999, 0.998, 0.995, 0.99, 0.98, 0.97, 0.96, 0.94, 0.92, 0.90, 0.87, 0.84, 0.80]]
SCANDS = sorted(set(SCANDS), reverse=True)
print("THUOCL 候选", CANDS)
print("SUBTLEX 候选", SCANDS)

best = None
# 只搜索 9/8/7/6 四档（5 及以下影响小，用原值），且强制单调
for a9 in CANDS[:6]:
    for a8 in CANDS[1:9]:
        if a8 >= a9: continue
        for a7 in CANDS[2:13]:
            if a7 >= a8: continue
            for a6 in CANDS[3:18]:
                if a6 >= a7: continue
                for b9 in SCANDS[:5]:
                    for b8 in SCANDS[1:8]:
                        if b8 >= b9: continue
                        for b7 in SCANDS[2:12]:
                            if b7 >= b8: continue
                            for b6 in SCANDS[3:15]:
                                if b6 >= b7: continue
                                lad = [(9, a9, b9), (8, a8, b8), (7, a7, b7), (6, a6, b6),
                                       (5, 150, 200), (4, 100, 150), (3, 80, 10), (2, 40, 5), (1, 1, 1)]
                                strict, tol1, dist, n, common, mx = evaluate(lad)
                                if common < n * 0.12 or common > n * 0.30:
                                    continue
                                if mx > 0.42:
                                    continue
                                obj = strict * 2 + tol1 + (0.45 - mx)
                                if best is None or obj > best[0]:
                                    best = (obj, lad, strict, tol1, dict(dist), n, common, mx)
print()
if best:
    _, lad, strict, tol1, dist, n, common, mx = best
    print(f"最优: 严格 {strict*100:.1f}%  ±1 {tol1*100:.1f}%  常用 {common}/{n}  最大档占比 {mx*100:.0f}%")
    for x in lad:
        print(f"  {x},")
    print("分布:", " ".join(f"{k}:{dist.get(k,0)}" for k in range(9, -1, -1)))
