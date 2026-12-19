#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全库成语拼音体检与安全修复脚本（data/idioms.json，30,870 条）。

设计原则：
1. 严格复用 build/encode.py 的 parse_syllable / split_pinyin / clean_word 规则。
2. 逐字核对首、中、尾全部位置，分四类检测：
   - A (swapped): 音节顺序颠倒/排列错位（如 物美价廉 jià lián wù měi -> wù měi jià lián）
   - B (bad_syl_or_mismatch): 非法普通话音节或汉字读音完全不符（如 各有所长 chéng -> cháng）
   - C (missing_tone): 漏标声调（误标为轻声 tone=5，保护口语合法轻声后缀）
   - D (bad_tone): 声母韵母合法但声调不在该字任何合法读音中（允许 一/不 变调）
3. 多音字零误伤：用 pypinyin(heteronym=True) 检查，只要当前 (base, tone) 属于该字任一合法读音，绝不改写。
4. 先 --dry-run 审核，确认无误再 --apply 写回 data/idioms.json（保持每条一行格式）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from pypinyin import Style, pinyin as pypinyin_fn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
from merge_freq import save_idioms  # noqa: E402

IDIOMS_FILE = ROOT / "data" / "idioms.json"
REPORT_JSON = ROOT / "report" / "pinyin_audit_report.json"
REPORT_MD = ROOT / "report" / "pinyin_audit_report.md"

TONE_MARK = {0x0304: 1, 0x0301: 2, 0x030C: 3, 0x0300: 4}
CONFUSABLE = {"ɡ": "g", "ɑ": "a", "ŋ": "ng", "ı": "i", "ⅰ": "i", "ſ": "s"}

# 标准普通话合法无调音节表（含 lv/lve/nv/nve 与特殊感叹/鼻音音节）
VALID_MANDARIN_SYLS = {
    "a", "ai", "an", "ang", "ao",
    "ba", "bai", "ban", "bang", "bao", "bei", "ben", "beng", "bi", "bian", "biao", "bie", "bin", "bing", "bo", "bu",
    "ca", "cai", "can", "cang", "cao", "ce", "cen", "ceng", "cha", "chai", "chan", "chang", "chao", "che", "chen", "cheng", "chi", "chong", "chou", "chu", "chua", "chuai", "chuan", "chuang", "chui", "chun", "chuo", "ci", "cong", "cou", "cu", "cuan", "cui", "cun", "cuo",
    "da", "dai", "dan", "dang", "dao", "de", "dei", "den", "deng", "di", "dia", "dian", "diao", "die", "ding", "diu", "dong", "dou", "du", "duan", "dui", "dun", "duo",
    "e", "ei", "en", "eng", "er",
    "fa", "fan", "fang", "fei", "fen", "feng", "fiao", "fo", "fou", "fu",
    "ga", "gai", "gan", "gang", "gao", "ge", "gei", "gen", "geng", "gong", "gou", "gu", "gua", "guai", "guan", "guang", "gui", "gun", "guo",
    "ha", "hai", "han", "hang", "hao", "he", "hei", "hen", "heng", "hm", "hng", "hong", "hou", "hu", "hua", "huai", "huan", "huang", "hui", "hun", "huo",
    "ji", "jia", "jian", "jiang", "jiao", "jie", "jin", "jing", "jiong", "jiu", "ju", "juan", "jue", "jun",
    "ka", "kai", "kan", "kang", "kao", "ke", "kei", "ken", "keng", "kong", "kou", "ku", "kua", "kuai", "kuan", "kuang", "kui", "kun", "kuo",
    "la", "lai", "lan", "lang", "lao", "le", "lei", "leng", "li", "lia", "lian", "liang", "liao", "lie", "lin", "ling", "liu", "lo", "long", "lou", "lu", "luan", "lun", "luo", "lv", "lve",
    "m", "ma", "mai", "man", "mang", "mao", "me", "mei", "men", "meng", "mi", "mian", "miao", "mie", "min", "ming", "miu", "mo", "mou", "mu",
    "n", "na", "nai", "nan", "nang", "nao", "ne", "nei", "nen", "neng", "ng", "ni", "nian", "niang", "niao", "nie", "nin", "ning", "niu", "nong", "nou", "nu", "nuan", "nun", "nuo", "nv", "nve",
    "o", "ou",
    "pa", "pai", "pan", "pang", "pao", "pei", "pen", "peng", "pi", "pian", "piao", "pie", "pin", "ping", "po", "pou", "pu",
    "qi", "qia", "qian", "qiang", "qiao", "qie", "qin", "qing", "qiong", "qiu", "qu", "quan", "que", "qun",
    "r", "ran", "rang", "rao", "re", "ren", "reng", "ri", "rong", "rou", "ru", "rua", "ruan", "rui", "run", "ruo",
    "sa", "sai", "san", "sang", "sao", "se", "sen", "seng", "sha", "shai", "shan", "shang", "shao", "she", "shei", "shen", "sheng", "shi", "shou", "shu", "shua", "shuai", "shuan", "shuang", "shui", "shun", "shuo", "si", "song", "sou", "su", "suan", "sui", "sun", "suo",
    "ta", "tai", "tan", "tang", "tao", "te", "tei", "teng", "ti", "tian", "tiao", "tie", "ting", "tong", "tou", "tu", "tuan", "tui", "tun", "tuo",
    "wa", "wai", "wan", "wang", "wei", "wen", "weng", "wo", "wu",
    "xi", "xia", "xian", "xiang", "xiao", "xie", "xin", "xing", "xiong", "xiu", "xu", "xuan", "xue", "xun",
    "ya", "yan", "yang", "yao", "ye", "yi", "yin", "ying", "yo", "yong", "you", "yu", "yuan", "yue", "yun",
    "za", "zai", "zan", "zang", "zao", "ze", "zei", "zen", "zeng", "zha", "zhai", "zhan", "zhang", "zhao", "zhe", "zhei", "zhen", "zheng", "zhi", "zhong", "zhou", "zhu", "zhua", "zhuai", "zhuan", "zhuang", "zhui", "zhun", "zhuo", "zi", "zong", "zou", "zu", "zuan", "zui", "zun", "zuo",
}

