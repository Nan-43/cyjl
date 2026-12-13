# -*- coding: utf-8 -*-
"""用 CCL 真实频次 + 五级分级表，标定成语熟悉度的阈值。

思路：
  分级表给了 683 条词库内的成语一个「金标准」T1..T5（T1 最常用）。
  用 CCL 频次当主信号，找一组阈值，让这 683 条尽量落回它该在的档；
  同时保证阈值在全部 30 870 条上切出来的分布合理（常用库不该只有几百条，
  也不该把大半个词库都算成常用）。
"""
import json, os, collections, math

ROOT = r"D:\1\课\人工智能基础\cyjl"
ccl = json.load(open(ROOT + r"\data\idiom_ccl.json", encoding="utf-8"))
freq = json.load(open(ROOT + r"\data\idiom_freq.json", encoding="utf-8"))
grade = json.load(open(ROOT + r"\temp\grade_rows.json", encoding="utf-8"))
idioms = [d["word"] for d in json.load(open(ROOT + r"\data\idiom_clean.json", encoding="utf-8"))]
known = set(idioms)

out = []
out.append(f"CCL 已查 {len(ccl)} 条；分级表 {len(grade)} 条")
have = [g for g in grade if g["word"] in known]
out.append(f"分级表在词库内 {len(have)} 条，其中查过 CCL 的 {sum(1 for g in have if g['word'] in ccl)} 条")

# 各 T 档的 CCL 频次分布
out.append("")
out.append("各档 CCL 频次（有 CCL 数据的）")
for code in ["T1", "T2", "T3", "T4", "T5"]:
    vs = sorted(ccl[g["word"]] for g in have if g["code"] == code and g["word"] in ccl)
    if vs:
        out.append(f"  {code}: n={len(vs)} 最小 {vs[0]} 25% {vs[len(vs)//4]} 中位 {vs[len(vs)//2]} "
                   f"75% {vs[len(vs)*3//4]} 最大 {vs[-1]}")

# 分级表 vs 我当前 level 的分歧，重点看 CCL 能不能纠正
out.append("")
out.append("分级表 T1/T2 但 CCL 频次很低的（我的阈值可能把它漏了）")
low = [(g["word"], g["code"], ccl.get(g["word"]), freq.get(g["word"], {}).get("l", 0))
       for g in have if g["code"] in ("T1", "T2") and g["word"] in ccl]
low.sort(key=lambda x: x[2] or 0)
for w, c, n, l in low[:20]:
    out.append(f"  {w} {c} CCL={n} 我的level={l}")

out.append("")
out.append("分级表 T5 但 CCL 频次很高的（可能是原表口径旧）")
hi = [(g["word"], g["code"], ccl.get(g["word"]), freq.get(g["word"], {}).get("l", 0))
      for g in have if g["code"] in ("T4", "T5") and g["word"] in ccl]
hi.sort(key=lambda x: -(x[2] or 0))
for w, c, n, l in hi[:15]:
    out.append(f"  {w} {c} CCL={n} 我的level={l}")

# 试几组阈值，看 683 条金标准落档准确率 + 全库分布
out.append("")
out.append("=== 阈值标定 ===")


def assign(n, cuts):
    """cuts = [c1,c2,c3,c4] 从高到低，返回 5..1 档（5=T1 最常用），0=无"""
    if not n:
        return 0
    for i, c in enumerate(cuts):
        if n >= c:
            return 5 - i
    return 1


target = {"T1": 5, "T2": 4, "T3": 3, "T4": 2, "T5": 1}
best = None
for c1 in [3000, 2000, 1500, 1200, 1000, 800, 600]:
    for c2 in [1200, 1000, 800, 600, 500, 400]:
        if c2 >= c1:
            continue
        for c3 in [800, 600, 400, 300, 250, 200]:
            if c3 >= c2:
                continue
            for c4 in [400, 300, 200, 150, 100, 60, 40]:
                if c4 >= c3:
                    continue
                cuts = [c1, c2, c3, c4]
                ok = tot = 0
                for g in have:
                    if g["word"] not in ccl:
                        continue
                    tot += 1
                    if assign(ccl[g["word"]], cuts) == target[g["code"]]:
                        ok += 1
                if not tot:
                    continue
                acc = ok / tot
                if best is None or acc > best[0]:
                    best = (acc, cuts, ok, tot)
out.append(f"最佳严格命中: {best[0]*100:.1f}% ({best[2]}/{best[3]}) cuts={best[1]}")

# 容差 ±1 档
cuts = best[1]
ok1 = tot = 0
conf = collections.Counter()
for g in have:
    if g["word"] not in ccl:
        continue
    tot += 1
    a = assign(ccl[g["word"]], cuts)
    if abs(a - target[g["code"]]) <= 1:
        ok1 += 1
    conf[(target[g["code"]], a)] += 1
out.append(f"容差 ±1 档: {ok1/tot*100:.1f}%")
out.append("混淆矩阵（行=金标准，列=CCL 判定 1..5）")
out.append("       " + " ".join(f"{i:>4}" for i in range(1, 6)))
for t in [5, 4, 3, 2, 1]:
    out.append(f"T{6-t:>4}  " + " ".join(f"{conf.get((t,a),0):>4}" for a in range(1, 6)))

# 全库分布
out.append("")
dist = collections.Counter(assign(ccl.get(w), cuts) for w in ccl)
out.append(f"已查 CCL 的 {len(ccl)} 条落档分布: " + " ".join(f"{k}:{dist.get(k,0)}" for k in range(5, -1, -1)))

open(ROOT + r"\temp\an_ccl.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
