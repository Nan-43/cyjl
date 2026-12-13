# -*- coding: utf-8 -*-
"""
把成语的首字、末字编码成 (音节编号, 声调) 坐标，并统计 首音节 → 尾音节 的转移概率。

编码约定
    音节表：去声调后的 397 个音节按字母序编号 0..396
    声调：1 阴平 / 2 阳平 / 3 上声 / 4 去声 / 5 轻声（无声调标记）
    坐标：(syl_id, tone)
    打包：code = syl_id * 8 + tone      # 12 bit，0..3175，适合当 Map 的键
    双键：base = syl_id（谐音匹配用）   full = code（严格匹配/打标签用）
"""
import csv
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CLEAN = os.path.join(ROOT, "data", "idiom_clean.json")
SRC = _CLEAN if os.path.exists(_CLEAN) else os.path.join(ROOT, "data", "idiom.json")
OUT = os.path.join(ROOT, "out")
FREQ = os.path.join(ROOT, "data", "idiom_freq.json")
os.makedirs(OUT, exist_ok=True)
print("数据源:", os.path.basename(SRC))

# 词频表（build/fetch_freq.py 生成）：{成语: {t: THUOCL 频次, s: SUBTLEX 频次, f: 融合分, l: 熟悉度 0..9}}
FREQ_TAB = {}
if os.path.exists(FREQ):
    FREQ_TAB = json.load(open(FREQ, encoding="utf-8"))
    print("词频表:", len(FREQ_TAB), "条")
else:
    print("词频表: 缺失（先跑 build/fetch_freq.py），按 0 处理")

TONE_MARK = {0x0304: 1, 0x0301: 2, 0x030C: 3, 0x0300: 4}
TONE_NAME = {1: "阴平", 2: "阳平", 3: "上声", 4: "去声", 5: "轻声"}
# 字典数据里混入的“长得像字母”的符号：ɡ(U+0261)、ɑ(U+0251)、ŋ(U+014B)、ı(U+0131)
CONFUSABLE = {"ɡ": "g", "ɑ": "a", "ŋ": "ng", "ı": "i", "ⅰ": "i", "ſ": "s"}


def parse_syllable(tok):
    """'ā' -> ('a', 1)；'diu1' -> ('diu', 1)；'lüè' -> ('lve', 4)"""
    tok = tok.strip()
    for k, v in CONFUSABLE.items():
        tok = tok.replace(k, v)
    tone = 5
    m = re.search(r"([1-5])$", tok)
    if m:
        tone = int(m.group(1))
        tok = tok[:-1]
    out = []
    for ch in unicodedata.normalize("NFD", tok):
        code = ord(ch)
        if 0x0300 <= code <= 0x036F:
            if code == 0x0308:
                # ü 的变音符：把前面的 u 改成 v（lǚ -> lv），而不是再追加一个 v
                if out and out[-1] == "u":
                    out[-1] = "v"
                else:
                    out.append("v")
                continue
            t = TONE_MARK.get(code, None)
            if t:
                tone = t
            continue
        out.append(ch)
    base = "".join(out).lower().replace("ü", "v").replace("u:", "v")
    # 拼音正字法：j/q/x/y 后面的 ü 一律写成 u（jǜ 是 jù 的笔误，xǘ 是 xú，yǘ 是 yú），
    # 只有 n/l 后面才真的保留 ü（nǚ、lǜ）
    if base[:1] in ("j", "q", "x", "y"):
        base = base.replace("v", "u")
    return base, tone


def split_pinyin(raw):
    """按空白和标点切分，返回音节列表"""
    cleaned = re.sub(r"[，、；;。．\.,\s]+", " ", raw.strip())
    return [t for t in cleaned.split(" ") if t]


def clean_word(w):
    return re.sub(r"[^\u4e00-\u9fff]", "", w)