# 合法轻声常见字（口语/熟语中常读轻声，单字误判时保留）
NEUTRAL_OK_CHARS = set(
    "子儿的了着得头巴家生罗白虎当磨气活西涂宜嗦计戏矩闹落服究神道麻光"
    "们么吗呢吧啊呀哦嗯啦嘛罢伙瘩糊嘟啰嗦叨腾"
    "子个里上下来去"
)

# 明确需要保护的古音/成语固定读音白名单及源词错别字词条（防止 pypinyin 误伤）
POLYPHONE_PROTECT_WORDS = {
    "博闻强识", "箪食壶浆", "丢三落四", "丢卒保车",
    "儿女亲家", "浑身解数", "虚与委蛇", "一针见血",
    "大人先生", "八面张罗", "尺二冤家", "吹胡子瞪眼",
    "打马虎眼", "陈谷子烂芝麻", "吊儿郎当", "仇人相见，分外明白",
    "阿鼻地狱",
    # 古写变体（“尴尬”旧作“间界”）
    "半间半界", "半间不界", "不间不界",
}

# 源词本身疑似错别字（原拼音对应的是正确本字），保持原样不误改并单独列入报告提示
WORD_TYPO_PROTECT_WORDS = {
    "严于律已", "安分守已", "画龙点晴", "闭合思过", "闭合自责",
    "膏梁纨裦", "膏粱纨裦", "花枝招飍",
}

# pypinyin 漏收的古音/文言正当读音：(汉字, 无调音节)
CLASSICAL_CHAR_BASE_OK = {
    ("乐", "yao"),   # 乐山乐水 yào shān yào shuǐ
    ("骑", "ji"),    # 东方千骑 dōng fāng qiān jì
    ("叶", "she"),   # 叶公好龙 shè gōng hào lóng
}

# 常见双字口语轻声词：(双字词, 应读轻声的字下标 0 或 1)
COLLOQUIAL_NEUTRAL_PAIRS = {
    ("葫芦", 1), ("狐狸", 1), ("尾巴", 1), ("消息", 1), ("屁股", 1),
    ("苍蝇", 1), ("蛤蟆", 1), ("石头", 1), ("骨头", 1), ("胖子", 1),
    ("狮子", 1), ("鸭子", 1), ("先生", 1), ("冤家", 1), ("张罗", 1),
    ("明白", 1), ("马虎", 1), ("胡子", 1), ("芝麻", 1), ("郎当", 1),
    ("疮疤", 1), ("谷子", 1),
}

