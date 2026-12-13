# -*- coding: utf-8 -*-
"""验证「常用成语库」的连通性：只用常用库能不能一直接下去。"""
import json, collections, csv, random

ROOT = r"D:\1\课\人工智能基础\cyjl"
th = {}
for line in open(ROOT + r"\temp\THUOCL_chengyu.txt", encoding="utf-8"):
    p = [x.strip() for x in line.split("\t") if x.strip()]
    if len(p) >= 2:
        try:
            th[p[0]] = int(p[1])
        except ValueError:
            pass
su = {r["Word"]: r["WCount"] for r in json.load(open(ROOT + r"\temp\subtlex-ch-wf.json", encoding="utf-8"))["data"]}
idioms = [d["word"] for d in json.load(open(ROOT + r"\data\idiom_clean.json", encoding="utf-8"))]

LADDER = [(9, 5000, 300), (8, 2000, 150), (7, 1000, 100), (6, 600, 60),
          (5, 300, 35), (4, 150, 20), (3, 80, 10), (2, 40, 5), (1, 1, 1)]


def level(w):
    t, s = th.get(w, 0), su.get(w, 0)
    for lv, a, b in LADDER:
        if t >= a or s >= b:
            return lv
    return 0


lv = {w: level(w) for w in idioms}
rows = list(csv.DictReader(open(ROOT + r"\out\idioms_coded.csv", encoding="utf-8-sig")))
byid = {r["word"]: r for r in rows}
idioms = [w for w in idioms if w in byid]      # 带标点被 clean 掉的那几条对不上，忽略
lv = {w: lv[w] for w in idioms}

out = []
for P in [2, 3, 4]:
    common = {w for w in idioms if lv[w] >= P}
    out.append(f"=== 常用库 level>={P}: {len(common)} 条 ===")
    # 只用常用库：每个音节的出口数
    head = collections.Counter()
    tail = collections.Counter()
    for w in common:
        r = byid[w]
        head[r["first_syl"]] += 1
        tail[r["last_syl"]] += 1
    dead = [s for s in tail if head[s] == 0]
    out.append(f"  有出口的音节 {len(head)}/386；死路音节(有尾无头) {len(dead)}: {dead[:12]}")
    # 从常用库随机开局，随机接，看平均能走多少步
    random.seed(7)
    by_start = collections.defaultdict(list)
    for w in common:
        by_start[byid[w]["first_syl"]].append(w)
    by_start = {k: v for k, v in by_start.items()}
    lens = []
    for trial in range(300):
        w = random.choice(sorted(common))
        used = {w}
        steps = 0
        while steps < 500:
            s = byid[w]["last_syl"]
            cand = [x for x in by_start.get(s, []) if x not in used]
            if not cand:
                break
            w = random.choice(cand)
            used.add(w)
            steps += 1
        lens.append(steps)
    lens.sort()
    out.append(f"  随机走（只用常用库）: 平均 {sum(lens)/len(lens):.1f} 步，"
               f"中位 {lens[len(lens)//2]}，最长 {lens[-1]}")
    # 分布：多少音节有 >=N 个常用出口
    for N in [1, 2, 3, 5, 10]:
        out.append(f"  常用出口>={N} 的音节: {sum(1 for s in head if head[s] >= N)}")

# 冷门成语占比：如果机器只在常用库里挑，玩家需要认识多少
out.append("")
out.append("=== 机器只用常用库时，每条链的尾音是否有常用出口 ===")
for P in [2, 3]:
    common = {w for w in idioms if lv[w] >= P}
    head = collections.Counter()
    for w in common:
        head[byid[w]["first_syl"]] += 1
    alltail = collections.Counter()
    for w in idioms:
        alltail[byid[w]["last_syl"]] += 1
    bad = [s for s in alltail if head[s] == 0]
    out.append(f"  level>={P}: 全部成语的尾音里有 {len(bad)}/386 个没有常用出口")

open(ROOT + r"\temp\an_conn2.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
