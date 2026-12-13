# -*- coding: utf-8 -*-
"""从北大 CCL 语料库（corpus.pku.edu.cn）取成语的语料频次。

为什么要抽样而不是全查：
  /api/ccl_simple/query 每次返回 50 条命中全文（约 450 KB），我们只要其中的
  total_results 一个数。全库 30 870 条要下 14 GB，既慢又对公共学术服务不礼貌。
  所以只查两类：① 五级分级表里的 696 条（金标准）；② 按 THUOCL 等级分层抽的样本，
  用来把「THUOCL/SUBTLEX 阈值」标定到「CCL 真实频次」上。

用法：
    python build/fetch_ccl.py            # 断点续跑，已查过的跳过
    python build/fetch_ccl.py --sample 800
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = os.path.join(ROOT, "temp")
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(TEMP, "ccl_counts.json")
IDIOMS_FILE = os.path.join(DATA, "idioms.json")

API = "https://corpus.pku.edu.cn/api/ccl_simple/query"
UA = "Mozilla/5.0 (cyjl build script; academic use, low rate)"
DELAY = 0.25         # 串行；并发会被 429 拦掉，慢一点反而稳
PAUSE_FILE = os.path.join(TEMP, "ccl_pause")   # 存在就说明服务端在限流，等它消失


def load_cache():
    if os.path.exists(CACHE):
        return json.load(open(CACHE, encoding="utf-8"))
    return {}


def save_cache(c):
    os.makedirs(TEMP, exist_ok=True)
    json.dump(c, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)


def save_idioms(path, meta, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("{\n")
        f.write('  "meta": ' + json.dumps(meta, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ",\n")
        f.write('  "idioms": [\n')
        for idx, it in enumerate(items):
            comma = "," if idx < len(items) - 1 else ""
            f.write("    " + json.dumps(it, ensure_ascii=False, separators=(",", ":")) + comma + "\n")
        f.write("  ]\n}\n")


def log(msg):
    print(msg, flush=True)


def query(word, tries=6):
    """返回 (total_results, 状态)。状态: 'ok' / '429' / 'err'

    429 时退避时间逐次翻倍（3→6→12→24→48 秒），超过上限就放弃这一条。
    整轮失败不是致命错误：缓存是断点续跑的，下次接着查。
    """
    body = json.dumps({"query": word, "page": 1, "corpus": "xiandai",
                       "highlight": False}).encode()
    for k in range(tries):
        req = urllib.request.Request(API, data=body, headers={
            "Content-Type": "application/json", "User-Agent": UA})
        try:
            raw = urllib.request.urlopen(req, timeout=120).read()
            j = json.loads(raw)
            return int(j.get("total_results") or 0), "ok"
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 3 * (2 ** k)
                log(f"    429，等 {wait}s 重试")
                time.sleep(wait)
                continue
            log(f"    HTTP {e.code}，跳过")
            return None, "err"
        except Exception as e:
            log(f"    {type(e).__name__}，等 5s 重试")
            time.sleep(5)
    return None, "429"


def main():
    sample = 800
    if "--sample" in sys.argv:
        sample = int(sys.argv[sys.argv.index("--sample") + 1])
    limit = 0
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])

    doc = json.load(open(IDIOMS_FILE, encoding="utf-8"))
    items = doc["idioms"] if isinstance(doc, dict) and "idioms" in doc else doc
    meta = doc.get("meta", {}) if isinstance(doc, dict) else {}
    idioms = [d["word"] for d in items]
    known = set(idioms)
    lv_of = {d["word"]: int(d.get("level", 0) or 0) for d in items}

    # ① 五级分级表里的成语
    gold = []
    gp = os.path.join(TEMP, "grade_words.json")
    if os.path.exists(gp):
        gold = [w for w in json.load(open(gp, encoding="utf-8")) if w in known]

    # ② 按现有等级分层抽样（等级 0..9 各抽等量，保证每档都有代表）
    random.seed(20261129)
    buckets = {}
    gold_set = set(gold)
    for w in idioms:
        if w in gold_set:
            continue
        buckets.setdefault(lv_of[w], []).append(w)
    picked = []
    per = max(1, sample // max(1, len(buckets)))
    for lv in sorted(buckets):
        pool = buckets[lv]
        picked.extend(random.sample(pool, min(per, len(pool))))

    todo = [w for w in dict.fromkeys(gold + picked)]
    cache = {d["word"]: int(d["ccl"]) for d in items if d.get("ccl", -1) >= 0}
    cache.update(load_cache())
    need = [w for w in todo if w not in cache]
    if limit:
        need = need[:limit]
    log(f"分级表 {len(gold)} 条 + 分层样本 {len(picked)} 条 → 去重 {len(todo)} 条")
    log(f"已缓存 {len(todo) - len(need)} 条，本次要查 {len(need)} 条")

    t0 = time.time()
    done = 0
    fails = 0
    for w in need:
        n, st = query(w)
        if st == "ok":
            cache[w] = n
            done += 1
            fails = 0
        else:
            fails += 1
            log(f"  跳过 {w}: {st}")
            if fails >= 5:                 # 连续失败 = 服务端在限流，先歇一会儿
                log(f"  连续 {fails} 次失败，休息 120s")
                save_cache(cache)
                time.sleep(120)
                fails = 0
        if done % 50 == 0 and done:
            save_cache(cache)
            el = time.time() - t0
            log(f"  {done}/{len(need)}  {el:.0f}s  {done/max(el,1)*60:.0f} 条/分")
        time.sleep(DELAY)
    save_cache(cache)
    log(f"完成 {done} 条，用时 {time.time()-t0:.0f}s，缓存共 {len(cache)} 条")

    ccl_sampled = 0
    for d in items:
        if d["word"] in cache:
            d["ccl"] = int(cache[d["word"]])
        if d.get("ccl", -1) >= 0:
            ccl_sampled += 1
    meta["ccl_sampled"] = ccl_sampled
    save_idioms(IDIOMS_FILE, meta, items)
    log(f"已更新 {IDIOMS_FILE}: CCL 实测 {ccl_sampled} 条 ({os.path.getsize(IDIOMS_FILE)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
