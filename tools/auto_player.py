#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
成语接龙 · 独立自动化测试程序（CLI + 可导入核心引擎）

特点：
1. 完全独立于网页本身，不修改网页代码；直接读取网页 DOM 上的机器人回应并自动填入提交；
2. 支持导入自定义词库（.txt / .csv / .json 或纯文本），自动筛选所有未用过且符合接龙音节/声调要求的成语；
   当同时有多个词满足条件时，在所有候选词中等概率随机选出一个；
3. 基于 MutationObserver 事件唤醒 + 单次 DOM 快照读写，纯反应时间通常在 20~80ms（严格 < 0.5 秒），
   同时支持自由配置每次作答间隔（固定间隔或区间随机间隔）。
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import html as html_lib
import json
import os
import random
import re
import shutil
import statistics
import sys
import threading
import time
import unicodedata
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

try:
    from pypinyin import Style as _PypinyinStyle, pinyin as _pypinyin
except Exception:
    _PypinyinStyle = None
    _pypinyin = None


# -------------------- 拼音解析与编码（与 build/encode.py 保持一致） --------------------

ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
TONE_MARK = {0x0304: 1, 0x0301: 2, 0x030C: 3, 0x0300: 4}
CONFUSABLE = {"ɡ": "g", "ɑ": "a", "ŋ": "ng", "ı": "i", "ⅰ": "i", "ſ": "s"}
TONE_GLYPHS = {"a": "āáǎà", "o": "ōóǒò", "e": "ēéěè", "i": "īíǐì", "u": "ūúǔù", "ü": "ǖǘǚǜ"}

_DEFAULT_URL = "https://cyjl-b8h.pages.dev/"
_ROOT_DIR = Path(__file__).resolve().parent.parent


