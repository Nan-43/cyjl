#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动化接龙测试程序（tools/auto_player.py 与 tools/auto_player_gui.py）的单元测试与真实浏览器端到端验证。
注意：端到端测试固定使用本地 dist/index.html（file://），不触碰线上 Cloudflare 账号或 D1 数据库。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import auto_player as ap  # noqa: E402
import auto_player_gui  # noqa: E402


fail = 0


def check(name: str, cond: bool, extra: str = "") -> None:
    global fail
    mark = "✓" if cond else "✗"
    print(f"  {mark} {name}" + (f"  ({extra})" if extra else ""))
    if not cond:
        fail += 1


def run_unit_tests() -> ap.ReferenceDict:
    print("\n[1] 拼音解析规则")
    check("ā -> (a, 1)", ap.parse_syllable("ā") == ("a", 1), str(ap.parse_syllable("ā")))
    check("guì -> (gui, 4)", ap.parse_syllable("guì") == ("gui", 4), str(ap.parse_syllable("guì")))
    check("lǜ -> (lv, 4)", ap.parse_syllable("lǜ") == ("lv", 4), str(ap.parse_syllable("lǜ")))
    check("lüè -> (lve, 4)", ap.parse_syllable("lüè") == ("lve", 4), str(ap.parse_syllable("lüè")))
    check("jǜ -> (ju, 4)", ap.parse_syllable("jǜ") == ("ju", 4), str(ap.parse_syllable("jǜ")))
    check("de -> (de, 5)", ap.parse_syllable("de") == ("de", 5), str(ap.parse_syllable("de")))
    check("yi1 -> (yi, 1)", ap.parse_syllable("yi1") == ("yi", 1), str(ap.parse_syllable("yi1")))

    print("\n[2] 参考词典与多种格式导入（txt / csv / json / admin导出）")
    ref_json = ap.ReferenceDict.from_idioms_json(ROOT / "data" / "idioms.json")
    ref_html = ap.ReferenceDict.from_html_file(ROOT / "dist" / "index.html")
    check(
        "data/idioms.json 与 dist/index.html 去标点后词数完全一致 (30859)",
        len(ref_json.entries) == len(ref_html.entries) and len(ref_json.entries) == 30859,
        f"{len(ref_json.entries)}/{len(ref_html.entries)}",
    )
    check("GUI 模块导入正常", callable(auto_player_gui.launch_gui))

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        txt_p = td / "vocab.txt"
        txt_p.write_text(
            "# 注释行\n一心一意\n一心一意\n万紫千红, 千军万马\n假词测试,yi1 yi1\n",
            encoding="utf-8",
        )
        m_txt = ap.VocabMatcher.from_file(txt_p, ref_dict=ref_html)
        check("TXT 导入去重并支持显式拼音", m_txt.stats.loaded == 4 and m_txt.stats.duplicates == 1, str(m_txt.stats))

        m_csv = ap.VocabMatcher.from_file(ROOT / "out" / "idioms_coded.csv", ref_dict=ref_html)
        check(
            "CSV 导入 idioms_coded.csv（30870 行去标点去重得 30859 条）",
            m_csv.stats.total_raw == 30870 and m_csv.stats.loaded == len(ref_html.entries),
            f"{m_csv.stats.loaded}/{m_csv.stats.total_raw}",
        )

        json_list_p = td / "list.json"
        json_list_p.write_text(json.dumps(["一心一意", "意气风发", "发扬光大"], ensure_ascii=False), encoding="utf-8")
        m_jl = ap.VocabMatcher.from_file(json_list_p, ref_dict=ref_html)
        check("JSON 纯字符串数组导入", m_jl.stats.loaded == 3)

        admin_export_p = td / "export.json"
        admin_export_p.write_text(
            json.dumps({
                "name": "测试",
                "known_idioms": [
                    {"word": "一心一意", "startSay": "yī", "endSay": "yì", "level": 9},
                    {"word": "自造词汇", "startSay": "zì", "endSay": "huì", "level": 0},
                ],
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        m_adm = ap.VocabMatcher.from_file(admin_export_p, ref_dict=ref_html)
        check("兼容 /admin 导出 JSON 格式", m_adm.stats.loaded == 2)

        sample_m = ap.VocabMatcher.from_file(TOOLS_DIR / "sample_vocab.txt", ref_dict=ref_html)
        check("sample_vocab.txt 载入 600 条", sample_m.stats.loaded == 600, str(sample_m.stats))

    print("\n[3] 规则筛选、去重与「多候选随机抽取」验证")
    yi_words = [w for w, r in ref_html.entries.items() if r.first_syl == "yi"][:40]
    m_rand = ap.VocabMatcher.from_raw_items([(w, None) for w in yi_words], ref_dict=ref_html)
    picks = set()
    cand_counts = set()
    for _ in range(30):
        e, cnt = m_rand.pick_next("yi", 1, True, set())
        if e:
            picks.add(e.word)
        cand_counts.add(cnt)
    check("yi 允许谐音候选数量等于 40", cand_counts == {40}, str(cand_counts))
    check("多词满足时随机选中多个不同词 (>=5 种)", len(picks) >= 5, f"抽中 {len(picks)} 种")

    strict_cands = m_rand.candidates("yi", 1, False, set())
    check("严格同调只选第 1 声", len(strict_cands) > 0 and all(e.first_tone == 1 for e in strict_cands), f"{len(strict_cands)} 条")
    light_cands = m_rand.candidates("yi", 5, False, set())
    check("第 5 声（轻声）在严格模式下不限调", len(light_cands) == 40)
    used_check = m_rand.candidates("yi", 1, True, set(yi_words[:39]))
    check("已使用过的词会被自动排除", len(used_check) == 1 and used_check[0].word == yi_words[39])
    return ref_html


def run_e2e_tests(ref_html: ap.ReferenceDict) -> None:
    local_html = ROOT / "dist" / "index.html"

    print("\n[4] 真实浏览器端到端 1：导入 sample_vocab.txt 极速连打 3 局（< 0.5s 反应）")
    sample_m = ap.VocabMatcher.from_file(TOOLS_DIR / "sample_vocab.txt", ref_dict=None)
    p1 = ap.WebAutoPlayer(
        matcher=sample_m,
        url=str(local_html),
        interval=0.0,
        round_delay=0.05,
        rounds=3,
        max_steps=15,
        account="自动测试员",
        on_stuck="giveup",
        headless=True,
        on_log=lambda s: print("   ", s),
    )
    rep1 = p1.run()
    check("3 局全部完成", rep1.rounds_completed == 3, f"completed={rep1.rounds_completed}")
    check("通过网页内嵌词典自动完成 600 词解析", sample_m.stats.loaded == 600 and rep1.vocab_loaded == 600)
    all_moves1 = [mv for r in rep1.rounds for mv in r.moves]
    check("3 局均真实从 DOM 读取并作答", len(all_moves1) >= 3, f"总作答 {len(all_moves1)} 手")
    check(
        "最高反应时间严格 < 500ms",
        len(all_moves1) > 0 and rep1.max_react_ms < 500.0,
        f"min={rep1.min_react_ms} avg={rep1.avg_react_ms} p95={rep1.p95_react_ms} max={rep1.max_react_ms} ms",
    )
    # 校验接龙音节合法性、同局无重复
    valid_links = True
    for r in rep1.rounds:
        seen_w = set()
        for mv in r.moves:
            if mv.chosen_word in seen_w:
                valid_links = False
            seen_w.add(mv.chosen_word)
            if mv.req_syl != "(开局)":
                info = ref_html.lookup(mv.chosen_word)
                if not info or info.first_syl != mv.req_syl:
                    valid_links = False
    check("每局每手接龙音节合法且同局无重复", valid_links)

    print("\n[5] 真实浏览器端到端 2：验证可配置作答间隔 (interval=0.35s)")
    # 使用全部常用词（约 7200 条，覆盖绝大多数音节）保证连续多步接龙
    commons = [w for w, r in ref_html.entries.items() if r.level >= 3]
    m_rich = ap.VocabMatcher.from_raw_items([(w, None) for w in commons], ref_dict=ref_html, seed=7)
    p2 = ap.WebAutoPlayer(
        matcher=m_rich,
        url=str(local_html),
        interval=0.35,
        rounds=1,
        max_steps=5,
        headless=True,
        on_log=lambda s: print("   ", s),
    )
    rep2 = p2.run()
    mvs2 = rep2.rounds[0].moves
    check("按最大步数打完 5 手", len(mvs2) == 5, f"实际 {len(mvs2)} 手")
    check("每手实测间隔 >= 330ms", all(m.wait_ms >= 330.0 for m in mvs2), str([m.wait_ms for m in mvs2]))
    check("纯反应耗时仍 < 500ms", rep2.max_react_ms < 500.0, f"max={rep2.max_react_ms} ms")

    print("\n[6] 真实浏览器端到端 3：严格同调模式验证")
    m_strict = ap.VocabMatcher.from_raw_items([(w, None) for w in commons], ref_dict=ref_html, seed=11)
    p3 = ap.WebAutoPlayer(
        matcher=m_strict,
        url=str(local_html),
        interval=0.0,
        rounds=1,
        max_steps=6,
        allow_tone=False,
        headless=True,
        on_log=lambda s: print("   ", s),
    )
    rep3 = p3.run()
    mvs3 = rep3.rounds[0].moves
    tone_ok = True
    for mv in mvs3:
        if mv.req_syl != "(开局)" and mv.req_tone not in (0, 5):
            info = ref_html.lookup(mv.chosen_word)
            if not info or info.first_syl != mv.req_syl or info.first_tone != mv.req_tone:
                tone_ok = False
    check("严格同调下每手声调完全吻合", len(mvs3) >= 2 and tone_ok, f"完成 {len(mvs3)} 手 | max_react={rep3.max_react_ms}ms")

    print("\n[7] 真实浏览器端到端 4：词库含词库外假词时自动跳过并秒级兜底重选")
    with tempfile.TemporaryDirectory() as tmp:
        bad_txt = Path(tmp) / "with_bad.txt"
        bad_txt.write_text("假词测试,yi1 yi1\n一心一意\n" + "\n".join(commons), encoding="utf-8")
        m_rej = ap.VocabMatcher.from_file(bad_txt, ref_dict=ref_html)

        # 确定性让第一次 pick_opening 先选中「假词测试」，验证网页报错后立即换「一心一意」继续
        class FirstFakeRng:
            def __init__(self):
                self.calls = 0

            def choice(self, seq):
                self.calls += 1
                if self.calls == 1:
                    for x in seq:
                        if x.word == "假词测试":
                            return x
                if self.calls == 2:
                    for x in seq:
                        if x.word == "一心一意":
                            return x
                return seq[0]

        m_rej.rng = FirstFakeRng()  # type: ignore[assignment]
        p4 = ap.WebAutoPlayer(
            matcher=m_rej,
            url=str(local_html),
            interval=0.0,
            rounds=1,
            max_steps=3,
            headless=True,
            on_log=lambda s: print("   ", s),
        )
        rep4 = p4.run()
        mvs4 = rep4.rounds[0].moves
        check("跳过假词后由一心一意成功开局并续接", len(mvs4) == 3 and mvs4[0].chosen_word == "一心一意", str([m.chosen_word for m in mvs4]))


if __name__ == "__main__":
    ref = run_unit_tests()
    run_e2e_tests(ref)
    print("\n全部通过" if fail == 0 else f"\n{fail} 项失败")
    raise SystemExit(1 if fail else 0)