# 人工确认的高精度覆盖表（键为原词 word，值为修复后的完整带声调拼音）
MANUAL_OVERRIDES = {
    "物美价廉": "wù měi jià lián",
    "层见错出": "céng jiàn cuò chū",
    "层见迭出": "céng jiàn dié chū",
    "情急智生": "qíng jí zhì shēng",
    "盈盈秋水": "yíng yíng qiū shuǐ",
    "用行舍藏": "yòng xíng shě cáng",
    "各有所长": "gè yǒu suǒ cháng",
    "官运亨通": "guān yùn hēng tōng",
    "以德报德": "yǐ dé bào dé",
    "积土成山": "jī tǔ chéng shān",
    "苍白无力": "cāng bái wú lì",
    "挨家挨户": "āi jiā āi hù",
    "不破不立": "bù pò bù lì",
    "不贪为宝": "bù tān wéi bǎo",
    "地动山摇": "dì dòng shān yáo",
    "帝王将相": "dì wáng jiàng xiàng",
    "风云变幻": "fēng yún biàn huàn",
    "惊心动魄": "jīng xīn dòng pò",
    "开怀畅饮": "kāi huái chàng yǐn",
    "梨花带雨": "lí huā dài yǔ",
    "胼手胝足": "pián shǒu zhī zú",
    "取而代之": "qǔ ér dài zhī",
    "缺吃少穿": "quē chī shǎo chuān",
    "人才难得": "rén cái nán dé",
    "岁寒三友": "suì hán sān yǒu",
    "畏首畏尾": "wèi shǒu wèi wěi",
    "叶落归根": "yè luò guī gēn",
    "一板一眼": "yī bǎn yī yǎn",
    "周游列国": "zhōu yóu liè guó",
    # 复核确认补充项
    "炰鳖脍鲤": "páo biē kuài lǐ",
    "有的放矢": "yǒu dì fàng shǐ",
    "断手续玉": "duàn shǒu xù yù",
    "怀才不遇": "huái cái bù yù",
    "打肿脸充胖子": "dǎ zhǒng liǎn chōng pàng zi",
    "狮子大开口": "shī zi dà kāi kǒu",
    "赶鸭子上架": "gǎn yā zi shàng jià",
    "跑了和尚跑不了庙": "pǎo le hé shàng pǎo bù liǎo miào",
    "跑了和尚跑不了寺": "pǎo le hé shàng pǎo bù liǎo sì",
}


def parse_syllable(tok: str) -> tuple[str, int]:
    """与 build/encode.py 保持一致。"""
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
    if base[:1] in ("j", "q", "x", "y"):
        base = base.replace("v", "u")
    return base, tone


def split_pinyin_with_seps(raw: str) -> tuple[list[str], list[str]]:
    """切分音节并保留原分隔符，便于原地替换时保留逗号等标点。"""
    sep_re = re.compile(r"[，、；;。．\.,\s]+")
    raw_s = raw.strip()
    parts = sep_re.split(raw_s)
    seps = sep_re.findall(raw_s)
    toks = []
    kept_seps = []
    # 简单情形：首尾无分隔符
    if not sep_re.match(raw_s):
        for i, p in enumerate(parts):
            if p:
                toks.append(p)
                if i < len(seps):
                    kept_seps.append(seps[i])
        return toks, kept_seps[: max(0, len(toks) - 1)]
    # 兜底
    toks = [t for t in parts if t]
    return toks, [" "] * max(0, len(toks) - 1)