def clean_word(w: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", str(w or ""))


def parse_syllable(tok: str) -> Tuple[str, int]:
    """'ā' -> ('a', 1)；'diu1' -> ('diu', 1)；'lüè' -> ('lve', 4)；'de' -> ('de', 5)"""
    tok = str(tok or "").strip()
    for k, v in CONFUSABLE.items():
        tok = tok.replace(k, v)
    tone = 5
    m = re.search(r"([1-5])$", tok)
    if m:
        tone = int(m.group(1))
        tok = tok[:-1]
    out: List[str] = []
    for ch in unicodedata.normalize("NFD", tok):
        code = ord(ch)
        if 0x0300 <= code <= 0x036F:
            if code == 0x0308:
                if out and out[-1] == "u":
                    out[-1] = "v"
                else:
                    out.append("v")
                continue
            t = TONE_MARK.get(code)
            if t:
                tone = t
            continue
        out.append(ch)
    base = "".join(out).lower().replace("ü", "v").replace("u:", "v")
    if base[:1] in ("j", "q", "x", "y"):
        base = base.replace("v", "u")
    return base, tone


def split_pinyin(raw: str) -> List[str]:
    cleaned = re.sub(r"[，、；;。．\.,\s]+", " ", str(raw or "").strip())
    return [t for t in cleaned.split(" ") if t]


def format_pinyin(syl: str, tone: int) -> str:
    s = str(syl or "").replace("v", "ü")
    if tone < 1 or tone > 4:
        return s
    idx, vowel = -1, ""
    if "iu" in s:
        idx, vowel = s.index("iu") + 1, "u"
    elif "ui" in s:
        idx, vowel = s.index("ui") + 1, "i"
    else:
        for v in ("a", "o", "e", "ü", "i", "u"):
            p = s.find(v)
            if p >= 0:
                idx, vowel = p, v
                break
    if idx < 0:
        return f"{s}{tone}"
    return s[:idx] + TONE_GLYPHS[vowel][tone - 1] + s[idx + 1:]


# -------------------- 参考词典（用于解析纯汉字词表的准确多音字读音） --------------------

@dataclasses.dataclass(frozen=True)
class ReadingInfo:
    first_syl: str
    first_tone: int
    last_syl: str
    last_tone: int
    level: int = 0


class ReferenceDict:
    """将成语文本映射到与网页完全一致的首尾音节与声调。"""

    def __init__(self, entries: Optional[Dict[str, ReadingInfo]] = None, source: str = "empty") -> None:
        self.entries: Dict[str, ReadingInfo] = entries or {}
        self.source = source

    def lookup(self, word: str) -> Optional[ReadingInfo]:
        w = clean_word(word)
        return self.entries.get(w)

    @classmethod
    def from_idioms_json(cls, path: Path) -> "ReferenceDict":
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        items = doc["idioms"] if isinstance(doc, dict) and "idioms" in doc else doc
        entries: Dict[str, ReadingInfo] = {}
        for d in items:
            raw_w = d.get("word", "")
            w = clean_word(raw_w)
            toks = split_pinyin(d.get("pinyin", ""))
            if len(w) < 2 or len(toks) != len(w):
                continue
            parsed = [parse_syllable(t) for t in toks]
            if any(not re.fullmatch(r"[a-z]+", p[0]) for p in parsed):
                continue
            lv = int(d.get("level", 0) or 0)
            info = ReadingInfo(parsed[0][0], parsed[0][1], parsed[-1][0], parsed[-1][1], lv)
            prev = entries.get(w)
            if prev is None or (raw_w == w and prev.level <= lv) or lv > prev.level:
                entries[w] = info
        return cls(entries, source=str(path))

    @classmethod
    def from_coded_csv(cls, path: Path) -> "ReferenceDict":
        entries: Dict[str, ReadingInfo] = {}
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                w = clean_word(r.get("word", ""))
                fs = (r.get("first_syl") or "").strip().lower()
                ls = (r.get("last_syl") or "").strip().lower()
                if len(w) < 2 or not fs or not ls:
                    continue
                ft = int(r.get("first_tone") or 5)
                lt = int(r.get("last_tone") or 5)
                lv = int(r.get("level") or 0)
                prev = entries.get(w)
                if prev is None or lv > prev.level:
                    entries[w] = ReadingInfo(fs, ft, ls, lt, lv)
        return cls(entries, source=str(path))

    @classmethod
    def from_bundle_json(cls, bundle_text: str, source: str = "webpage-bundle") -> "ReferenceDict":
        b = json.loads(bundle_text)
        syls = b["s"]
        words = b["w"].split("\u0001")
        a, b_str, l_str = b["a"], b["b"], b.get("l", "")
        alpha_map = {ch: idx for idx, ch in enumerate(ALPHA)}
        entries: Dict[str, ReadingInfo] = {}
        for i, raw_w in enumerate(words):
            p = i * 2
            s_code = alpha_map[a[p]] * 64 + alpha_map[a[p + 1]]
            e_code = alpha_map[b_str[p]] * 64 + alpha_map[b_str[p + 1]]
            lv = alpha_map[l_str[i]] if i < len(l_str) else 0
            w = clean_word(raw_w)
            if len(w) < 2:
                continue
            info = ReadingInfo(syls[s_code >> 3], s_code & 7, syls[e_code >> 3], e_code & 7, lv)
            prev = entries.get(w)
            if prev is None or raw_w == w:
                entries[w] = info
        return cls(entries, source=source)

    @classmethod
    def from_html_file(cls, path: Path) -> "ReferenceDict":
        txt = Path(path).read_text(encoding="utf-8")
        m = re.search(r'<script\s+id="bundle"\s+type="application/json">([\s\S]*?)</script>', txt)
        if not m:
            raise ValueError(f"HTML 文件中未找到词库数据块 (#bundle): {path}")
        return cls.from_bundle_json(html_lib.unescape(m.group(1)), source=str(path))

    @classmethod
    def from_path(cls, path: Path) -> "ReferenceDict":
        p = Path(path)
        suf = p.suffix.lower()
        if suf == ".json":
            return cls.from_idioms_json(p)
        if suf == ".csv":
            return cls.from_coded_csv(p)
        if suf in (".html", ".htm"):
            return cls.from_html_file(p)
        raise ValueError(f"不支持的参考词典格式: {p}")

    @classmethod
    def auto_discover(cls, explicit_path: Optional[str | Path] = None) -> Optional["ReferenceDict"]:
        if explicit_path:
            return cls.from_path(Path(explicit_path))
        candidates = [
            _ROOT_DIR / "data" / "idioms.json",
            _ROOT_DIR / "out" / "idioms_coded.csv",
            _ROOT_DIR / "dist" / "index.html",
            Path.cwd() / "data" / "idioms.json",
            Path.cwd() / "dist" / "index.html",
        ]
        for cand in candidates:
            if cand.exists():
                try:
                    return cls.from_path(cand)
                except Exception:
                    continue
        return None


# -------------------- 词库导入与随机匹配 --------------------

@dataclasses.dataclass(frozen=True)
class VocabEntry:
    word: str
    first_syl: str
    first_tone: int
    last_syl: str
    last_tone: int
    level: int = 0
    raw: str = ""


@dataclasses.dataclass
class VocabStats:
    total_raw: int = 0
    loaded: int = 0
    duplicates: int = 0
    unresolved: int = 0
    covered_syls: int = 0


def _infer_with_pypinyin(word: str) -> Optional[ReadingInfo]:
    if not _pypinyin or not _PypinyinStyle:
        return None
    try:
        res = _pypinyin(word, style=_PypinyinStyle.TONE3, neutral_tone_with_five=True)
    except Exception:
        return None
    if len(res) != len(word):
        return None
    fs, ft = parse_syllable(res[0][0])
    ls, lt = parse_syllable(res[-1][0])
    if not re.fullmatch(r"[a-z]+", fs) or not re.fullmatch(r"[a-z]+", ls):
        return None
    return ReadingInfo(fs, ft, ls, lt, 0)


def _reading_from_pinyin_str(word: str, py_text: str) -> Optional[ReadingInfo]:
    toks = split_pinyin(py_text)
    if not toks:
        return None
    parsed = [parse_syllable(t) for t in toks]
    if any(not re.fullmatch(r"[a-z]+", p[0]) for p in parsed):
        return None
    if len(parsed) == len(word):
        return ReadingInfo(parsed[0][0], parsed[0][1], parsed[-1][0], parsed[-1][1], 0)
    if len(parsed) == 2:
        return ReadingInfo(parsed[0][0], parsed[0][1], parsed[1][0], parsed[1][1], 0)
    if len(parsed) == 1:
        return ReadingInfo(parsed[0][0], parsed[0][1], "unk", 5, 0)
    return None


class VocabMatcher:
    """导入个人/自定义词库，按首音节+声调高效匹配并随机抽取。"""

    def __init__(
        self,
        raw_items: Sequence[Tuple[str, Optional[ReadingInfo]]],
        ref_dict: Optional[ReferenceDict] = None,
        seed: Optional[int] = None,
        use_pypinyin_fallback: bool = True,
    ) -> None:
        self.rng = random.Random(seed)
        self.use_pypinyin_fallback = use_pypinyin_fallback
        self._dedup_items: List[Tuple[str, Optional[ReadingInfo]]] = []
        seen: Set[str] = set()
        self.duplicates = 0
        self.total_raw = len(raw_items)
        for word_raw, explicit in raw_items:
            w = clean_word(word_raw)
            if len(w) < 2:
                continue
            if w in seen:
                self.duplicates += 1
                continue
            seen.add(w)
            self._dedup_items.append((w, explicit))

        self.entries: List[VocabEntry] = []
        self.pending_words: List[str] = []
        self.by_syl: Dict[str, List[VocabEntry]] = {}
        self.by_syl_tone: Dict[Tuple[str, int], List[VocabEntry]] = {}
        self.stats = VocabStats(total_raw=self.total_raw, duplicates=self.duplicates)

        if ref_dict is not None:
            self.resolve(ref_dict)
        else:
            # 即使暂时没有参考词典，带显式拼音的条目也能先行入库
            self.resolve(ReferenceDict({}, source="none"))

    def resolve(self, ref_dict: ReferenceDict) -> VocabStats:
        entries: List[VocabEntry] = []
        pending: List[str] = []
        by_syl: Dict[str, List[VocabEntry]] = {}
        by_syl_tone: Dict[Tuple[str, int], List[VocabEntry]] = {}

        for w, explicit in self._dedup_items:
            info = explicit
            ref_info = ref_dict.lookup(w)
            if info is None:
                info = ref_info
            elif info.last_syl == "unk":
                if ref_info is not None:
                    info = ReadingInfo(info.first_syl, info.first_tone, ref_info.last_syl, ref_info.last_tone, ref_info.level)
                else:
                    info = ReadingInfo(info.first_syl, info.first_tone, info.first_syl, info.first_tone, 0)
            elif ref_info is not None and info.level == 0:
                info = ReadingInfo(info.first_syl, info.first_tone, info.last_syl, info.last_tone, ref_info.level)

            if info is None and self.use_pypinyin_fallback:
                info = _infer_with_pypinyin(w)

            if info is None:
                pending.append(w)
                continue

            entry = VocabEntry(
                word=w,
                first_syl=info.first_syl,
                first_tone=info.first_tone,
                last_syl=info.last_syl,
                last_tone=info.last_tone,
                level=info.level,
                raw=w,
            )
            entries.append(entry)
            by_syl.setdefault(entry.first_syl, []).append(entry)
            by_syl_tone.setdefault((entry.first_syl, entry.first_tone), []).append(entry)

        self.entries = entries
        self.pending_words = pending
        self.by_syl = by_syl
        self.by_syl_tone = by_syl_tone
        self.stats = VocabStats(
            total_raw=self.total_raw,
            loaded=len(entries),
            duplicates=self.duplicates,
            unresolved=len(pending),
            covered_syls=len(by_syl),
        )
        return self.stats

    def candidates(
        self,
        req_syl: str,
        req_tone: int,
        allow_tone: bool,
        used_words: Set[str],
        rejected_words: Optional[Set[str]] = None,
    ) -> List[VocabEntry]:
        rej = rejected_words or set()
        if allow_tone or req_tone in (0, 5):
            pool = self.by_syl.get(req_syl, ())
        else:
            pool = self.by_syl_tone.get((req_syl, req_tone), ())
        return [e for e in pool if e.word not in used_words and e.word not in rej]

    def pick_next(
        self,
        req_syl: str,
        req_tone: int,
        allow_tone: bool,
        used_words: Set[str],
        rejected_words: Optional[Set[str]] = None,
    ) -> Tuple[Optional[VocabEntry], int]:
        cands = self.candidates(req_syl, req_tone, allow_tone, used_words, rejected_words)
        if not cands:
            return None, 0
        return self.rng.choice(cands), len(cands)

    def pick_opening(
        self,
        used_words: Set[str],
        rejected_words: Optional[Set[str]] = None,
    ) -> Tuple[Optional[VocabEntry], int]:
        rej = rejected_words or set()
        cands = [e for e in self.entries if e.word not in used_words and e.word not in rej]
        if not cands:
            return None, 0
        return self.rng.choice(cands), len(cands)

    @classmethod
    def from_raw_items(
        cls,
        raw_items: Sequence[Tuple[str, Optional[ReadingInfo]]],
        ref_dict: Optional[ReferenceDict] = None,
        seed: Optional[int] = None,
    ) -> "VocabMatcher":
        if ref_dict is None:
            ref_dict = ReferenceDict.auto_discover()
        return cls(raw_items, ref_dict=ref_dict, seed=seed)

    @classmethod
    def from_text(
        cls,
        text: str,
        ref_dict: Optional[ReferenceDict] = None,
        seed: Optional[int] = None,
    ) -> "VocabMatcher":
        raw_items: List[Tuple[str, Optional[ReadingInfo]]] = []
        for line in str(text or "").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("//"):
                continue
            # 1) Tab / 竖线 / 逗号分隔
            if any(sep in s for sep in ("\t", "|", ",", "，")):
                parts = [p.strip() for p in re.split(r"[\t|,，]+", s) if p.strip()]
                if len(parts) >= 2:
                    w0 = clean_word(parts[0])
                    p1 = parts[1]
                    if len(w0) >= 2 and re.search(r"[a-zA-Z]", p1) and not re.search(r"[\u4e00-\u9fff]", p1):
                        raw_items.append((w0, _reading_from_pinyin_str(w0, p1)))
                        continue
                for part in parts:
                    w = clean_word(part)
                    if len(w) >= 2:
                        raw_items.append((w, None))
                continue
            # 2) 空白分隔：「成语 yī xīn ...」或「成语1 成语2」
            toks = s.split()
            if len(toks) >= 2:
                w0 = clean_word(toks[0])
                rest = " ".join(toks[1:])
                if len(w0) >= 2 and re.search(r"[a-zA-Z]", toks[1]) and not re.search(r"[\u4e00-\u9fff]", rest):
                    raw_items.append((w0, _reading_from_pinyin_str(w0, rest)))
                    continue
                for tok in toks:
                    w = clean_word(tok)
                    if len(w) >= 2:
                        raw_items.append((w, None))
                continue
            w = clean_word(s)
            if len(w) >= 2:
                raw_items.append((w, None))
        return cls.from_raw_items(raw_items, ref_dict=ref_dict, seed=seed)

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        ref_dict: Optional[ReferenceDict] = None,
        seed: Optional[int] = None,
    ) -> "VocabMatcher":
        p = Path(path)
        suf = p.suffix.lower()
        if suf == ".json":
            doc = json.loads(p.read_text(encoding="utf-8"))
            items = None
            if isinstance(doc, list):
                items = doc
            elif isinstance(doc, dict):
                for key in ("idioms", "known_idioms", "words", "seen_idioms"):
                    if isinstance(doc.get(key), list):
                        items = doc[key]
                        break
            if items is None:
                raise ValueError(f"无法识别的 JSON 词库结构: {p}")
            raw_items: List[Tuple[str, Optional[ReadingInfo]]] = []
            for it in items:
                if isinstance(it, str):
                    raw_items.append((it, None))
                elif isinstance(it, dict):
                    w = it.get("word") or it.get("idiom") or it.get("成语") or it.get("name") or ""
                    wc = clean_word(w)
                    if len(wc) < 2:
                        continue
                    info: Optional[ReadingInfo] = None
                    if it.get("pinyin") or it.get("拼音"):
                        info = _reading_from_pinyin_str(wc, it.get("pinyin") or it.get("拼音"))
                    elif it.get("startSay") and it.get("endSay"):
                        fs, ft = parse_syllable(it["startSay"])
                        ls, lt = parse_syllable(it["endSay"])
                        if re.fullmatch(r"[a-z]+", fs) and re.fullmatch(r"[a-z]+", ls):
                            info = ReadingInfo(fs, ft, ls, lt, int(it.get("level") or 0))
                    raw_items.append((wc, info))
            return cls.from_raw_items(raw_items, ref_dict=ref_dict, seed=seed)

        if suf == ".csv":
            raw_items = []
            with open(p, encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            if not rows:
                return cls.from_raw_items([], ref_dict=ref_dict, seed=seed)
            header = [c.strip() for c in rows[0]]
            lower_h = [c.lower() for c in header]
            word_col = None
            for cand in ("word", "idiom", "成语", "词条", "name"):
                if cand in lower_h:
                    word_col = lower_h.index(cand)
                    break
            has_header = word_col is not None or any(k in lower_h for k in ("pinyin", "拼音", "first_syl", "startsay"))
            start_idx = 1 if has_header else 0
            if word_col is None:
                word_col = 0
            py_col = next((lower_h.index(k) for k in ("pinyin", "拼音") if k in lower_h), None)
            fs_col = lower_h.index("first_syl") if "first_syl" in lower_h else None
            ft_col = lower_h.index("first_tone") if "first_tone" in lower_h else None
            ls_col = lower_h.index("last_syl") if "last_syl" in lower_h else None
            lt_col = lower_h.index("last_tone") if "last_tone" in lower_h else None
            lv_col = lower_h.index("level") if "level" in lower_h else None

            for row in rows[start_idx:]:
                if not row or word_col >= len(row):
                    continue
                wc = clean_word(row[word_col])
                if len(wc) < 2:
                    continue
                info = None
                if fs_col is not None and ls_col is not None and max(fs_col, ls_col) < len(row):
                    fs = row[fs_col].strip().lower()
                    ls = row[ls_col].strip().lower()
                    if re.fullmatch(r"[a-z]+", fs) and re.fullmatch(r"[a-z]+", ls):
                        ft = int(row[ft_col]) if (ft_col is not None and ft_col < len(row) and row[ft_col]) else 5
                        lt = int(row[lt_col]) if (lt_col is not None and lt_col < len(row) and row[lt_col]) else 5
                        lv = int(row[lv_col]) if (lv_col is not None and lv_col < len(row) and row[lv_col]) else 0
                        info = ReadingInfo(fs, ft, ls, lt, lv)
                elif py_col is not None and py_col < len(row) and row[py_col].strip():
                    info = _reading_from_pinyin_str(wc, row[py_col])
                raw_items.append((wc, info))
            return cls.from_raw_items(raw_items, ref_dict=ref_dict, seed=seed)

        # 默认按 .txt 解析
        return cls.from_text(p.read_text(encoding="utf-8-sig"), ref_dict=ref_dict, seed=seed)


# -------------------- 浏览器自动化与极速响应循环 --------------------

_STATE_JS = r"""
() => {
  const inp = document.getElementById('inp');
  const msgEl = document.getElementById('msg');
  const toneEl = document.getElementById('opt-tone');
  const statusEl = document.getElementById('status');
  const cloudEl = document.getElementById('cloud');
  const whoEl = document.getElementById('who');
  const cntEl = document.getElementById('cnt');
  const segOn = document.querySelector('#seg button.on');
  const rows = document.querySelectorAll('#chain .row');
  const used = [];
  for (let i = 0; i < rows.length; i++) {
    const idm = rows[i].querySelector('.idiom');
    if (idm) used.push(idm.textContent.trim());
  }
  const lastRow = rows.length ? rows[rows.length - 1] : null;
  let lastWho = '';
  let lastWord = '';
  let lastMeta = '';
  if (lastRow) {
    lastWho = lastRow.classList.contains('bot') ? 'bot' : (lastRow.classList.contains('user') ? 'user' : '');
    const idm = lastRow.querySelector('.idiom');
    const metaSpan = lastRow.querySelector('.meta span');
    const metaBox = metaSpan || lastRow.querySelector('.meta');
    if (idm) lastWord = idm.textContent.trim();
    if (metaBox) lastMeta = metaBox.textContent.trim();
  }
  return {
    over: !!(inp && inp.disabled),
    rowsCount: rows.length,
    lastWho,
    lastWord,
    lastMeta,
    allowTone: toneEl ? !!toneEl.checked : true,
    mode: segOn ? (segOn.dataset.mode || '') : '',
    account: whoEl ? whoEl.textContent.trim() : '',
    cloudRounds: cntEl ? parseInt(cntEl.textContent || '0', 10) || 0 : 0,
    cloudText: cloudEl ? cloudEl.textContent.trim() : '',
    used,
    msg: (msgEl && !msgEl.hidden) ? (msgEl.textContent || '').trim() : '',
    status: statusEl ? (statusEl.textContent || '').trim() : ''
  };
}
"""

_WAIT_AFTER_SUBMIT_JS = r"""
(prevRows) => new Promise((resolve) => {
  const check = () => {
    const inp = document.getElementById('inp');
    if (inp && inp.disabled) return { event: 'over' };
    const msgEl = document.getElementById('msg');
    if (msgEl && !msgEl.hidden && (msgEl.textContent || '').trim().length > 0) {
      return { event: 'err', msg: msgEl.textContent.trim() };
    }
    const rows = document.querySelectorAll('#chain .row');
    if (rows.length > prevRows) {
      const last = rows[rows.length - 1];
      if (last && last.classList.contains('bot')) {
        return { event: 'bot', rowsCount: rows.length };
      }
    }
    return null;
  };
  const immediate = check();
  if (immediate) { resolve(immediate); return; }
  let timer = null;
  const obs = new MutationObserver(() => {
    const hit = check();
    if (hit) {
      obs.disconnect();
      clearTimeout(timer);
      resolve(hit);
    }
  });
  const chain = document.getElementById('chain');
  const msgEl = document.getElementById('msg');
  const inp = document.getElementById('inp');
  if (chain) obs.observe(chain, { childList: true });
  if (msgEl) obs.observe(msgEl, { attributes: true, childList: true, characterData: true, subtree: true });
  if (inp) obs.observe(inp, { attributes: true, attributeFilter: ['disabled'] });
  timer = setTimeout(() => {
    obs.disconnect();
    resolve({ event: 'timeout' });
  }, 10000);
})
"""



_FAST_SUBMIT_AND_WAIT_JS = r"""
({ word, prevRows }) => new Promise((resolve) => {
  const inp = document.getElementById('inp');
  const send = document.getElementById('send');
  const msgEl = document.getElementById('msg');
  const chain = document.getElementById('chain');
  const readEnd = (event) => {
    const last = chain ? chain.lastElementChild : null;
    let lastWho = '', lastWord = '', lastMeta = '';
    if (last) {
      lastWho = last.classList.contains('bot') ? 'bot' : (last.classList.contains('user') ? 'user' : '');
      const idm = last.querySelector('.idiom');
      const metaSpan = last.querySelector('.meta span');
      const metaBox = metaSpan || last.querySelector('.meta');
      if (idm) lastWord = idm.textContent.trim();
      if (metaBox) lastMeta = metaBox.textContent.trim();
    }
    return {
      event,
      over: !!(inp && inp.disabled),
      rowsCount: chain ? chain.children.length : 0,
      lastWho,
      lastWord,
      lastMeta,
      msg: (msgEl && !msgEl.hidden) ? (msgEl.textContent || '').trim() : ''
    };
  };
  const check = () => {
    if (inp && inp.disabled) return readEnd('over');
    if (msgEl && !msgEl.hidden && (msgEl.textContent || '').trim().length > 0) {
      return readEnd('err');
    }
    const cnt = chain ? chain.children.length : 0;
    if (cnt > prevRows) {
      const last = chain.lastElementChild;
      if (last && last.classList.contains('bot')) {
        return readEnd('bot');
      }
    }
    return null;
  };
  let done = false;
  let timer = null;
  let obs = null;
  const finish = (res) => {
    if (done) return;
    done = true;
    if (obs) obs.disconnect();
    if (timer) clearTimeout(timer);
    resolve(res);
  };
  obs = new MutationObserver(() => {
    const hit = check();
    if (hit) finish(hit);
  });
  if (chain) obs.observe(chain, { childList: true });
  if (msgEl) obs.observe(msgEl, { attributes: true, childList: true, characterData: true, subtree: true });
  if (inp) obs.observe(inp, { attributes: true, attributeFilter: ['disabled'] });
  timer = setTimeout(() => finish(readEnd('timeout')), 10000);
  if (inp) {
    inp.value = word;
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }
  if (send) send.click();
  const immediate = check();
  if (immediate) finish(immediate);
})
"""

@dataclasses.dataclass
class MoveRecord:
    round_no: int
    turn_no: int
    req_word: str
    req_syl: str
    req_tone: int
    chosen_word: str
    cand_count: int
    react_ms: float
    wait_ms: float
    total_ms: float


@dataclasses.dataclass
class RoundResult:
    round_no: int
    player_moves: int
    total_chain_rows: int
    outcome: str               # bot_stuck | user_vocab_empty | max_steps | stopped | aborted
    stuck_syl: str = ""
    stuck_tone: int = 0
    moves: List[MoveRecord] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class RunReport:
    url: str
    account: str
    vocab_loaded: int
    vocab_covered_syls: int
    rounds_completed: int
    rounds: List[RoundResult]
    react_ms_list: List[float]
    min_react_ms: float
    avg_react_ms: float
    p95_react_ms: float
    max_react_ms: float
    stopped_early: bool = False


def _normalize_target_url(raw_url: str) -> str:
    s = str(raw_url or "").strip() or _DEFAULT_URL
    if re.match(r"^[a-zA-Z]+://", s):
        return s
    p = Path(s).expanduser().resolve()
    if p.exists():
        return p.as_uri()
    return s


def _parse_bot_requirement(
    last_word: str,
    last_meta: str,
    ref_dict: Optional[ReferenceDict],
) -> Tuple[str, int]:
    """优先从网页 .meta DOM（'末字 意 yì'）直读音节与声调，兜底查参考词典。"""
    if last_meta:
        parts = last_meta.strip().split()
        if parts:
            syl, tone = parse_syllable(parts[-1])
            if re.fullmatch(r"[a-z]+", syl):
                return syl, tone
    if ref_dict is not None and last_word:
        info = ref_dict.lookup(last_word)
        if info is not None:
            return info.last_syl, info.last_tone
    return "", 0


def _launch_browser(p, browser: str, headless: bool):
    attempts: List[Tuple[str, dict]] = []
    b = (browser or "auto").lower()
    if b in ("auto", "chrome"):
        attempts.append(("channel=chrome", {"channel": "chrome", "headless": headless}))
        for exe in (
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ):
            if os.path.exists(exe):
                attempts.append((f"exe={exe}", {"executable_path": exe, "headless": headless}))
    if b in ("auto", "msedge", "edge"):
        attempts.append(("channel=msedge", {"channel": "msedge", "headless": headless}))
    if b in ("auto", "chromium"):
        attempts.append(("bundled-chromium", {"headless": headless}))

    errors: List[str] = []
    for label, kwargs in attempts:
        try:
            return p.chromium.launch(**kwargs)
        except Exception as exc:
            errors.append(f"{label}: {exc}")
    raise RuntimeError(
        "未能启动浏览器。请安装本机 Chrome/Edge，或运行 `playwright install chromium`，"
        "也可以用 --cdp 连接已打开的 Chrome。\n尝试详情:\n" + "\n".join(errors)
    )


def _interruptible_sleep(seconds: float, stop_event: Optional[threading.Event]) -> bool:
    """休眠指定秒数；返回 True 表示被提前停止。"""
    if seconds <= 0:
        return bool(stop_event and stop_event.is_set())
    deadline = time.perf_counter() + seconds
    while True:
        if stop_event and stop_event.is_set():
            return True
        rem = deadline - time.perf_counter()
        if rem <= 0:
            return False
        time.sleep(min(0.05, rem))


class WebAutoPlayer:
    """独立网页自动化玩家：连接网页、读取机器回合、从导入词库选词并快速提交。"""

    def __init__(
        self,
        matcher: VocabMatcher,
        url: str = _DEFAULT_URL,
        *,
        interval: float = 0.0,
        interval_max: Optional[float] = None,
        round_delay: float = 0.2,
        rounds: int = 1,
        max_steps: int = 0,
        account: Optional[str] = None,
        mode: Optional[str] = None,
        allow_tone: Optional[bool] = None,
        on_stuck: str = "giveup",
        browser: str = "auto",
        headless: bool = False,
        cdp_url: Optional[str] = None,
        fast_timers: bool = False,
        stop_event: Optional[threading.Event] = None,
        on_log: Optional[Callable[[str], None]] = None,
        on_move: Optional[Callable[[MoveRecord], None]] = None,
    ) -> None:
        self.matcher = matcher
        self.url = _normalize_target_url(url)
        self.interval = max(0.0, float(interval))
        self.interval_max = max(self.interval, float(interval_max)) if interval_max is not None else None
        self.round_delay = max(0.0, float(round_delay))
        self.rounds = max(0, int(rounds))
        self.max_steps = max(0, int(max_steps))
        self.account = account.strip() if account else None
        self.mode = mode if mode in ("study", "battle") else None
        self.allow_tone = allow_tone
        self.on_stuck = on_stuck if on_stuck in ("giveup", "new", "stop") else "giveup"
        self.browser_name = browser
        self.headless = headless
        self.cdp_url = cdp_url.strip() if cdp_url else None
        self.fast_timers = bool(fast_timers)
        self.stop_event = stop_event
        self.on_log = on_log or (lambda msg: print(msg, flush=True))
        self.on_move = on_move
        self._page_ref_dict: Optional[ReferenceDict] = None

    def _stopped(self) -> bool:
        return bool(self.stop_event and self.stop_event.is_set())

    def _pick_delay(self) -> float:
        if self.interval_max is not None and self.interval_max > self.interval:
            return self.matcher.rng.uniform(self.interval, self.interval_max)
        return self.interval

    def _setup_page_options(self, page) -> None:
        if self.account:
            who = (page.locator("#who").text_content() or "").strip()
            if who != self.account:
                page.locator("#btn-acct").click()
                page.locator("#acct-name").fill(self.account)
                page.locator("#acct-save").click()
                page.wait_for_function(
                    "(want) => (document.getElementById('who')?.textContent || '').trim() === want",
                    arg=self.account,
                    timeout=8000,
                )
                # 等待初始云端拉取完成（如断网/本地文件会很快显示「仅本机记录」）
                try:
                    page.wait_for_function(
                        "() => (document.getElementById('cloud')?.textContent || '').trim().length > 0",
                        timeout=3000,
                    )
                except Exception:
                    pass
                self.on_log(f"[设置] 已切换账号：{self.account}")

        if self.mode:
            btn = page.locator(f'#seg button[data-mode="{self.mode}"]')
            if "on" not in (btn.get_attribute("class") or "").split():
                btn.click()
            self.on_log(f"[设置] 模式：{'学习模式' if self.mode == 'study' else '对抗模式'}")

        if self.allow_tone is not None:
            checked = page.locator("#opt-tone").is_checked()
            if bool(checked) != bool(self.allow_tone):
                page.locator("#opt-tone").click()
            self.on_log(f"[设置] 声调规则：{'允许谐音' if self.allow_tone else '严格同调'}")

    def run(self) -> RunReport:
        from playwright.sync_api import sync_playwright

        all_rounds: List[RoundResult] = []
        react_times: List[float] = []
        stopped_early = False

        with sync_playwright() as p:
            owns_browser = not bool(self.cdp_url)
            if self.cdp_url:
                browser = p.chromium.connect_over_cdp(self.cdp_url)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = next((pg for pg in context.pages if "#inp" in pg.url or self.url.split("/")[2] in pg.url), None)
                if page is None:
                    page = context.pages[0] if context.pages else context.new_page()
                if not page.locator("#inp").count():
                    page.goto(self.url, wait_until="domcontentloaded")
            else:
                browser = _launch_browser(p, self.browser_name, self.headless)
                context = browser.new_context()
                page = context.new_page()
                if self.fast_timers:
                    page.add_init_script("(() => { const _st = window.setTimeout; window.setTimeout = function(fn, ms, ...a) { return _st(fn, ms === 220 ? 0 : ms, ...a); }; })();")
                page.goto(self.url, wait_until="domcontentloaded")

            try:
                page.locator("#inp").wait_for(state="attached", timeout=15000)

                # 直接从打开的网页 #bundle 提取参考词典，保证无需本地数据文件也能解析纯汉字词表
                bundle_raw = page.evaluate(
                    "() => document.getElementById('bundle')?.textContent || ''"
                )
                if bundle_raw:
                    self._page_ref_dict = ReferenceDict.from_bundle_json(bundle_raw, source="live-webpage")
                    if self.matcher.stats.unresolved > 0 or self.matcher.stats.loaded == 0:
                        st = self.matcher.resolve(self._page_ref_dict)
                        self.on_log(
                            f"[词库] 已结合网页词典解析：有效 {st.loaded} 条（覆盖 {st.covered_syls} 音节，"
                            f"跳过 {st.unresolved} 条无法定音）"
                        )

                self._setup_page_options(page)

                inp_loc = page.locator("#inp")
                send_loc = page.locator("#send")
                round_no = 0

                while (self.rounds == 0 or round_no < self.rounds) and not self._stopped():
                    round_no += 1
                    st = page.evaluate(_STATE_JS)

                    # 如果页面还停留在上一局结束状态，点「新一轮」开新局
                    if st["over"] or (round_no > 1 and st["rowsCount"] > 0):
                        page.locator("#btn-new").click()
                        page.wait_for_function(
                            "() => !document.getElementById('inp')?.disabled "
                            "&& document.querySelectorAll('#chain .row').length === 0",
                            timeout=5000,
                        )
                        st = page.evaluate(_STATE_JS)

                    rejected: Set[str] = set()
                    round_moves: List[MoveRecord] = []
                    turn_no = 0
                    outcome = "stopped"
                    stuck_syl = ""
                    stuck_tone = 0
                    bot_seen_at: Optional[float] = None
                    fast_state = st if self.fast_timers else None
                    fast_used: Set[str] = {clean_word(w) for w in st["used"]} if self.fast_timers else set()

                    while not self._stopped():
                        if self.max_steps and turn_no >= self.max_steps:
                            outcome = "max_steps"
                            break

                        t_turn_start = bot_seen_at or time.perf_counter()
                        bot_seen_at = None

                        st = fast_state if (self.fast_timers and fast_state is not None) else page.evaluate(_STATE_JS)
                        if st["over"]:
                            outcome = "bot_stuck" if st["lastWho"] == "user" else "user_vocab_empty"
                            break

                        # 如果当前最后一行是玩家出的（例如通过 CDP 中途接入），等机器人先回应
                        if st["rowsCount"] > 0 and st["lastWho"] == "user":
                            res = page.evaluate(_WAIT_AFTER_SUBMIT_JS, st["rowsCount"])
                            if res["event"] == "over":
                                outcome = "bot_stuck"
                                break
                            if res["event"] == "timeout":
                                raise TimeoutError("等待网页机器回应超时")
                            t_turn_start = time.perf_counter()
                            st = page.evaluate(_STATE_JS)

                        used = fast_used if self.fast_timers else {clean_word(w) for w in st["used"]}

                        if st["rowsCount"] == 0:
                            entry, cand_cnt = self.matcher.pick_opening(used, rejected)
                            req_word, req_syl, req_tone = "", "(开局)", 0
                        else:
                            req_syl, req_tone = _parse_bot_requirement(
                                st["lastWord"], st["lastMeta"], self._page_ref_dict
                            )
                            entry, cand_cnt = self.matcher.pick_next(
                                req_syl, req_tone, st["allowTone"], used, rejected
                            )
                            req_word = st["lastWord"]

                        if entry is None:
                            outcome = "user_vocab_empty"
                            stuck_syl = req_syl
                            stuck_tone = req_tone
                            self.on_log(
                                f"[第 {round_no} 局] 词库已无可接成语（要求 {req_syl or '开局'}"
                                f"{'' if st['allowTone'] or not req_tone else f' 第{req_tone}声'}），共答 {turn_no} 手"
                            )
                            if self.on_stuck == "giveup" and st["rowsCount"] > 0:
                                page.locator("#btn-giveup").click()
                                page.wait_for_function(
                                    "() => !!document.getElementById('inp')?.disabled",
                                    timeout=5000,
                                )
                            elif self.on_stuck == "new" and st["rowsCount"] > 0:
                                page.locator("#btn-new").click()
                                page.wait_for_function(
                                    "() => document.querySelectorAll('#chain .row').length === 0",
                                    timeout=5000,
                                )
                            break

                        compute_ms = (time.perf_counter() - t_turn_start) * 1000.0

                        delay = self._pick_delay()
                        t_w0 = time.perf_counter()
                        if delay > 0 and _interruptible_sleep(delay, self.stop_event):
                            outcome = "stopped"
                            break
                        actual_wait_ms = (time.perf_counter() - t_w0) * 1000.0

                        prev_rows = st["rowsCount"]
                        if self.fast_timers:
                            t_sub0 = time.perf_counter()
                            ev = page.evaluate(_FAST_SUBMIT_AND_WAIT_JS, {"word": entry.word, "prevRows": prev_rows})
                            t_sub1 = time.perf_counter()
                            submit_ms = (t_sub1 - t_sub0) * 1000.0
                            react_ms = compute_ms + submit_ms
                            total_ms = (t_sub1 - t_turn_start) * 1000.0
                        else:
                            t_sub0 = time.perf_counter()
                            inp_loc.fill(entry.word)
                            send_loc.click()
                            t_sub1 = time.perf_counter()

                            submit_ms = (t_sub1 - t_sub0) * 1000.0
                            react_ms = compute_ms + submit_ms
                            total_ms = (t_sub1 - t_turn_start) * 1000.0

                            # 等待网页回应：机器人落子 / 对局结束 / 输入被网页拒绝
                            ev = page.evaluate(_WAIT_AFTER_SUBMIT_JS, prev_rows)
                        if ev["event"] == "bot":
                            bot_seen_at = time.perf_counter()
                        elif ev["event"] == "timeout":
                            raise TimeoutError("提交后等待网页回应超时")

                        if ev["event"] == "err":
                            rejected.add(entry.word)
                            self.on_log(
                                f"[跳过] 网页拒绝「{entry.word}」：{ev.get('msg', '')}，立即重选候选"
                            )
                            continue

                        if self.fast_timers:
                            fast_used.add(clean_word(entry.word))
                            if ev.get("lastWord") and ev.get("lastWho") == "bot":
                                fast_used.add(clean_word(ev["lastWord"]))
                            fast_state = {
                                "over": bool(ev.get("over")),
                                "rowsCount": int(ev.get("rowsCount", prev_rows)),
                                "lastWho": ev.get("lastWho", ""),
                                "lastWord": ev.get("lastWord", ""),
                                "lastMeta": ev.get("lastMeta", ""),
                                "allowTone": st["allowTone"],
                            }

                        turn_no += 1
                        react_times.append(react_ms)
                        rec = MoveRecord(
                            round_no=round_no,
                            turn_no=turn_no,
                            req_word=req_word,
                            req_syl=req_syl,
                            req_tone=req_tone,
                            chosen_word=entry.word,
                            cand_count=cand_cnt,
                            react_ms=round(react_ms, 2),
                            wait_ms=round(actual_wait_ms, 2),
                            total_ms=round(total_ms, 2),
                        )
                        round_moves.append(rec)
                        if self.on_move:
                            self.on_move(rec)
                        self.on_log(
                            f"[第 {round_no} 局 · 第 {turn_no} 手] "
                            f"{req_word or '开局'} → {entry.word} "
                            f"(候选 {cand_cnt} 条 | 反应 {react_ms:.1f} ms"
                            + (f" | 间隔 {actual_wait_ms:.0f} ms" if actual_wait_ms >= 5 else "")
                            + ")"
                        )

                        if ev["event"] == "over":
                            st_end = fast_state if (self.fast_timers and fast_state is not None) else page.evaluate(_STATE_JS)
                            outcome = "bot_stuck" if st_end["lastWho"] == "user" else "user_vocab_empty"
                            self.on_log(
                                f"[第 {round_no} 局结束] {'机器接不上了' if outcome == 'bot_stuck' else '己方无词可接'} | "
                                f"双方总手数 {st_end['rowsCount']}"
                            )
                            break

                    if self._stopped() and outcome == "stopped":
                        stopped_early = True

                    st_final = fast_state if (self.fast_timers and fast_state is not None) else page.evaluate(_STATE_JS)
                    all_rounds.append(
                        RoundResult(
                            round_no=round_no,
                            player_moves=turn_no,
                            total_chain_rows=st_final["rowsCount"],
                            outcome=outcome,
                            stuck_syl=stuck_syl,
                            stuck_tone=stuck_tone,
                            moves=round_moves,
                        )
                    )

                    if stopped_early or (self.rounds != 0 and round_no >= self.rounds):
                        break

                    if self.round_delay > 0 and _interruptible_sleep(self.round_delay, self.stop_event):
                        stopped_early = True
                        break

                # 若最后一局已提交云端请求，稍等其落盘避免连接被取消
                try:
                    page.wait_for_function(
                        "() => (document.getElementById('cloud')?.textContent || '').trim() !== '同步中…'",
                        timeout=3000,
                    )
                except Exception:
                    pass

            finally:
                if owns_browser:
                    browser.close()

        if react_times:
            sorted_rt = sorted(react_times)
            p95_idx = min(len(sorted_rt) - 1, int(round(0.95 * (len(sorted_rt) - 1))))
            min_rt = min(react_times)
            avg_rt = statistics.mean(react_times)
            p95_rt = sorted_rt[p95_idx]
            max_rt = max(react_times)
        else:
            min_rt = avg_rt = p95_rt = max_rt = 0.0

        return RunReport(
            url=self.url,
            account=self.account or "",
            vocab_loaded=self.matcher.stats.loaded,
            vocab_covered_syls=self.matcher.stats.covered_syls,
            rounds_completed=len(all_rounds),
            rounds=all_rounds,
            react_ms_list=[round(x, 2) for x in react_times],
            min_react_ms=round(min_rt, 2),
            avg_react_ms=round(avg_rt, 2),
            p95_react_ms=round(p95_rt, 2),
            max_react_ms=round(max_rt, 2),
            stopped_early=stopped_early,
        )


# -------------------- 抽样词库生成工具 --------------------

def generate_sample_vocab(
    output_path: str | Path,
    common_n: int = 500,
    rare_n: int = 100,
    seed: int = 42,
    source_path: Optional[str | Path] = None,
) -> Path:
    ref = ReferenceDict.auto_discover(source_path)
    if ref is None or not ref.entries:
        raise FileNotFoundError("未找到参考词典 data/idioms.json 或 dist/index.html，无法生成抽样词库。")
    rng = random.Random(seed)
    commons = sorted([w for w, r in ref.entries.items() if r.level >= 3])
    rares = sorted([w for w, r in ref.entries.items() if r.level < 3])
    picked_common = rng.sample(commons, min(common_n, len(commons)))
    picked_rare = rng.sample(rares, min(rare_n, len(rares)))
    lines = [
        f"# 示例个人词库：常用成语 {len(picked_common)} 条 + 生僻成语 {len(picked_rare)} 条（seed={seed}）",
        "# 格式：每行一条成语；也支持「成语,拼音」或导出 JSON/CSV 直接导入",
        *picked_common,
        *picked_rare,
    ]
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# -------------------- CLI 入口 --------------------

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="成语接龙 · 独立自动化接龙测试程序（导入词库 / 随机选词 / <0.5s 读取与作答）"
    )
    p.add_argument("--gui", action="store_true", help="启动图形界面（Tkinter）")
    p.add_argument("--vocab", "-v", help="个人词库文件路径（支持 .txt / .csv / .json）")
    p.add_argument("--ref-dict", help="可选参考拼音词典（data/idioms.json、out/idioms_coded.csv 或 dist/index.html）")
    p.add_argument("--url", "-u", default=_DEFAULT_URL, help=f"目标网页 URL 或本地 HTML 路径（默认 {_DEFAULT_URL}）")
    p.add_argument("--interval", "-i", type=float, default=0.0, help="每次作答前附加间隔（秒），默认 0（最快 <0.5s）")
    p.add_argument("--interval-max", type=float, default=None, help="可选随机间隔上限（秒），实际每次在 [interval, interval-max] 间随机")
    p.add_argument("--round-delay", type=float, default=0.2, help="两局之间的间隔（秒），默认 0.2")
    p.add_argument("--rounds", "-r", type=int, default=1, help="自动连续运行几局（0 表示持续运行直到手动停止），默认 1")
    p.add_argument("--max-steps", type=int, default=0, help="每局最多接多少手（0 表示不限制），默认 0")
    p.add_argument("--account", "-a", help="可选：开跑前自动切换到指定账号")
    p.add_argument("--mode", choices=("study", "battle"), help="可选：切换学习模式(study)或对抗模式(battle)")
    tone_grp = p.add_mutually_exclusive_group()
    tone_grp.add_argument("--strict-tone", action="store_true", help="强制勾选「严格同调」（取消允许谐音）")
    tone_grp.add_argument("--allow-tone", action="store_true", help="强制勾选「允许谐音」")
    p.add_argument("--on-stuck", choices=("giveup", "new", "stop"), default="giveup", help="词库接不上时：giveup 认输(默认) / new 直接新一轮 / stop 停在当前页")
    p.add_argument("--browser", choices=("auto", "chrome", "msedge", "chromium"), default="auto", help="浏览器类型，默认 auto")
    p.add_argument("--headless", action="store_true", help="无头模式运行浏览器（默认显示浏览器窗口）")
    p.add_argument("--cdp", help="可选：连接已开启调试端口的 Chrome（例如 http://127.0.0.1:9222）")
    p.add_argument("--fast-timers", action="store_true", help="基准测试加速：跳过网页 220ms 动画延迟并使用单次 DOM 往返（不改评分逻辑）")
    p.add_argument("--seed", type=int, default=None, help="可选随机种子（不传则每次真随机选词）")
    p.add_argument("--log-json", help="可选：将完整对局与反应时间统计保存为 JSON 文件")
    p.add_argument("--gen-vocab", help="辅助功能：生成一个示例词库文件并退出")
    p.add_argument("--common", type=int, default=500, help="配合 --gen-vocab：抽取常用成语条数（默认 500）")
    p.add_argument("--rare", type=int, default=100, help="配合 --gen-vocab：抽取生僻成语条数（默认 100）")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.gen_vocab:
        seed = args.seed if args.seed is not None else 42
        out = generate_sample_vocab(args.gen_vocab, args.common, args.rare, seed=seed, source_path=args.ref_dict)
        print(f"已生成示例词库：{out}（常用 {args.common} 条 + 生僻 {args.rare} 条，seed={seed}）")
        return 0

    if args.gui or not args.vocab:
        if args.gui or len(sys.argv) == 1:
            tools_dir = str(Path(__file__).resolve().parent)
            if tools_dir not in sys.path:
                sys.path.insert(0, tools_dir)
            from auto_player_gui import launch_gui
            launch_gui()
            return 0
        parser.error("CLI 模式需要通过 --vocab 指定词库文件（或使用 --gui 打开界面）。")

    ref_dict = ReferenceDict.auto_discover(args.ref_dict)
    matcher = VocabMatcher.from_file(args.vocab, ref_dict=ref_dict, seed=args.seed)
    print(
        f"[词库] 导入 {args.vocab}：共解析 {matcher.stats.total_raw} 行，"
        f"有效 {matcher.stats.loaded} 条，去重 {matcher.stats.duplicates} 条，"
        f"待结合网页解析 {matcher.stats.unresolved} 条，覆盖 {matcher.stats.covered_syls} 个音节"
    )

    allow_tone: Optional[bool] = None
    if args.strict_tone:
        allow_tone = False
    elif args.allow_tone:
        allow_tone = True

    player = WebAutoPlayer(
        matcher=matcher,
        url=args.url,
        interval=args.interval,
        interval_max=args.interval_max,
        round_delay=args.round_delay,
        rounds=args.rounds,
        max_steps=args.max_steps,
        account=args.account,
        mode=args.mode,
        allow_tone=allow_tone,
        on_stuck=args.on_stuck,
        browser=args.browser,
        headless=args.headless,
        cdp_url=args.cdp,
        fast_timers=args.fast_timers,
    )
    report = player.run()
    print(
        f"\n[汇总] 完成 {report.rounds_completed} 局 | 总接词 {len(report.react_ms_list)} 手 | "
        f"纯反应耗时 min={report.min_react_ms:.1f}ms avg={report.avg_react_ms:.1f}ms "
        f"p95={report.p95_react_ms:.1f}ms max={report.max_react_ms:.1f}ms"
    )
    if args.log_json:
        Path(args.log_json).write_text(
            json.dumps(dataclasses.asdict(report), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[日志] 已写入：{args.log_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
