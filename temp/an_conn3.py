# -*- coding: utf-8 -*-
"""常用库单独成链的连通性：只用 level>=L 的词随机走，能走多长。"""
import csv, json, random, collections, io, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

rows = list(csv.DictReader(open("out/idioms_coded.csv", encoding="utf-8")))
# 去重：CSV 里带标点与不带标点的同一条成语会出现两次，统计时只算一次
seen = set()
uniq = []
for r in rows:
    if r["word"] in seen:
        continue
    seen.add(r["word"])
    uniq.append(r)
rows = uniq
fr = json.load(open("data/idiom_freq.json", encoding="utf-8"))

by_start = collections.defaultdict(list)
for r in rows:
    by_start[r["first_syl"]].append(r)

random.seed(20261129)
for L in (2, 3, 4, 5):
    words = [r for r in rows if int(r["level"]) >= L]
    ids = {r["word"]: r for r in words}
    starts = [r for r in words]
    lengths = []
    for _ in range(60):
        cur = random.choice(starts)
        n = 1
        seen = {cur["word"]}
        while n < 600:
            nxt = [r for r in by_start[cur["last_syl"]] if int(r["level"]) >= L and r["word"] not in seen]
            if not nxt:
                break
            cur = random.choice(nxt)
            seen.add(cur["word"])
            n += 1
        lengths.append(n)
    lengths.sort()
    syl_out = sum(1 for s, lst in by_start.items() if any(int(r["level"]) >= L for r in lst))
    print(f"level>={L}: {len(words):5d} 条 | 平均 {sum(lengths)/len(lengths):6.1f} 步 | "
          f"中位 {lengths[len(lengths)//2]:3d} | 最长 {lengths[-1]:3d} | 有出口音节 {syl_out}/{len(by_start)}")
