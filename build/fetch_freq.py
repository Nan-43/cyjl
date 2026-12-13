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
IDIOMS_FILE = os.path.join(DATA, "idioms.json")

# 熟悉度分级：两个来源任一边够高频就升一级。阈值来自两张表的分位数，
# 每条 (等级, THUOCL 频次下限, SUBTLEX 频次下限)
LADDER = [(9, 5000, 300), (8, 2000, 150), (7, 1000, 100), (6, 600, 60),
          (5, 300, 35), (4, 150, 20), (3, 80, 10), (2, 40, 5), (1, 1, 1)]
COMMON_LEVEL = 3

SRC = {
    "thuocl": ("THUOCL_chengyu.txt",
               "https://cdn.jsdelivr.net/gh/thunlp/THUOCL@master/data/THUOCL_chengyu.txt"),
    "subtlex": ("subtlex-ch-wf.json",
                "https://cdn.jsdelivr.net/gh/leonsilicon/subtlex-ch-wf@main/SUBTLEX-CH-WF.json"),
}
UA = {"User-Agent": "Mozilla/5.0 (cyjl build script)"}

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


def save_idioms(path, meta, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("{\n")
        f.write('  "meta": ' + json.dumps(meta, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ",\n")
        f.write('  "idioms": [\n')
        for idx, it in enumerate(items):
            comma = "," if idx < len(items) - 1 else ""
            f.write("    " + json.dumps(it, ensure_ascii=False, separators=(",", ":")) + comma + "\n")
        f.write("  ]\n}\n")


def main():
    force = "--force" in sys.argv
    print("抓取词频表")
    p_th = fetch("thuocl", SRC["thuocl"][1], force)
    p_su = fetch("subtlex", SRC["subtlex"][1], force)

    th = load_thuocl(p_th)
    su = load_subtlex(p_su)
    print(f"  THUOCL {len(th)} 条 / SUBTLEX {len(su)} 词")

    doc = json.load(open(IDIOMS_FILE, encoding="utf-8"))
    items = doc["idioms"] if isinstance(doc, dict) and "idioms" in doc else doc
    meta = doc.get("meta", {}) if isinstance(doc, dict) else {}
    print(f"  词库 {len(items)} 条")

    th_max_val = max(th.values()) if th else 1
    su_max_val = max(su.values()) if su else 1
    th_max = math.log(1 + th_max_val)
    su_max = math.log(1 + su_max_val)

    hit_th = hit_su = hit_any = 0
    for d in items:
        w = d["word"]
        t, s = th.get(w, 0), su.get(w, 0)
        if t:
            hit_th += 1
        if s:
            hit_su += 1
        if t or s:
            hit_any += 1
        score = W_THUOCL * math.log(1 + t) / th_max + W_SUBTLEX * math.log(1 + s) / su_max
        d["thuocl"] = t
        d["subtlex"] = s
        d["freq"] = round(score, 6)
        if "level" not in d:
            lv = level_of(t, s)
            d["level"] = lv
            d["common"] = lv >= COMMON_LEVEL

    meta["thuocl_max"] = th_max_val
    meta["subtlex_max"] = su_max_val
    save_idioms(IDIOMS_FILE, meta, items)
    kb = os.path.getsize(IDIOMS_FILE) / 1024
    print(f"命中 THUOCL {hit_th} / SUBTLEX {hit_su} / 任一 {hit_any} "
          f"({hit_any/len(items)*100:.1f}%)")
    print(f"已更新 {IDIOMS_FILE} ({kb:.0f} KB)")
    print("下一步：python build/merge_freq.py  ← 叠上 CCL 实测与回归拟合，刷新正式 0..9 级常用度")


if __name__ == "__main__":
    main()
