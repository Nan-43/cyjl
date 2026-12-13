# -*- coding: utf-8 -*-
"""把「五级分级表」和我的 THUOCL/SUBTLEX 分级对齐，看一致性，并拟合映射。"""
import json, collections

ROOT = r"D:\1\课\人工智能基础\cyjl"
rows = json.load(open(ROOT + r"\temp\grade_rows.json", encoding="utf-8"))
freq = json.load(open(ROOT + r"\data\idiom_freq.json", encoding="utf-8"))
idioms = {d["word"] for d in json.load(open(ROOT + r"\data\idiom_clean.json", encoding="utf-8"))}

out = []
have = [r for r in rows if r["word"] in idioms]
miss = [r["word"] for r in rows if r["word"] not in idioms]
out.append(f"分级表 696 条，词库里有 {len(have)} 条，缺 {len(miss)} 条: {miss[:10]}")

# T1..T5 → 我该给的等级区间（T1 最常用）
T2L = {"T1": (8, 9), "T2": (7, 8), "T3": (6, 7), "T4": (5, 6), "T5": (4, 5)}

cross = collections.Counter()
out.append("")
out.append("交叉表（行=分级表 T 档，列=我的 level）")
out.append("       " + " ".join(f"{i:>4}" for i in range(10)))
for code in ["T1", "T2", "T3", "T4", "T5"]:
    cnt = collections.Counter()
    for r in have:
        if r["code"] == code:
            cnt[freq.get(r["word"], {}).get("l", 0)] += 1
            cross[(code, freq.get(r["word"], {}).get("l", 0))] += 1
    out.append(f"{code:>4}  " + " ".join(f"{cnt.get(i,0):>4}" for i in range(10)))

# 一致性：T 档越高，我的 level 应该越高
order = {"T1": 5, "T2": 4, "T3": 3, "T4": 2, "T5": 1}
pairs = [(order[r["code"]], freq.get(r["word"], {}).get("l", 0)) for r in have]
# Spearman
import math
n = len(pairs)
def rank(v):
    s = sorted(range(len(v)), key=lambda i: v[i])
    rk = [0]*len(v)
    i = 0
    while i < len(s):
        j = i
        while j+1 < len(s) and v[s[j+1]] == v[s[i]]: j += 1
        avg = (i+j)/2 + 1
        for k in range(i, j+1): rk[s[k]] = avg
        i = j+1
    return rk
ra = rank([p[0] for p in pairs]); rb = rank([p[1] for p in pairs])
ma = sum(ra)/n; mb = sum(rb)/n
num = sum((ra[i]-ma)*(rb[i]-mb) for i in range(n))
den = math.sqrt(sum((x-ma)**2 for x in ra) * sum((x-mb)**2 for x in rb))
out.append("")
out.append(f"Spearman 相关（T 档 vs 我的 level）: {num/den:.3f}  (n={n})")

# 每个 T 档我的 level 中位数
for code in ["T1", "T2", "T3", "T4", "T5"]:
    ls = sorted(freq.get(r["word"], {}).get("l", 0) for r in have if r["code"] == code)
    if ls:
        out.append(f"  {code}: n={len(ls)} 我的 level 中位 {ls[len(ls)//2]} 均值 {sum(ls)/len(ls):.2f} 最小 {ls[0]} 最大 {ls[-1]}")

# 关键分歧：T1/T2（最常用）里我的 level 低的
out.append("")
bad = [(r["word"], r["code"], freq.get(r["word"], {})) for r in have
       if r["code"] in ("T1", "T2") and freq.get(r["word"], {}).get("l", 0) < 5]
out.append(f"T1/T2 里我判成 level<5 的 {len(bad)} 条:")
for w, c, f in bad[:25]:
    out.append(f"  {w} {c} {f}")
# 反向：level 0 但我给高等级的不存在，看 level>=8 里不在分级表的
out.append("")
hi = [(w, v["l"], v["t"], v["s"]) for w, v in freq.items() if v.get("l", 0) >= 8]
out.append(f"我判 level>=8 的 {len(hi)} 条（前 15）: {hi[:15]}")

open(ROOT + r"\temp\an_grade.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
