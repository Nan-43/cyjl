# -*- coding: utf-8 -*-
"""抓取并合并公开词频表，产出 data/idiom_freq_raw.json（原始证据，还没切档）。

两个来源互补：
  THUOCL_chengyu  THUNLP 成语词表，8 519 条，语料=新浪新闻 2016，带频次
  SUBTLEX-CH      字幕语料词频，99 121 条词，口语性强，能补上新闻里少见的成语

两者都是 MIT / 学术公开数据，只取「词 → 频次」，原始文件缓存到 temp/ 不提交。

注意：这个脚本只负责「把两份公开词频表抓下来、算一个混合分」。
真正的 0..9 级常用度由 build/merge_freq.py 产出（它会再叠上北大 CCL 实测频次
与五级分级表，输出 data/idiom_freq.json）。所以这里写到 *_raw.json，
避免把 merge_freq.py 的成果覆盖掉。

用法：
    python build/fetch_freq.py          # 有缓存就不重复下载
    python build/fetch_freq.py --force  # 强制重新下载
"""
import json
import math
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = os.path.join(ROOT, "temp")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "idiom_freq_raw.json")   # 原始证据；idiom_freq.json 由 merge_freq.py 产出
OUT_COMMON = os.path.join(DATA, "idiom_common_raw.json")

# 熟悉度分级：两个来源任一边够高频就升一级。阈值来自两张表的分位数，
# 目标是「一个受过普通教育的成年人认得」——level>=3 约 5 900 条，覆盖日常阅读的绝大多数成语。
# 每条 (等级, THUOCL 频次下限, SUBTLEX 频次下限)
LADDER = [(9, 5000, 300), (8, 2000, 150), (7, 1000, 100), (6, 600, 60),
          (5, 300, 35), (4, 150, 20), (3, 80, 10), (2, 40, 5), (1, 1, 1)]
COMMON_LEVEL = 3          # >= 这一级算「常用成语库」

SRC = {
    "thuocl": ("THUOCL_chengyu.txt",
               "https://cdn.jsdelivr.net/gh/thunlp/THUOCL@master/data/THUOCL_chengyu.txt"),
    "subtlex": ("subtlex-ch-wf.json",
                "https://cdn.jsdelivr.net/gh/leonsilicon/subtlex-ch-wf@main/SUBTLEX-CH-WF.json"),
}
UA = {"User-Agent": "Mozilla/5.0 (cyjl build script)"}

# 融合权重：新闻语料更接近「读书看报会碰到」，字幕语料补口语。
# 两个来源的计数尺度差很多（THUOCL 最高 5.4 万，SUBTLEX 最高 4800），
# 所以各自取 log 后再线性混合，不直接相加。
W_THUOCL = 1.0
W_SUBTLEX = 0.55


def fetch(name, url, force=False):
    fn, _ = SRC[name]
    path = os.path.join(TEMP, fn)
    if os.path.exists(path) and not force:
        print(f"  缓存 {fn} ({os.path.getsize(path)/1024:.0f} KB)")
        return path
    print(f"  下载 {url}")
    req = urllib.request.Request(url, headers=UA)
    data = urllib.request.urlopen(req, timeout=180).read()
    os.makedirs(TEMP, exist_ok=True)
    open(path, "wb").write(data)
    print(f"  → {fn} ({len(data)/1024:.0f} KB)")
    return path


def load_thuocl(path):
    """每行 `成语 \\t 频次`"""
    out = {}
    for line in open(path, encoding="utf-8"):
        parts = [p.strip() for p in line.split("\t") if p.strip()]
        if len(parts) < 2:
            continue
        try:
            out[parts[0]] = int(parts[1])
        except ValueError:
            continue
    return out


def load_subtlex(path):
    obj = json.load(open(path, encoding="utf-8"))
    return {r["Word"]: r["WCount"] for r in obj["data"] if r.get("Word")}


def level_of(t, s):
    """0 = 查不到（生僻），9 = 最常用"""
    for lv, a, b in LADDER:
        if t >= a or s >= b:
            return lv
    return 0


def main():
    force = "--force" in sys.argv
    print("抓取词频表")
    p_th = fetch("thuocl", SRC["thuocl"][1], force)
    p_su = fetch("subtlex", SRC["subtlex"][1], force)

    th = load_thuocl(p_th)
    su = load_subtlex(p_su)
    print(f"  THUOCL {len(th)} 条 / SUBTLEX {len(su)} 词")

    idioms = [d["word"] for d in json.load(open(os.path.join(DATA, "idiom_clean.json"),
                                                encoding="utf-8"))]
    print(f"  词库 {len(idioms)} 条")

    # 归一化：log(1+count) / log(1+该来源最大值)
    th_max = math.log(1 + max(th.values())) if th else 1.0
    su_max = math.log(1 + max(su.values())) if su else 1.0

    rows, hit_th, hit_su, hit_any = {}, 0, 0, 0
    levels = {}
    for w in idioms:
        t, s = th.get(w, 0), su.get(w, 0)
        if t:
            hit_th += 1
        if s:
            hit_su += 1
        if t or s:
            hit_any += 1
        score = W_THUOCL * math.log(1 + t) / th_max + W_SUBTLEX * math.log(1 + s) / su_max
        rows[w] = {"t": t, "s": s, "f": round(score, 6), "l": level_of(t, s)}
        levels[w] = level_of(t, s)

    os.makedirs(DATA, exist_ok=True)
    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    kb = os.path.getsize(OUT) / 1024
    print(f"命中 THUOCL {hit_th} / SUBTLEX {hit_su} / 任一 {hit_any} "
          f"({hit_any/len(idioms)*100:.1f}%)")
    print(f"输出 {OUT} ({kb:.0f} KB)")

    # 只用这两份词表能给出的「粗分级」，仅供参考；
    # 正式的分级是 merge_freq.py 叠上 CCL 实测与五级表之后的结果。
    common = [w for w in idioms if levels[w] >= COMMON_LEVEL]
    dist = {}
    for w in idioms:
        dist[levels[w]] = dist.get(levels[w], 0) + 1
    json.dump({"level": COMMON_LEVEL, "words": common},
              open(OUT_COMMON, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"（仅这两份词表的粗分级）level>={COMMON_LEVEL}: {len(common)} 条 "
          f"({len(common)/len(idioms)*100:.1f}%) → {OUT_COMMON} "
          f"({os.path.getsize(OUT_COMMON)/1024:.0f} KB)")
    print("（仅这两份词表的粗分级）分布:", " ".join(f"{k}:{dist.get(k, 0)}" for k in range(9, -1, -1)))
    print("下一步：python build/merge_freq.py  ← 叠上 CCL 实测与五级表，产出 data/idiom_freq.json")


if __name__ == "__main__":
    main()
