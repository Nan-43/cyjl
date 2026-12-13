# -*- coding: utf-8 -*-
"""看 CCL 频次和 THUOCL/SUBTLEX 频次的关系，为「无 CCL 时预测 CCL」找模型。"""
import json, math, os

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

pairs = [(th.get(w, 0), su.get(w, 0), n) for w, n in ccl.items()]
print("样本", len(pairs), "条")

# 相关性（对数域）
def corr(xs, ys):
    n = len(xs)
    mx, my = sum(xs)/n, sum(ys)/n
    num = sum((xs[i]-mx)*(ys[i]-my) for i in range(n))
    dx = math.sqrt(sum((x-mx)**2 for x in xs))
    dy = math.sqrt(sum((y-my)**2 for y in ys))
    return num/(dx*dy) if dx and dy else 0

lx = [math.log1p(p[0]) for p in pairs]
ly = [math.log1p(p[1]) for p in pairs]
lz = [math.log1p(p[2]) for p in pairs]
print(f"log(THUOCL) vs log(CCL): r={corr(lx,lz):.3f}")
print(f"log(SUBTLEX) vs log(CCL): r={corr(ly,lz):.3f}")

# 二元最小二乘：log(CCL+1) = a*log(THUOCL+1) + b*log(SUBTLEX+1) + c
n = len(pairs)
# 正规方程
import itertools
S11 = sum(x*x for x in lx); S12 = sum(x*y for x, y in zip(lx, ly)); S22 = sum(y*y for y in ly)
S1 = sum(lx); S2 = sum(ly)
T1 = sum(x*z for x, z in zip(lx, lz)); T2 = sum(y*z for y, z in zip(ly, lz)); T0 = sum(lz)
# [S11 S12 S1][a]   [T1]
# [S12 S22 S2][b] = [T2]
# [S1  S2  n ][c]   [T0]
import copy
A = [[S11, S12, S1], [S12, S22, S2], [S1, S2, n]]
B = [T1, T2, T0]
# 高斯消元
M = [row[:] + [B[i]] for i, row in enumerate(A)]
for i in range(3):
    p = max(range(i, 3), key=lambda r: abs(M[r][i]))
    M[i], M[p] = M[p], M[i]
    if abs(M[i][i]) < 1e-12:
        continue
    for r in range(3):
        if r != i:
            f = M[r][i] / M[i][i]
            for c in range(i, 4):
                M[r][c] -= f * M[i][c]
a, b, c = [M[i][3]/M[i][i] if abs(M[i][i]) > 1e-12 else 0 for i in range(3)]
print(f"模型: log(CCL+1) = {a:.4f}*log(THUOCL+1) + {b:.4f}*log(SUBTLEX+1) + {c:.4f}")

err = []
for (t, s, z), X, Y in zip(pairs, lx, ly):
    pred = math.expm1(a*X + b*Y + c)
    err.append(abs(math.log1p(pred) - math.log1p(z)))
err.sort()
print(f"log 域绝对误差: 中位 {err[len(err)//2]:.3f} 75% {err[len(err)*3//4]:.3f} 90% {err[int(len(err)*0.9)]:.3f}")
print(f"  → 预测值与真值大约差 {math.exp(err[len(err)//2]):.2f} 倍（中位）")

# 只看 THUOCL 单变量的比例关系
ratios = [(n / t) for t, s, n in pairs if t >= 50 and n >= 50]
ratios.sort()
print(f"\nCCL/THUOCL 比值 (n={len(ratios)}): 中位 {ratios[len(ratios)//2]:.2f} "
      f"25% {ratios[len(ratios)//4]:.2f} 75% {ratios[len(ratios)*3//4]:.2f}")