rows, issues = [], []
for idx, d in enumerate(json.load(open(SRC, encoding="utf-8"))):
    raw_word = d.get("word", "")
    raw_py = d.get("pinyin", "")
    word = clean_word(raw_word)
    toks = split_pinyin(raw_py)
    punct = raw_word != word

    parsed = [parse_syllable(t) for t in toks]
    bad_syl = [p for p in parsed if not re.fullmatch(r"[a-z]+", p[0])]

    fatal = []
    if len(word) < 2:
        fatal.append("字数过短")
    if len(toks) != len(word):
        fatal.append("音节数与字数不符")
    if bad_syl:
        fatal.append("音节含非法字符")

    if fatal:
        issues.append({
            "idx": idx, "word": raw_word, "word_clean": word, "pinyin": raw_py,
            "n_char": len(word), "n_syl": len(toks), "why": "、".join(fatal),
        })
        continue

    fb, ft = parsed[0]
    lb, lt = parsed[-1]
    # 词频表里同一个成语可能同时有「带标点」与「不带标点」两条记录
    # （如「挂羊头，卖狗肉」与「挂羊头卖狗肉」），取等级高的那条，别让标点版把常用度丢了。
    fq = FREQ_TAB.get(raw_word) or {}
    fq2 = FREQ_TAB.get(word) or {}
    if fq2.get("l", 0) > fq.get("l", 0):
        fq = fq2
    rows.append({
        "idx": idx, "word": word, "n_char": len(word), "punct": int(punct),
        "first_char": word[0], "first_syl": fb, "first_tone": ft,
        "last_char": word[-1], "last_syl": lb, "last_tone": lt,
        "freq": fq.get("f", 0.0), "level": fq.get("l", 0),
    })

# 音节表
syls = sorted({r["first_syl"] for r in rows} | {r["last_syl"] for r in rows})
sid = {s: i for i, s in enumerate(syls)}
for r in rows:
    r["first_id"] = sid[r["first_syl"]]
    r["last_id"] = sid[r["last_syl"]]
    r["first_code"] = r["first_id"] * 8 + r["first_tone"]
    r["last_code"] = r["last_id"] * 8 + r["last_tone"]

head_n = Counter(r["first_id"] for r in rows)
tail_n = Counter(r["last_id"] for r in rows)

# 转移：P(尾音节 | 首音节)，只统计 base（谐音层面）
trans = defaultdict(Counter)
for r in rows:
    trans[r["first_id"]][r["last_id"]] += 1

# ---------- 输出 ----------
with open(os.path.join(OUT, "idioms_coded.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["idx", "word", "n_char", "punct", "first_char", "first_syl", "first_tone",
                "first_code", "last_char", "last_syl", "last_tone", "last_code",
                "freq", "level"])
    for r in rows:
        w.writerow([r["idx"], r["word"], r["n_char"], r["punct"], r["first_char"],
                    r["first_syl"], r["first_tone"], r["first_code"],
                    r["last_char"], r["last_syl"], r["last_tone"], r["last_code"],
                    r["freq"], r["level"]])

with open(os.path.join(OUT, "syllables.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "syllable", "as_head", "as_tail", "verdict"])
    for s in syls:
        i = sid[s]
        verdict = "可疑" if (head_n[i] + tail_n[i]) <= 2 else ""
        w.writerow([i, s, head_n[i], tail_n[i], verdict])

with open(os.path.join(OUT, "transitions.json"), "w", encoding="utf-8") as f:
    json.dump({
        "syllables": syls,
        "head_count": {syls[k]: v for k, v in sorted(head_n.items())},
        "tail_count": {syls[k]: v for k, v in sorted(tail_n.items())},
        "transitions": {syls[h]: {syls[t]: c for t, c in v.items()} for h, v in trans.items()},
    }, f, ensure_ascii=False)

json.dump(issues, open(os.path.join(OUT, "issues.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---------- 统计 ----------
total = len(rows) + len(issues)
print(f"原始 {total} 条 → 可用 {len(rows)} 条，待修 {len(issues)} 条")
print("问题类型:", Counter(i["why"] for i in issues).most_common())
print("音节数:", len(syls))
print("声调分布(首字):", Counter(r["first_tone"] for r in rows).most_common())
print("可信音节(出现>2):", sum(1 for s in syls if head_n[sid[s]] + tail_n[sid[s]] > 2))
top = sorted(head_n.items(), key=lambda x: -x[1])[:8]
print("首音节出度 top8:", [(syls[k], v) for k, v in top])
low = sorted(((k, v) for k, v in head_n.items()), key=lambda x: x[1])[:8]
print("首音节出度 bottom8:", [(syls[k], v) for k, v in low])
prob = [len(v) / head_n[h] for h, v in trans.items()]
print("每个首音节的转移分支数 平均:", round(sum(len(v) for v in trans.values()) / len(trans), 1))
