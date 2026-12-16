# -*- coding: utf-8 -*-
"""把 30 870 条成语压成内嵌数据，拼成单文件 dist/index.html。"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
TPL = os.path.join(ROOT, "src", "template.html")
DIST = os.path.join(ROOT, "dist")

ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def enc(code):
    return ALPHA[(code >> 6) & 63] + ALPHA[code & 63]


rows = list(csv.DictReader(open(os.path.join(OUT, "idioms_coded.csv"), encoding="utf-8-sig")))
syl_rows = sorted(csv.DictReader(open(os.path.join(OUT, "syllables.csv"), encoding="utf-8-sig")),
                  key=lambda x: int(x["id"]))
syls = [s["syllable"] for s in syl_rows]

words, a, b, lv = [], [], [], []
for r in rows:
    words.append(r["word"])
    a.append(enc(int(r["first_code"])))
    b.append(enc(int(r["last_code"])))
    # 熟悉度 0..9，一位字符就够（0 = 两张词频表都没查到）
    lv.append(ALPHA[int(r.get("level") or 0)])

data = {
    "s": syls,
    "w": "\u0001".join(words),
    "a": "".join(a),
    "b": "".join(b),
    "l": "".join(lv),
}
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

tpl = open(TPL, encoding="utf-8").read()
html = tpl.replace("__DATA__", blob).replace("__COUNT__", f"{len(words):,}".replace(",", " "))

os.makedirs(DIST, exist_ok=True)
path = os.path.join(DIST, "index.html")
open(path, "w", encoding="utf-8").write(html)

kb = os.path.getsize(path) / 1024
print(f"成语 {len(words)} 条 | 音节 {len(syls)} 个")
print(f"数据 {len(blob)/1024:.0f} KB | 单文件 {kb:.0f} KB")
print("输出", path)

admin_tpl = os.path.join(ROOT, "src", "admin.html")
if os.path.exists(admin_tpl):
    apage = open(admin_tpl, encoding="utf-8").read()
    ahtml = apage.replace("__DATA__", blob).replace("__COUNT__", f"{len(words):,}".replace(",", " "))
    apath = os.path.join(DIST, "admin.html")
    open(apath, "w", encoding="utf-8").write(ahtml)
    print(f"查询页 {os.path.getsize(apath)/1024:.0f} KB -> {apath}")
