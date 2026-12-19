#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
汇总分析 experiments/results/*.json（结合 data/idioms.json 与固定测试词库），
输出唯一真实数据来源：experiments/results/summary.json
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "experiments"
RESULTS_DIR = EXP_DIR / "results"
DATA_JSON = ROOT / "data" / "idioms.json"

sys.path.insert(0, str(ROOT / "tools"))
import auto_player as ap  # noqa: E402


def _betacf(a: float, b: float, x: float) -> float:
    maxit = 200
    eps = 3e-12
    fpmin = 1e-30
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_sf_two_sided(t_abs: float, df: float) -> float:
    x = df / (df + t_abs * t_abs)
    return betainc(df / 2.0, 0.5, x)


def t_crit_95(df: float) -> float:
    lo, hi = 0.0, 20.0
    while t_sf_two_sided(hi, df) > 0.05:
        hi *= 2.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if t_sf_two_sided(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def welch_test(a: List[float], b: List[float]) -> dict:
    n1, n2 = len(a), len(b)
    m1, m2 = statistics.mean(a), statistics.mean(b)
    v1, v2 = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(v1 / n1 + v2 / n2)
    diff = m1 - m2
    if se == 0.0:
        return {"diff": r2(diff), "welch_t": 0.0, "welch_df": float(n1 + n2 - 2), "welch_p": 1.0, "ci95": [r2(diff), r2(diff)]}
    t_val = diff / se
    df = (v1 / n1 + v2 / n2) ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    p_val = t_sf_two_sided(abs(t_val), df)
    tc = t_crit_95(df)
    return {
        "diff": r2(diff),
        "welch_t": round(t_val, 3),
        "welch_df": round(df, 1),
        "welch_p": round(p_val, 4),
        "ci95": [r2(diff - tc * se), r2(diff + tc * se)],
    }


def holm_adjust(items: List[Tuple[str, float]]) -> Dict[str, float]:
    ordered = sorted(items, key=lambda kv: kv[1])
    m = len(ordered)
    out: Dict[str, float] = {}
    prev = 0.0
    for idx, (label, p_val) in enumerate(ordered):
        adj = min(1.0, max(prev, p_val * (m - idx)))
        prev = adj
        out[label] = round(adj, 4)
    return out

VOCAB_SPECS = [
    ("vocab_600_s42", EXP_DIR / "vocab_600_s42.txt", 50, (1, 10), (11, 35), (36, 50)),
    ("vocab_600_s101", EXP_DIR / "vocab_600_s101.txt", 50, (1, 10), (11, 35), (36, 50)),
    ("vocab_1000_s42", EXP_DIR / "vocab_1000_s42.txt", 50, (1, 10), (11, 35), (36, 50)),
]
PROGRAMS = ["ours", "static_freq", "prob_weighted", "prob_greedy"]
PROGRAM_LABELS = {
    "ours": "完整自适应系统（ours）",
    "static_freq": "消融对照 · 仅常用词分级无学习（static_freq）",
    "prob_weighted": "普通程序 A · 按可接概率加权（prob_weighted）",
    "prob_greedy": "普通程序 B · 最大可接概率贪心（prob_greedy）",
}


def r2(x: float) -> float:
    return round(float(x), 2)


def r4(x: float) -> float:
    return round(float(x), 4)


def stats_of(vals: List[float]) -> dict:
    if not vals:
        return {"n": 0, "mean": 0.0, "median": 0.0, "std": 0.0, "min": 0, "max": 0, "sum": 0}
    std = statistics.stdev(vals) if len(vals) >= 2 else 0.0
    return {
        "n": len(vals),
        "mean": r2(statistics.mean(vals)),
        "median": r2(statistics.median(vals)),
        "std": r2(std),
        "min": int(min(vals)) if all(float(v).is_integer() for v in vals) else r2(min(vals)),
        "max": int(max(vals)) if all(float(v).is_integer() for v in vals) else r2(max(vals)),
        "sum": int(sum(vals)) if all(float(v).is_integer() for v in vals) else r2(sum(vals)),
    }


def pct(num: float, den: float) -> float:
    return r2(100.0 * num / den) if den else 0.0


def percentile(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(round(q * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def shannon_entropy_bits(counter: collections.Counter) -> float:
    tot = sum(counter.values())
    if tot <= 0:
        return 0.0
    h = 0.0
    for c in counter.values():
        p = c / tot
        h -= p * math.log2(p)
    return r4(h)


def analyze_vocab(vocab_path: Path, ref: ap.ReferenceDict) -> Tuple[dict, Dict[str, int]]:
    matcher = ap.VocabMatcher.from_file(vocab_path, ref_dict=ref, seed=0)
    common_cnt = sum(1 for e in matcher.entries if e.level >= 3)
    rare_cnt = sum(1 for e in matcher.entries if e.level < 3)
    start_counts = {s: len(lst) for s, lst in matcher.by_syl.items()}
    top5 = sorted(start_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    info = {
        "file": str(vocab_path.relative_to(ROOT)),
        "loaded": matcher.stats.loaded,
        "common_level_ge3": common_cnt,
        "rare_level_lt3": rare_cnt,
        "covered_syls": matcher.stats.covered_syls,
        "covered_syls_pct_of_391": pct(matcher.stats.covered_syls, 391),
        "yi_start_count": start_counts.get("yi", 0),
        "top_5_start_syls": [{"syl": s, "count": c} for s, c in top5],
    }
    return info, start_counts


def analyze_run(
    raw: dict,
    ref: ap.ReferenceDict,
    vocab_start_counts: Dict[str, int],
    early_rng: Tuple[int, int],
    mid_rng: Tuple[int, int],
    late_rng: Tuple[int, int],
) -> dict:
    rounds = raw["rounds"]
    chain_list = [r["total_chain_rows"] for r in rounds]
    moves_list = [r["player_moves"] for r in rounds]
    outcomes = collections.Counter(r["outcome"] for r in rounds)

    def slice_rng(vals: List[int], rng: Tuple[int, int]) -> List[int]:
        lo, hi = rng
        return [vals[i - 1] for i in range(lo, min(hi, len(vals)) + 1)]

    early_chain = slice_rng(chain_list, early_rng)
    mid_chain = slice_rng(chain_list, mid_rng)
    late_chain = slice_rng(chain_list, late_rng)
    early_moves = slice_rng(moves_list, early_rng)
    mid_moves = slice_rng(moves_list, mid_rng)
    late_moves = slice_rng(moves_list, late_rng)

    ec_mean = statistics.mean(early_chain) if early_chain else 0.0
    lc_mean = statistics.mean(late_chain) if late_chain else 0.0
    em_mean = statistics.mean(early_moves) if early_moves else 0.0
    lm_mean = statistics.mean(late_moves) if late_moves else 0.0

    # 机器人出词质量（来自 MoveRecord.req_word；不包含 user_vocab_empty 局的最后一条致卡机器人词）
    bot_words_all: List[str] = []
    bot_words_matched = 0
    bot_levels: List[int] = []
    bot_common_cnt = 0
    bot_level0_cnt = 0
    bot_start_syls = collections.Counter()
    bot_end_syls = collections.Counter()
    per_round_distinct_start: List[int] = []
    per_round_distinct_end: List[int] = []
    per_round_bot_obs: List[int] = []
    missing_final_bot_turns = 0

    stuck_syls = collections.Counter()
    stuck_zero_in_vocab = 0
    stuck_exhausted_in_round = 0

    for r in rounds:
        if r["outcome"] == "user_vocab_empty":
            missing_final_bot_turns += 1
            ss = r.get("stuck_syl", "")
            if ss:
                stuck_syls[ss] += 1
                if vocab_start_counts.get(ss, 0) == 0:
                    stuck_zero_in_vocab += 1
                else:
                    stuck_exhausted_in_round += 1
        r_starts = set()
        r_ends = set()
        r_obs = 0
        for mv in r["moves"]:
            rw = mv.get("req_word", "")
            if not rw:
                continue
            r_obs += 1
            bot_words_all.append(rw)
            info = ref.lookup(rw)
            if info is not None:
                bot_words_matched += 1
                bot_levels.append(info.level)
                if info.level >= 3:
                    bot_common_cnt += 1
                if info.level == 0:
                    bot_level0_cnt += 1
                bot_start_syls[info.first_syl] += 1
                bot_end_syls[info.last_syl] += 1
                r_starts.add(info.first_syl)
                r_ends.add(info.last_syl)
        per_round_bot_obs.append(r_obs)
        per_round_distinct_start.append(len(r_starts))
        per_round_distinct_end.append(len(r_ends))

    total_obs = len(bot_words_all)
    unique_bot_words = len(set(bot_words_all))
    yi_end_cnt = bot_end_syls.get("yi", 0)
    total_stuck_rounds = sum(stuck_syls.values())

    # 校验 total_chain_rows 与 player_moves 对应关系
    invariants_ok = True
    for r in rounds:
        if r["outcome"] in ("user_vocab_empty", "max_steps") and r["total_chain_rows"] != 2 * r["player_moves"]:
            invariants_ok = False
        if r["outcome"] == "bot_stuck" and r["total_chain_rows"] != 2 * r["player_moves"] - 1:
            invariants_ok = False

    react_list = [float(x) for x in raw["react_ms_list"]]
    sorted_rt = sorted(react_list)
    under_500 = sum(1 for x in react_list if x < 500.0)

    return {
        "account": raw["account"],
        "url": raw["url"],
        "vocab_loaded": raw["vocab_loaded"],
        "vocab_covered_syls": raw["vocab_covered_syls"],
        "rounds_completed": raw["rounds_completed"],
        "stopped_early": raw.get("stopped_early", False),
        "invariants_ok": invariants_ok,
        "outcome_counts": dict(outcomes),
        "total_chain_rows": {
            **stats_of(chain_list),
            "rounds": chain_list,
            "early": {"range": f"{early_rng[0]}-{early_rng[1]}", **stats_of(early_chain)},
            "mid": {"range": f"{mid_rng[0]}-{mid_rng[1]}", **stats_of(mid_chain)},
            "late": {"range": f"{late_rng[0]}-{late_rng[1]}", **stats_of(late_chain)},
            "late_minus_early": r2(lc_mean - ec_mean),
            "late_over_early_pct": pct(lc_mean - ec_mean, ec_mean),
            "late_over_early_ratio": r2(lc_mean / ec_mean) if ec_mean else 0.0,
        },
        "player_moves": {
            **stats_of(moves_list),
            "rounds": moves_list,
            "early": {"range": f"{early_rng[0]}-{early_rng[1]}", **stats_of(early_moves)},
            "mid": {"range": f"{mid_rng[0]}-{mid_rng[1]}", **stats_of(mid_moves)},
            "late": {"range": f"{late_rng[0]}-{late_rng[1]}", **stats_of(late_moves)},
            "late_minus_early": r2(lm_mean - em_mean),
            "late_over_early_pct": pct(lm_mean - em_mean, em_mean),
            "late_over_early_ratio": r2(lm_mean / em_mean) if em_mean else 0.0,
        },
        "bot_quality": {
            "total_bot_words_observed": total_obs,
            "matched_in_idioms_json": bot_words_matched,
            "unrecorded_final_bot_turns_on_stuck": missing_final_bot_turns,
            "unique_bot_words": unique_bot_words,
            "unique_bot_word_ratio_pct": pct(unique_bot_words, total_obs),
            "common_level_ge3_count": bot_common_cnt,
            "common_level_ge3_pct": pct(bot_common_cnt, bot_words_matched),
            "rare_level0_count": bot_level0_cnt,
            "rare_level0_pct": pct(bot_level0_cnt, bot_words_matched),
            "avg_level": r2(statistics.mean(bot_levels)) if bot_levels else 0.0,
            "median_level": r2(statistics.median(bot_levels)) if bot_levels else 0.0,
            "avg_distinct_bot_start_syls_per_round": r2(statistics.mean(per_round_distinct_start)) if per_round_distinct_start else 0.0,
            "avg_distinct_bot_end_syls_per_round": r2(statistics.mean(per_round_distinct_end)) if per_round_distinct_end else 0.0,
            "total_distinct_bot_start_syls": len(bot_start_syls),
            "total_distinct_bot_end_syls": len(bot_end_syls),
            "end_syl_entropy_bits": shannon_entropy_bits(bot_end_syls),
            "yi_end_count": yi_end_cnt,
            "yi_end_pct": pct(yi_end_cnt, bot_words_matched),
            "top_bot_start_syls": [
                {"syl": s, "count": c, "pct": pct(c, bot_words_matched)}
                for s, c in bot_start_syls.most_common(8)
            ],
            "top_bot_end_syls": [
                {"syl": s, "count": c, "pct": pct(c, bot_words_matched)}
                for s, c in bot_end_syls.most_common(8)
            ],
            "stuck_analysis": {
                "total_stuck_rounds": total_stuck_rounds,
                "stuck_zero_in_vocab": stuck_zero_in_vocab,
                "stuck_exhausted_in_round": stuck_exhausted_in_round,
                "top_stuck_syls": [
                    {
                        "syl": s,
                        "count": c,
                        "pct_of_stuck": pct(c, total_stuck_rounds),
                        "vocab_count_for_syl": vocab_start_counts.get(s, 0),
                    }
                    for s, c in stuck_syls.most_common(10)
                ],
            },
        },
        "auto_player_perf": {
            "total_moves": len(react_list),
            "min_react_ms": r2(min(react_list)) if react_list else 0.0,
            "avg_react_ms": r2(statistics.mean(react_list)) if react_list else 0.0,
            "median_react_ms": r2(statistics.median(react_list)) if react_list else 0.0,
            "p95_react_ms": r2(percentile(sorted_rt, 0.95)),
            "p99_react_ms": r2(percentile(sorted_rt, 0.99)),
            "max_react_ms": r2(max(react_list)) if react_list else 0.0,
            "moves_under_500ms": under_500,
            "moves_ge_500ms": len(react_list) - under_500,
            "pct_under_500ms": pct(under_500, len(react_list)),
        },
    }


def make_comparison(ours: dict, base: dict, metric: str, segment: str = "all") -> dict:
    if segment == "all":
        o_m = ours[metric]["mean"]
        b_m = base[metric]["mean"]
    else:
        o_m = ours[metric][segment]["mean"]
        b_m = base[metric][segment]["mean"]
    return {
        "ours_mean": o_m,
        "base_mean": b_m,
        "diff": r2(o_m - b_m),
        "ratio": r2(o_m / b_m) if b_m else 0.0,
        "gain_pct": pct(o_m - b_m, b_m),
    }


def main() -> int:
    ref = ap.ReferenceDict.from_idioms_json(DATA_JSON)
    raw_dict_doc = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    raw_idioms = raw_dict_doc.get("idioms", [])
    raw_syls = set()
    raw_start_syls = set()
    yi_common = 0
    yi_rare = 0
    suan_total = 0
    for it in raw_idioms:
        py_parts = str(it.get("pinyin", "")).strip().split()
        if not py_parts:
            continue
        s0, _ = ap.parse_syllable(py_parts[0])
        s_end, _ = ap.parse_syllable(py_parts[-1])
        raw_start_syls.add(s0)
        raw_syls.add(s0)
        raw_syls.add(s_end)
        if s0 == "yi":
            if int(it.get("level", 0)) >= 3:
                yi_common += 1
            else:
                yi_rare += 1
        elif s0 == "suan":
            suan_total += 1

    manifest_path = RESULTS_DIR / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    summary = {
        "methodology": {
            "data_source_dict": "data/idioms.json",
            "dict_raw_entries": len(raw_idioms),
            "dict_raw_common_level_ge3": int(raw_dict_doc.get("meta", {}).get("common_count", 0)),
            "dict_syls": len(raw_syls),
            "dict_start_syls": len(raw_start_syls),
            "dict_yi_start_count": {"total": yi_common + yi_rare, "common_level_ge3": yi_common, "rare_level_lt3": yi_rare},
            "dict_suan_start_count": suan_total,
            "dict_dedup_entries": len(ref.entries),
            "dict_common_level_ge3": sum(1 for v in ref.entries.values() if v.level >= 3),
            "programs": PROGRAM_LABELS,
            "auto_player_args": {
                "mode": "study",
                "allow_tone": True,
                "interval": 0,
                "round_delay": manifest.get("round_delay", 0.05),
                "on_stuck": "giveup",
                "headless": True,
                "max_steps": manifest.get("max_steps", 200),
                "seed": manifest.get("seed", 2026),
                "workers": manifest.get("workers", 4),
            },
            "std_definition": "sample standard deviation (ddof=1)",
            "welch_correction_note": (
                "welch_p 为两尾未校正 Welch t 检验 p 值；"
                "welch_p_holm_9 为 9 项分数据集 ours vs baseline 检验的 Holm-Bonferroni 校正值；"
                "welch_p_holm_3 为 3 项合并 35 局 ours vs baseline 检验的 Holm-Bonferroni 校正值。"
            ),
            "bot_quality_caveat": (
                "机器人出词质量基于 auto_player.py 输出的 MoveRecord.req_word（每手玩家作答前网页机器人给出的词）。"
                "在 outcome='user_vocab_empty' 的回合中，导致玩家无词可接的最后一条机器人词仅记录了 round.stuck_syl / stuck_tone，"
                "未写入 MoveRecord.req_word，因此 bot_quality 覆盖的是所有引出下一玩家回合的机器人出词。"
            ),
        },
        "vocabs": {},
        "datasets": {},
        "pooled_across_all_datasets": {},
        "overall_auto_player_perf": {},
    }

    pooled_react: List[float] = []
    turn1_react: List[float] = []
    turn2plus_react: List[float] = []
    all_wait_ms: List[float] = []
    all_total_ms: List[float] = []
    raw_sha_map: Dict[str, str] = {}
    logged_elapsed_map: Dict[str, float | None] = {}
    pooled_chain_by_prog = {p: [] for p in PROGRAMS}
    pooled_moves_by_prog = {p: [] for p in PROGRAMS}
    pooled_bot_common_num = {p: 0 for p in PROGRAMS}
    pooled_bot_common_den = {p: 0 for p in PROGRAMS}
    pooled_bot_lv0_num = {p: 0 for p in PROGRAMS}
    pooled_bot_levels = {p: [] for p in PROGRAMS}
    pooled_bot_yi_num = {p: 0 for p in PROGRAMS}
    pooled_bot_end_syls = {p: collections.Counter() for p in PROGRAMS}
    pooled_stuck_zero = {p: 0 for p in PROGRAMS}
    pooled_stuck_exh = {p: 0 for p in PROGRAMS}
    pooled_outcomes = {p: collections.Counter() for p in PROGRAMS}
    pooled_per_round_distinct_end = {p: [] for p in PROGRAMS}
    raw_p9_items: List[Tuple[str, float]] = []

    for vocab_tag, vocab_path, expected_rounds, early_rng, mid_rng, late_rng in VOCAB_SPECS:
        v_info, v_starts = analyze_vocab(vocab_path, ref)
        summary["vocabs"][vocab_tag] = v_info

        ds_progs = {}
        for prog in PROGRAMS:
            fpath = RESULTS_DIR / f"{vocab_tag}__{prog}.json"
            raw_bytes = fpath.read_bytes()
            raw_sha_map[fpath.name] = hashlib.sha256(raw_bytes).hexdigest()[:16]
            raw = json.loads(raw_bytes.decode("utf-8"))
            log_path = RESULTS_DIR / "logs" / f"{vocab_tag}__{prog}.log"
            elapsed_val: float | None = None
            if log_path.is_file():
                m_el = re.search(r"(?m)^ELAPSED_S:\s*([0-9.]+)\s*$", log_path.read_text(encoding="utf-8", errors="replace"))
                if m_el:
                    elapsed_val = float(m_el.group(1))
            logged_elapsed_map[f"{vocab_tag}__{prog}"] = elapsed_val

            assert raw["rounds_completed"] == expected_rounds, (
                f"{fpath}: 期望 {expected_rounds} 局，实际 {raw['rounds_completed']}"
            )
            res = analyze_run(raw, ref, v_starts, early_rng, mid_rng, late_rng)
            ds_progs[prog] = res

            pooled_react.extend(float(x) for x in raw["react_ms_list"])
            pooled_chain_by_prog[prog].extend(res["total_chain_rows"]["rounds"])
            pooled_moves_by_prog[prog].extend(res["player_moves"]["rounds"])
            pooled_bot_common_num[prog] += res["bot_quality"]["common_level_ge3_count"]
            pooled_bot_common_den[prog] += res["bot_quality"]["matched_in_idioms_json"]
            pooled_bot_lv0_num[prog] += res["bot_quality"]["rare_level0_count"]
            pooled_bot_yi_num[prog] += res["bot_quality"]["yi_end_count"]
            pooled_stuck_zero[prog] += res["bot_quality"]["stuck_analysis"]["stuck_zero_in_vocab"]
            pooled_stuck_exh[prog] += res["bot_quality"]["stuck_analysis"]["stuck_exhausted_in_round"]
            pooled_outcomes[prog].update(res["outcome_counts"])
            for r in raw["rounds"]:
                r_ends = set()
                for mv in r["moves"]:
                    rt = float(mv["react_ms"])
                    if int(mv["turn_no"]) == 1:
                        turn1_react.append(rt)
                    else:
                        turn2plus_react.append(rt)
                    all_wait_ms.append(float(mv["wait_ms"]))
                    all_total_ms.append(float(mv["total_ms"]))
                    rw = mv.get("req_word", "")
                    if not rw:
                        continue
                    inf = ref.lookup(rw)
                    if inf is not None:
                        pooled_bot_levels[prog].append(inf.level)
                        pooled_bot_end_syls[prog][inf.last_syl] += 1
                        r_ends.add(inf.last_syl)
                pooled_per_round_distinct_end[prog].append(len(r_ends))

        # 相对提升、Welch 检验与消融分解
        ours = ds_progs["ours"]
        ours_rounds = [float(x) for x in ours["total_chain_rows"]["rounds"]]
        comparisons = {}
        for base in ("prob_weighted", "prob_greedy", "static_freq"):
            base_rounds = [float(x) for x in ds_progs[base]["total_chain_rows"]["rounds"]]
            comp_chain = make_comparison(ours, ds_progs[base], "total_chain_rows", "all")
            w_res = welch_test(ours_rounds, base_rounds)
            exact_gain = pct(sum(ours_rounds) - sum(base_rounds), sum(base_rounds))
            comp_chain.update({
                "exact_gain_pct": exact_gain,
                "welch_t": w_res["welch_t"],
                "welch_df": w_res["welch_df"],
                "welch_p": w_res["welch_p"],
                "ci95": w_res["ci95"],
            })
            raw_p9_items.append((f"{vocab_tag}:ours_vs_{base}", w_res["welch_p"]))
            comparisons[f"ours_vs_{base}"] = {
                "total_chain_rows": comp_chain,
                "player_moves": make_comparison(ours, ds_progs[base], "player_moves", "all"),
                "total_chain_rows_late": make_comparison(ours, ds_progs[base], "total_chain_rows", "late"),
                "player_moves_late": make_comparison(ours, ds_progs[base], "player_moves", "late"),
            }

        sf_rounds = [float(x) for x in ds_progs["static_freq"]["total_chain_rows"]["rounds"]]
        pw_rounds = [float(x) for x in ds_progs["prob_weighted"]["total_chain_rows"]["rounds"]]
        w_sf_pw = welch_test(sf_rounds, pw_rounds)
        sf_vs_pw = {
            "total_chain_rows": {
                "static_mean": ds_progs["static_freq"]["total_chain_rows"]["mean"],
                "base_mean": ds_progs["prob_weighted"]["total_chain_rows"]["mean"],
                "diff": r2(ds_progs["static_freq"]["total_chain_rows"]["mean"] - ds_progs["prob_weighted"]["total_chain_rows"]["mean"]),
                "gain_pct": pct(
                    ds_progs["static_freq"]["total_chain_rows"]["mean"] - ds_progs["prob_weighted"]["total_chain_rows"]["mean"],
                    ds_progs["prob_weighted"]["total_chain_rows"]["mean"],
                ),
                "exact_gain_pct": pct(sum(sf_rounds) - sum(pw_rounds), sum(pw_rounds)),
                "welch_t": w_sf_pw["welch_t"],
                "welch_df": w_sf_pw["welch_df"],
                "welch_p": w_sf_pw["welch_p"],
                "ci95": w_sf_pw["ci95"],
            }
        }

        e_lo, e_hi = early_rng
        l_lo, l_hi = late_rng
        early_slice = ours_rounds[e_lo - 1:e_hi]
        late_slice = ours_rounds[l_lo - 1:l_hi]
        w_le = welch_test(late_slice, early_slice)
        ours_le = {
            "early_range": f"{e_lo}-{e_hi}",
            "late_range": f"{l_lo}-{l_hi}",
            "early_mean": r2(statistics.mean(early_slice)),
            "late_mean": r2(statistics.mean(late_slice)),
            **w_le,
        }

        def ablate(metric: str, base_name: str) -> dict:
            b = ds_progs[base_name][metric]["mean"]
            s = ds_progs["static_freq"][metric]["mean"]
            o = ds_progs["ours"][metric]["mean"]
            tot = o - b
            sg = s - b
            lg = o - s
            res_ab = {
                "base": base_name,
                "base_mean": b,
                "static_freq_mean": s,
                "ours_mean": o,
                "total_gain": r2(tot),
                "static_freq_gain": r2(sg),
                "online_learning_gain": r2(lg),
                "static_share_pct": pct(sg, tot) if tot else 0.0,
                "learning_share_pct": pct(lg, tot) if tot else 0.0,
            }
            b_sum = ds_progs[base_name][metric]["sum"]
            s_sum = ds_progs["static_freq"][metric]["sum"]
            o_sum = ds_progs["ours"][metric]["sum"]
            if o_sum != b_sum:
                res_ab["exact_static_share_pct"] = pct(s_sum - b_sum, o_sum - b_sum)
                res_ab["exact_learning_share_pct"] = pct(o_sum - s_sum, o_sum - b_sum)
            else:
                res_ab["exact_static_share_pct"] = 0.0
                res_ab["exact_learning_share_pct"] = 0.0
            return res_ab

        summary["datasets"][vocab_tag] = {
            "rounds_per_program": expected_rounds,
            "early_range": f"{early_rng[0]}-{early_rng[1]}",
            "mid_range": f"{mid_rng[0]}-{mid_rng[1]}",
            "late_range": f"{late_rng[0]}-{late_rng[1]}",
            "programs": ds_progs,
            "comparisons": comparisons,
            "static_freq_vs_prob_weighted": sf_vs_pw,
            "ours_late_vs_early_welch": ours_le,
            "ablation_from_prob_weighted": {
                "total_chain_rows": ablate("total_chain_rows", "prob_weighted"),
                "player_moves": ablate("player_moves", "prob_weighted"),
            },
            "ablation_from_prob_greedy": {
                "total_chain_rows": ablate("total_chain_rows", "prob_greedy"),
                "player_moves": ablate("player_moves", "prob_greedy"),
            },
        }

    holm9 = holm_adjust(raw_p9_items)
    for key, adj_p in holm9.items():
        vt, cmp_name = key.split(":", 1)
        summary["datasets"][vt]["comparisons"][cmp_name]["total_chain_rows"]["welch_p_holm_9"] = adj_p

    # 跨 3 组词库合计（共 35 局/程序）
    pooled_progs = {}
    macro_means = {}
    for prog in PROGRAMS:
        cs = pooled_chain_by_prog[prog]
        ms = pooled_moves_by_prog[prog]
        den = pooled_bot_common_den[prog]
        st_tot = pooled_stuck_zero[prog] + pooled_stuck_exh[prog]
        macro_means[prog] = r2(statistics.mean(
            summary["datasets"][vt]["programs"][prog]["total_chain_rows"]["mean"]
            for vt, *_ in VOCAB_SPECS
        ))
        pooled_progs[prog] = {
            "total_chain_rows": stats_of(cs),
            "player_moves": stats_of(ms),
            "outcome_counts": dict(pooled_outcomes[prog]),
            "bot_matched_words": den,
            "bot_common_level_ge3_pct": pct(pooled_bot_common_num[prog], den),
            "bot_rare_level0_pct": pct(pooled_bot_lv0_num[prog], den),
            "bot_avg_level": r2(statistics.mean(pooled_bot_levels[prog])) if pooled_bot_levels[prog] else 0.0,
            "bot_yi_end_pct": pct(pooled_bot_yi_num[prog], den),
            "bot_end_syl_entropy_bits": shannon_entropy_bits(pooled_bot_end_syls[prog]),
            "avg_distinct_bot_end_syls_per_round": r2(statistics.mean(pooled_per_round_distinct_end[prog])),
            "stuck_zero_in_vocab": pooled_stuck_zero[prog],
            "stuck_exhausted_in_round": pooled_stuck_exh[prog],
            "stuck_exhausted_pct": pct(pooled_stuck_exh[prog], st_tot),
        }

    pooled_comp = {}
    raw_p3_items: List[Tuple[str, float]] = []
    ours_all = [float(x) for x in pooled_chain_by_prog["ours"]]
    for base in ("prob_weighted", "prob_greedy", "static_freq"):
        base_all = [float(x) for x in pooled_chain_by_prog[base]]
        w_p = welch_test(ours_all, base_all)
        raw_p3_items.append((f"ours_vs_{base}", w_p["welch_p"]))
        o_c = pooled_progs["ours"]["total_chain_rows"]["mean"]
        b_c = pooled_progs[base]["total_chain_rows"]["mean"]
        o_m = pooled_progs["ours"]["player_moves"]["mean"]
        b_m = pooled_progs[base]["player_moves"]["mean"]
        pooled_comp[f"ours_vs_{base}"] = {
            "total_chain_rows": {
                "ours_mean": o_c,
                "base_mean": b_c,
                "diff": r2(o_c - b_c),
                "ratio": r2(o_c / b_c) if b_c else 0.0,
                "gain_pct": pct(o_c - b_c, b_c),
                "exact_gain_pct": pct(sum(ours_all) - sum(base_all), sum(base_all)),
                "welch_t": w_p["welch_t"],
                "welch_df": w_p["welch_df"],
                "welch_p": w_p["welch_p"],
                "ci95": w_p["ci95"],
            },
            "player_moves": {
                "ours_mean": o_m,
                "base_mean": b_m,
                "diff": r2(o_m - b_m),
                "ratio": r2(o_m / b_m) if b_m else 0.0,
                "gain_pct": pct(o_m - b_m, b_m),
            },
        }
    holm3 = holm_adjust(raw_p3_items)
    for cmp_name, adj_p in holm3.items():
        pooled_comp[cmp_name]["total_chain_rows"]["welch_p_holm_3"] = adj_p

    def pooled_ablate(metric: str) -> dict:
        b = pooled_progs["prob_weighted"][metric]["mean"]
        s = pooled_progs["static_freq"][metric]["mean"]
        o = pooled_progs["ours"][metric]["mean"]
        tot = o - b
        sg = s - b
        lg = o - s
        b_sum = pooled_progs["prob_weighted"][metric]["sum"]
        s_sum = pooled_progs["static_freq"][metric]["sum"]
        o_sum = pooled_progs["ours"][metric]["sum"]
        return {
            "base_mean": b,
            "static_freq_mean": s,
            "ours_mean": o,
            "total_gain": r2(tot),
            "static_freq_gain": r2(sg),
            "online_learning_gain": r2(lg),
            "static_share_pct": pct(sg, tot) if tot else 0.0,
            "learning_share_pct": pct(lg, tot) if tot else 0.0,
            "exact_static_share_pct": pct(s_sum - b_sum, o_sum - b_sum) if o_sum != b_sum else 0.0,
            "exact_learning_share_pct": pct(o_sum - s_sum, o_sum - b_sum) if o_sum != b_sum else 0.0,
        }

    sf_all = [float(x) for x in pooled_chain_by_prog["static_freq"]]
    pw_all = [float(x) for x in pooled_chain_by_prog["prob_weighted"]]
    w_pooled_sf_pw = welch_test(sf_all, pw_all)
    summary["pooled_across_all_datasets"] = {
        "total_rounds_per_program": sum(spec[2] for spec in VOCAB_SPECS),
        "equal_weight_dataset_macro_means": macro_means,
        "programs": pooled_progs,
        "comparisons": pooled_comp,
        "ablation_from_prob_weighted": {
            "total_chain_rows": pooled_ablate("total_chain_rows"),
            "player_moves": pooled_ablate("player_moves"),
        },
        "static_freq_vs_prob_weighted": {
            "total_chain_rows": {
                "static_mean": pooled_progs["static_freq"]["total_chain_rows"]["mean"],
                "base_mean": pooled_progs["prob_weighted"]["total_chain_rows"]["mean"],
                "diff": r2(pooled_progs["static_freq"]["total_chain_rows"]["mean"] - pooled_progs["prob_weighted"]["total_chain_rows"]["mean"]),
                "gain_pct": pct(
                    pooled_progs["static_freq"]["total_chain_rows"]["mean"] - pooled_progs["prob_weighted"]["total_chain_rows"]["mean"],
                    pooled_progs["prob_weighted"]["total_chain_rows"]["mean"],
                ),
                "exact_gain_pct": pct(sum(sf_all) - sum(pw_all), sum(pw_all)),
                "welch_t": w_pooled_sf_pw["welch_t"],
                "welch_df": w_pooled_sf_pw["welch_df"],
                "welch_p": w_pooled_sf_pw["welch_p"],
                "ci95": w_pooled_sf_pw["ci95"],
            }
        },
    }

    sorted_all_rt = sorted(pooled_react)
    under_500_all = sum(1 for x in pooled_react if x < 500.0)
    summary["overall_auto_player_perf"] = {
        "total_runs": 12,
        "total_rounds": sum(spec[2] for spec in VOCAB_SPECS) * len(PROGRAMS),
        "total_moves": len(pooled_react),
        "min_react_ms": r2(min(pooled_react)) if pooled_react else 0.0,
        "avg_react_ms": r2(statistics.mean(pooled_react)) if pooled_react else 0.0,
        "median_react_ms": r2(statistics.median(pooled_react)) if pooled_react else 0.0,
        "p95_react_ms": r2(percentile(sorted_all_rt, 0.95)),
        "p99_react_ms": r2(percentile(sorted_all_rt, 0.99)),
        "max_react_ms": r2(max(pooled_react)) if pooled_react else 0.0,
        "moves_under_500ms": under_500_all,
        "moves_ge_500ms": len(pooled_react) - under_500_all,
        "pct_under_500ms": pct(under_500_all, len(pooled_react)),
        "turn1_count": len(turn1_react),
        "turn1_min_react_ms": r2(min(turn1_react)) if turn1_react else 0.0,
        "turn1_avg_react_ms": r2(statistics.mean(turn1_react)) if turn1_react else 0.0,
        "turn1_max_react_ms": r2(max(turn1_react)) if turn1_react else 0.0,
        "turn2plus_count": len(turn2plus_react),
        "turn2plus_min_react_ms": r2(min(turn2plus_react)) if turn2plus_react else 0.0,
        "turn2plus_avg_react_ms": r2(statistics.mean(turn2plus_react)) if turn2plus_react else 0.0,
        "turn2plus_max_react_ms": r2(max(turn2plus_react)) if turn2plus_react else 0.0,
        "wait_ms_min": r2(min(all_wait_ms)) if all_wait_ms else 0.0,
        "wait_ms_max": r2(max(all_wait_ms)) if all_wait_ms else 0.0,
        "total_ms_avg": r2(statistics.mean(all_total_ms)) if all_total_ms else 0.0,
        "total_ms_max": r2(max(all_total_ms)) if all_total_ms else 0.0,
        "total_elapsed_s": manifest.get("total_elapsed_s"),
        "logged_job_elapsed_s": dict(sorted(logged_elapsed_map.items())),
        "raw_json_sha256_prefix16": dict(sorted(raw_sha_map.items())),
    }

    out_path = RESULTS_DIR / "summary.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[完成] 已写入 {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