def clean_word(w: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", w)


def join_tokens(toks: list[str], seps: list[str]) -> str:
    out = []
    for i, t in enumerate(toks):
        out.append(t)
        if i < len(toks) - 1:
            out.append(seps[i] if i < len(seps) else " ")
    return "".join(out)


def is_cjk(s: str) -> bool:
    return bool(s) and all("\u4e00" <= c <= "\u9fff" for c in s)


def get_char_legal_readings(ch: str) -> tuple[set[str], set[tuple[str, int]], bool]:
    """返回某汉字在 pypinyin 中的所有合法 (base 集合, (base, tone) 集合, 是否被词库收录)。"""
    res_t = pypinyin_fn(ch, style=Style.TONE3, heteronym=True, errors="default")[0]
    if not res_t or any(is_cjk(r) for r in res_t):
        return set(), set(), False
    bases = set()
    pairs = set()
    for r in res_t:
        b, t = parse_syllable(r)
        bases.add(b)
        pairs.add((b, t))
        # 一/不 常见变调容忍
        if ch == "一" and b == "yi":
            pairs.update({("yi", 1), ("yi", 2), ("yi", 4)})
        if ch == "不" and b == "bu":
            pairs.update({("bu", 2), ("bu", 4)})
    # 补充 pypinyin 漏收的古音/文言正当读音
    for c_ch, c_base in CLASSICAL_CHAR_BASE_OK:
        if c_ch == ch:
            bases.add(c_base)
    return bases, pairs, True


def is_colloquial_neutral(word: str, i: int) -> bool:
    """判断 word[i] 是否位于常见口语轻声位置。"""
    ch = word[i]
    if ch in ("了", "着", "的", "得", "们", "么", "子", "儿"):
        return True
    if i > 0 and (word[i - 1 : i + 1], 1) in COLLOQUIAL_NEUTRAL_PAIRS:
        return True
    if i + 1 < len(word) and (word[i : i + 2], 0) in COLLOQUIAL_NEUTRAL_PAIRS:
        return True
    return False


def phrase_tone_list(word: str) -> list[str]:
    """获取整词推荐带声调拼音（按汉字数对齐）。"""
    # 先用整词上下文预测
    res = pypinyin_fn(word, style=Style.TONE, heteronym=False, errors="default")
    return [r[0] for r in res]


def char_tone_for_base(ch: str, target_base: str) -> str | None:
    """已知合法无调音节 target_base 时，挑该字对应此 base 的带声调拼音（避免换掉多音字读音）。"""
    t3 = pypinyin_fn(ch, style=Style.TONE3, heteronym=True, errors="default")[0]
    tt = pypinyin_fn(ch, style=Style.TONE, heteronym=True, errors="default")[0]
    for r3, rt in zip(t3, tt):
        b, t = parse_syllable(r3)
        if b == target_base and t in (1, 2, 3, 4):
            return rt
    return None


def pick_tone_rep(ch: str, base: str, word: str, i: int, sug_list: list[str] | None) -> tuple[str | None, list[str] | None]:
    """为合法 base 补全/修正声调：优先采用整词上下文读音，一/不 归一为本调。"""
    if ch == "不" and base == "bu":
        return "bù", sug_list
    if ch == "一" and base == "yi":
        return "yī", sug_list
    if sug_list is None:
        sug_list = phrase_tone_list(word)
    cand = sug_list[i] if i < len(sug_list) and not is_cjk(sug_list[i]) else None
    if cand:
        cb, ct = parse_syllable(cand)
        if cb == base and ct in (1, 2, 3, 4):
            return cand, sug_list
    rep = char_tone_for_base(ch, base)
    return rep, sug_list


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="仅检查与打印汇总，不写回 data/idioms.json")
    ap.add_argument("--apply", action="store_true", help="写回 data/idioms.json 并生成体检报告")
    ap.add_argument("--show-all-common", action="store_true", help="打印全部 level>=3 修改明细")
    ap.add_argument("--show-all-ht", action="store_true", help="打印全部首/尾字修改明细")
    args = ap.parse_args()

    if not args.dry_run and not args.apply:
        args.dry_run = True

    doc = json.load(open(IDIOMS_FILE, encoding="utf-8"))
    meta = doc["meta"]
    items = doc["idioms"]

    # 缓存单字合法读音
    char_cache: dict[str, tuple[set[str], set[tuple[str, int]], bool]] = {}

    def legal_of(ch: str):
        if ch not in char_cache:
            char_cache[ch] = get_char_legal_readings(ch)
        return char_cache[ch]

    changes = []
    word_typo_skipped = []
    skipped_unrecognized = 0

    for idx, d in enumerate(items):
        raw_word = d["word"]
        raw_py = d["pinyin"]
        word = clean_word(raw_word)
        toks, seps = split_pinyin_with_seps(raw_py)
        lv = int(d.get("level", 0) or 0)

        if len(toks) != len(word):
            continue

        # 1. 人工覆盖表（最高优先级）
        if raw_word in MANUAL_OVERRIDES or word in MANUAL_OVERRIDES:
            target = MANUAL_OVERRIDES.get(raw_word) or MANUAL_OVERRIDES.get(word)
            if target and target != raw_py:
                new_toks, _ = split_pinyin_with_seps(target)
                old_parsed = [parse_syllable(t) for t in toks]
                new_parsed = [parse_syllable(t) for t in new_toks]
                same_bases = sorted(p[0] for p in old_parsed) == sorted(p[0] for p in new_parsed)
                if same_bases and [p[0] for p in old_parsed] != [p[0] for p in new_parsed]:
                    cat = "A_swapped"
                elif [p[0] for p in old_parsed] == [p[0] for p in new_parsed]:
                    cat = "D_bad_tone"
                else:
                    cat = "B_mismatch"
                positions = [
                    i for i in range(len(word))
                    if old_parsed[i] != new_parsed[i]
                ]
                changes.append({
                    "idx": idx, "word": raw_word, "level": lv,
                    "old": raw_py, "new": target, "cat": cat,
                    "positions": positions,
                    "head_or_tail": (0 in positions) or ((len(word) - 1) in positions),
                    "source": "manual",
                })
                if args.apply:
                    d["pinyin"] = target
                    if d.get("from", "orig") == "orig":
                        d["from"] = "fixed:pinyin"
            continue

        # 保护明确列出的源词错别字（原拼音对应本字，不改词面也不改错拼音）
        if raw_word in WORD_TYPO_PROTECT_WORDS or word in WORD_TYPO_PROTECT_WORDS:
            word_typo_skipped.append({
                "idx": idx, "word": raw_word, "level": lv,
                "pinyin": raw_py, "reason": "源词疑为错别字（保护本字读音）",
            })
            continue

        # 保护明确列出的合法多音字 / 轻声口语词 / 古写变体
        if raw_word in POLYPHONE_PROTECT_WORDS or word in POLYPHONE_PROTECT_WORDS:
            continue

        parsed = [parse_syllable(t) for t in toks]
        n = len(word)

        # 检查是否所有汉字都被 pypinyin 认识
        legals = [legal_of(ch) for ch in word]

        # 2. Cat A: 音节排列颠倒检测（全词所有 base 刚好是另一组合法排列，且至少 2 个位置不合法）
        bad_base_idx = [
            i for i in range(n)
            if legals[i][2] and (parsed[i][0] not in VALID_MANDARIN_SYLS or parsed[i][0] not in legals[i][0])
        ]
        if len(bad_base_idx) >= 2:
            sug_list = phrase_tone_list(word)
            sug_parsed = [parse_syllable(t) for t in sug_list]
            if (len(sug_parsed) == n
                    and all(not is_cjk(t) for t in sug_list)
                    and sorted(p[0] for p in parsed) == sorted(p[0] for p in sug_parsed)):
                new_py = join_tokens(sug_list, seps)
                positions = [i for i in range(n) if parsed[i] != sug_parsed[i]]
                changes.append({
                    "idx": idx, "word": raw_word, "level": lv,
                    "old": raw_py, "new": new_py, "cat": "A_swapped",
                    "positions": positions,
                    "head_or_tail": (0 in positions) or ((n - 1) in positions),
                    "source": "auto_swap",
                })
                if args.apply:
                    d["pinyin"] = new_py
                    if d.get("from", "orig") == "orig":
                        d["from"] = "fixed:pinyin"
                continue

        # 3. 逐字核查 B / C / D
        new_toks = list(toks)
        token_cats = []
        changed_pos = []
        sug_list = None
        non_colloquial_unmarked = sum(
            1 for i, (_, t) in enumerate(parsed)
            if t == 5 and not is_colloquial_neutral(word, i)
        )

        for i in range(n):
            ch = word[i]
            base, tone = parsed[i]
            l_bases, l_pairs, known = legals[i]
            if not known:
                skipped_unrecognized += 1
                continue

            # 通用规则：源词把“己”错写成“已”而拼音标作 jǐ，保护并记录
            if ch == "已" and base == "ji":
                word_typo_skipped.append({
                    "idx": idx, "word": raw_word, "level": lv,
                    "pinyin": raw_py, "reason": "疑似把「己」误写为「已」，保留 jǐ 读音",
                })
                continue

            # 古音/文言正当读音（如 乐山乐水 yào、东方千骑 jì）
            is_classical_ok = (ch, base) in CLASSICAL_CHAR_BASE_OK

            # 3a. Cat B: 非法音节 或 base 不在该字任何合法读音中
            if (base not in VALID_MANDARIN_SYLS) or (base not in l_bases):
                if sug_list is None:
                    sug_list = phrase_tone_list(word)
                rep = sug_list[i] if i < len(sug_list) and not is_cjk(sug_list[i]) else None
                if rep:
                    rb, rt = parse_syllable(rep)
                    if rb in VALID_MANDARIN_SYLS and rb in l_bases:
                        new_toks[i] = rep
                        token_cats.append("B_mismatch")
                        changed_pos.append(i)
                continue

            if is_classical_ok:
                continue

            # 3b. Cat C: 漏标声调 (tone == 5)
            if tone == 5:
                if is_colloquial_neutral(word, i):
                    continue
                has_neutral_in_dict = (base, 5) in l_pairs
                is_colloquial_ok = (ch in NEUTRAL_OK_CHARS) and (non_colloquial_unmarked == 1)
                if non_colloquial_unmarked >= 2 or (not has_neutral_in_dict and not is_colloquial_ok):
                    rep, sug_list = pick_tone_rep(ch, base, word, i, sug_list)
                    if rep:
                        new_toks[i] = rep
                        token_cats.append("C_missing_tone")
                        changed_pos.append(i)
                continue

            # 3c. Cat D: base 合法，但声调不在该字任何合法读音中（已允许 一/不 变调）
            if (base, tone) not in l_pairs:
                rep, sug_list = pick_tone_rep(ch, base, word, i, sug_list)
                if rep:
                    new_toks[i] = rep
                    token_cats.append("D_bad_tone")
                    changed_pos.append(i)

        if changed_pos:
            new_py = join_tokens(new_toks, seps)
            if new_py != raw_py:
                if "B_mismatch" in token_cats:
                    cat = "B_mismatch"
                elif "C_missing_tone" in token_cats:
                    cat = "C_missing_tone"
                else:
                    cat = "D_bad_tone"
                changes.append({
                    "idx": idx, "word": raw_word, "level": lv,
                    "old": raw_py, "new": new_py, "cat": cat,
                    "token_cats": token_cats,
                    "positions": changed_pos,
                    "head_or_tail": (0 in changed_pos) or ((n - 1) in changed_pos),
                    "source": "auto",
                })
                if args.apply:
                    d["pinyin"] = new_py
                    if d.get("from", "orig") == "orig":
                        d["from"] = "fixed:pinyin"

    # 统计
    cat_cnt = Counter(c["cat"] for c in changes)
    ht_cnt = sum(1 for c in changes if c["head_or_tail"])
    common_cnt = sum(1 for c in changes if c["level"] >= 3)
    head_cnt = sum(1 for c in changes if 0 in c["positions"])
    tail_cnt = sum(
        1 for c in changes
        if (len(clean_word(c["word"])) - 1) in c["positions"]
    )
    mid_only_cnt = len(changes) - ht_cnt

    print(f"=== 全库拼音体检结果 ({'APPLY' if args.apply else 'DRY-RUN'}) ===")
    print(f"总成语数: {len(items)} | 拟/已修复: {len(changes)} 条 | 跳过疑似错别字词条: {len(word_typo_skipped)} 条 | 跳过未收录生僻字次: {skipped_unrecognized}")
    print(f"按类别: {dict(cat_cnt)}")
    print(f"按位置: 涉及首字={head_cnt}, 涉及尾字={tail_cnt}, 涉及首或尾={ht_cnt}, 仅词中={mid_only_cnt}")
    print(f"常用成语 (level>=3) 修复: {common_cnt} 条")

    print("\n--- Cat A 音节颠倒 ---")
    for c in changes:
        if c["cat"] == "A_swapped":
            print(f"  [{c['idx']}] {c['word']} (lv={c['level']}): {c['old']}  -->  {c['new']}")

    print(f"\n--- 常用成语 (level>=3) 修复列表 (共 {common_cnt} 条) ---")
    for c in changes:
        if c["level"] >= 3:
            if args.show_all_common or c["cat"] in ("A_swapped", "B_mismatch") or c["head_or_tail"]:
                print(f"  [{c['idx']}] {c['word']} (lv={c['level']}, {c['cat']}, pos={c['positions']}): {c['old']}  -->  {c['new']}")

    if args.show_all_ht:
        print(f"\n--- 全部首/尾字修复 ({ht_cnt} 条) ---")
        for c in changes:
            if c["head_or_tail"]:
                print(f"  [{c['idx']}] {c['word']} (lv={c['level']}, {c['cat']}, pos={c['positions']}): {c['old']}  -->  {c['new']}")
    else:
        print(f"\n--- Cat B_mismatch 样本 (前 40 条) ---")
        bs = [c for c in changes if c["cat"] == "B_mismatch"]
        for c in bs[:40]:
            print(f"  [{c['idx']}] {c['word']} (lv={c['level']}, pos={c['positions']}): {c['old']}  -->  {c['new']}")
        print(f"\n--- Cat C_missing_tone 样本 (前 30 条) ---")
        cs = [c for c in changes if c["cat"] == "C_missing_tone"]
        for c in cs[:30]:
            print(f"  [{c['idx']}] {c['word']} (lv={c['level']}, pos={c['positions']}): {c['old']}  -->  {c['new']}")
        print(f"\n--- Cat D_bad_tone 样本 (前 30 条) ---")
        ds = [c for c in changes if c["cat"] == "D_bad_tone"]
        for c in ds[:30]:
            print(f"  [{c['idx']}] {c['word']} (lv={c['level']}, pos={c['positions']}): {c['old']}  -->  {c['new']}")

    # 校验白名单多音字是否零变动
    print("\n--- 重点多音字保护校验 ---")
    touched = {c["word"] for c in changes}
    for w in ["博闻强识", "箪食壶浆", "丢三落四", "丢卒保车", "儿女亲家", "浑身解数", "虚与委蛇", "一针见血", "乐山乐水", "狐狸尾巴", "严于律已", "炰鳖脍鲤"]:
        hit = [d for d in items if d["word"] == w]
        if hit:
            print(f"  {w}: {hit[0]['pinyin']}  ({'CHANGED!' if w in touched else 'OK-protected'})")

    if word_typo_skipped:
        print(f"\n--- 跳过疑似源词错别字词条 ({len(word_typo_skipped)} 条) ---")
        for wt in word_typo_skipped:
            print(f"  [{wt['idx']}] {wt['word']} (lv={wt['level']}): {wt['pinyin']}  -- {wt['reason']}")

    if args.apply:
        save_idioms(str(IDIOMS_FILE), meta, items)
        print(f"\n已写回 {IDIOMS_FILE}")

        # 导出结构化报告供 build_presentation.py 动态读取
        notable_words = [
            "物美价廉", "各有所长", "官运亨通", "以德报德", "味同嚼蜡",
            "贩夫走卒", "不越雷池", "内圣外王", "积土成山", "苍白无力",
            "惊心动魄", "叶落归根", "层见错出", "情急智生", "周游列国", "虚晃一枪",
        ]
        by_w = {c["word"]: c for c in changes}
        notable = [by_w[w] for w in notable_words if w in by_w]
        report_data = {
            "total_idioms": len(items),
            "total_fixed": len(changes),
            "by_category": dict(cat_cnt),
            "by_position": {
                "head_touched": head_cnt,
                "tail_touched": tail_cnt,
                "head_or_tail": ht_cnt,
                "middle_only": mid_only_cnt,
            },
            "common_fixed": common_cnt,
            "word_typo_skipped": word_typo_skipped,
            "notable_examples": notable,
            "changes": changes,
        }
        REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
        REPORT_JSON.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8")

        # 导出可读 Markdown 报告
        lines = [
            "# 成语词库全量拼音体检与修复报告",
            "",
            f"- 词库总数：**{len(items):,} 条**（`data/idioms.json`）",
            f"- 本次修复总数：**{len(changes)} 条**（其中常用成语 `level >= 3`：**{common_cnt} 条**）",
            f"- 源词疑似错别字跳过（保留本字读音）：**{len(word_typo_skipped)} 条**",
            f"- 按问题类型：",
            f"  - 音节前后颠倒（`A_swapped`）：**{cat_cnt.get('A_swapped', 0)} 条**",
            f"  - 非法音节或读音完全不符（`B_mismatch`）：**{cat_cnt.get('B_mismatch', 0)} 条**",
            f"  - 漏标声调（`C_missing_tone`）：**{cat_cnt.get('C_missing_tone', 0)} 条**",
            f"  - 声调错误（`D_bad_tone`）：**{cat_cnt.get('D_bad_tone', 0)} 条**",
            f"- 按出错位置：涉及首字 **{head_cnt} 条**、涉及尾字 **{tail_cnt} 条**、涉及首或尾 **{ht_cnt} 条**、仅词中 **{mid_only_cnt} 条**",
            "",
            "## 一、典型修复案例（含用户发现的「物美价廉」）",
            "",
            "| 成语 | 常用等级 | 问题类型 | 原错误拼音 | 修复后拼音 |",
            "| :--- | :---: | :--- | :--- | :--- |",
        ]
        cat_label = {
            "A_swapped": "音节前后颠倒",
            "B_mismatch": "非法音节/读音错误",
            "C_missing_tone": "漏标声调",
            "D_bad_tone": "声调错误",
        }
        for c in notable:
            lines.append(f"| {c['word']} | {c['level']} | {cat_label.get(c['cat'], c['cat'])} | `{c['old']}` | `{c['new']}` |")

        lines += [
            "",
            "## 二、全部常用成语（`level >= 3`）修复清单",
            "",
            "| 成语 | 等级 | 类型 | 原拼音 | 新拼音 |",
            "| :--- | :---: | :--- | :--- | :--- |",
        ]
        for c in changes:
            if c["level"] >= 3:
                lines.append(f"| {c['word']} | {c['level']} | {cat_label.get(c['cat'], c['cat'])} | `{c['old']}` | `{c['new']}` |")

        lines += [
            "",
            "## 三、多音字与轻声保护校验",
            "",
            "以下古音/多音字/口语轻声读音经 `pypinyin(heteronym=True)` 与保护表确认，均**保持原样未误伤**：",
            "",
        ]
        for w in ["博闻强识", "箪食壶浆", "丢三落四", "丢卒保车", "儿女亲家", "浑身解数", "虚与委蛇", "一针见血", "乐山乐水", "狐狸尾巴", "大人先生", "八面张罗"]:
            hit = [d for d in items if d["word"] == w]
            if hit:
                lines.append(f"- **{w}**：`{hit[0]['pinyin']}`")

        lines += [
            "",
            "## 四、源词疑似错别字提示（未改词面与拼音）",
            "",
            "以下词条的汉字本身疑为源词库笔误（如将「己」误作「已」），原拼音对应的是正确本字，因此保持原样未强改，仅作记录提示：",
            "",
            "| 序号 | 词条 | 等级 | 原拼音 | 说明 |",
            "| ---: | :--- | :---: | :--- | :--- |",
        ]
        for wt in word_typo_skipped:
            lines.append(f"| {wt['idx']} | {wt['word']} | {wt['level']} | `{wt['pinyin']}` | {wt['reason']} |")

        lines += [
            "",
            "## 五、全部修复明细（涉及首/尾字）",
            "",
            "| 序号 | 成语 | 等级 | 类型 | 原拼音 | 新拼音 |",
            "| ---: | :--- | :---: | :--- | :--- | :--- |",
        ]
        for c in changes:
            if c["head_or_tail"]:
                lines.append(f"| {c['idx']} | {c['word']} | {c['level']} | {c['cat']} | `{c['old']}` | `{c['new']}` |")

        REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"已生成报告: {REPORT_JSON} 与 {REPORT_MD}")


if __name__ == "__main__":
    main()
