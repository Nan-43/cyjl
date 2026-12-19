#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从只读的 dist/index.html 构建 3 个受控基线/消融 HTML 变体：
1. experiments/baseline_prob_weighted.html  — 普通程序 A：按原始字典可接概率 G.rem[tail] 加权随机选词
2. experiments/baseline_prob_greedy.html    — 普通程序 B：严格贪心选择 G.rem[tail] 最大的候选（同分均匀随机）
3. experiments/baseline_static_freq.html    — 消融对照：保留 0-9 静态常用词分级与启发式，永久冻结玩家画像 PF

严格保证：
- dist/index.html 与 src/template.html 仅只读，绝不修改
- <script id="bundle"> (30,870 条成语)、DOM 结构、CSS、220ms botTimer、游戏规则 100% 一致
- 自动通过 Node VM 校验语法、DB.n、以及各变体的选词/画像行为
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_HTML = ROOT / "dist" / "index.html"
EXP_DIR = ROOT / "experiments"

BUNDLE_RE = re.compile(r'(<script id="bundle" type="application/json">)([\s\S]*?)(</script>)')
MAIN_SCRIPT_RE = re.compile(r'(<script>\r?\n/\* ---------------- 数据 ---------------- \*/)([\s\S]*?)(</script>)')


def replace_exact_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f"[{label}] 期望精确匹配 1 次，实际匹配 {cnt} 次：{old[:80]!r}")
    return text.replace(old, new, 1)


def replace_js_func(script: str, func_name: str, new_body: str, label: str) -> str:
    """精确替换顶层 function <name>(...) { ... }（按括号深度匹配）。"""
    pat = re.compile(rf'(?m)^function {re.escape(func_name)}\([^)]*\)\s*\{{')
    matches = list(pat.finditer(script))
    if len(matches) != 1:
        raise RuntimeError(f"[{label}] 顶层函数 {func_name} 期望匹配 1 次，实际 {len(matches)} 次")
    start = matches[0].start()
    brace_start = matches[0].end() - 1
    depth = 0
    i = brace_start
    n = len(script)
    in_str = None
    in_line_comment = False
    in_block_comment = False
    while i < n:
        ch = script[i]
        nxt = script[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ("'", '"'):
            in_str = ch
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return script[:start] + new_body + script[i + 1:]
        i += 1
    raise RuntimeError(f"[{label}] 函数 {func_name} 大括号未闭合")


def freeze_profile_functions(script: str, label: str) -> str:
    """将 PF 画像的所有读写与评分挂钩彻底冻结为空。"""
    replacements = [
        ("loadProfile", "function loadProfile(name) {\n  PF = newProfile();\n  return PF;\n}"),
        ("saveProfile", "function saveProfile(force) { /* baseline: PF frozen */ }"),
        ("noteKnown", "function noteKnown(id) { /* baseline: PF frozen */ }"),
        ("noteSeen", "function noteSeen(id, w) { /* baseline: PF frozen */ }"),
        ("pfSeen", "function pfSeen(tail, reqTone) { return 0; }"),
        ("noteAnswer", "function noteAnswer(tail, w) { /* baseline: PF frozen */ }"),
        ("playerFit", "function playerFit(tail) { return 0; }"),
        ("pfKnownTotal", "function pfKnownTotal() { return 0; }"),
        ("pfKnownUnusedCount", "function pfKnownUnusedCount(tail, reqTone) { return 0; }"),
        ("pfKnows", "function pfKnows(tail, reqTone) { return 0; }"),
        ("skillBias", "function skillBias() { return 0; }"),
        ("pfFinish", "function pfFinish(rounds) { /* baseline: PF frozen */ }"),
    ]
    out = script
    for fn, body in replacements:
        out = replace_js_func(out, fn, body, label)
    return out


def build_variant(orig_html: str, variant: str) -> str:
    m = MAIN_SCRIPT_RE.search(orig_html)
    if not m:
        raise RuntimeError("未在 dist/index.html 中找到主 <script> 块")
    script = m.group(2)

    if variant == "prob_weighted":
        script = freeze_profile_functions(script, variant)
        new_choose = """function choose(head, prevTone) {
  var pool = cands(head, G.allowTone ? 0 : prevTone);
  if (!pool.length) return -1;
  var total = 0, weights = new Array(pool.length), lastPos = -1;
  for (var i = 0; i < pool.length; i++) {
    var w = G.rem[DB.ends[pool[i]] >> 3];
    if (!(w > 0)) w = 0;
    else lastPos = pool[i];
    weights[i] = w;
    total += w;
  }
  if (total <= 0) {
    return pool[Math.floor(Math.random() * pool.length)];
  }
  var r = Math.random() * total;
  for (var j = 0; j < pool.length; j++) {
    if (weights[j] > 0) {
      if (r < weights[j]) return pool[j];
      r -= weights[j];
    }
  }
  return lastPos >= 0 ? lastPos : pool[pool.length - 1];
}"""
        script = replace_js_func(script, "choose", new_choose, variant)

    elif variant == "prob_greedy":
        script = freeze_profile_functions(script, variant)
        new_choose = """function choose(head, prevTone) {
  var pool = cands(head, G.allowTone ? 0 : prevTone);
  if (!pool.length) return -1;
  var maxW = -1, best = [];
  for (var i = 0; i < pool.length; i++) {
    var id = pool[i];
    var w = G.rem[DB.ends[id] >> 3];
    if (!(w > 0)) w = 0;
    if (w > maxW) {
      maxW = w;
      best = [id];
    } else if (w === maxW) {
      best.push(id);
    }
  }
  return best[Math.floor(Math.random() * best.length)];
}"""
        script = replace_js_func(script, "choose", new_choose, variant)

    elif variant == "static_freq":
        script = freeze_profile_functions(script, variant)
        # 保留 scoreStudy 与 choose（含常用度分级、commonOut、easyOut、natural、多样性惩罚、ramp/press/relax 及 3 槽 RP 防复读），
        # 但 PF 永久保持 newProfile() 空对象，skillBias/playerFit/pfKnows/pfSeen 恒为 0。

    else:
        raise ValueError(f"未知变体: {variant}")

    return orig_html[:m.start(2)] + script + orig_html[m.end(2):]


def verify_invariants(orig_html: str, variants: dict[str, Path]) -> None:
    orig_bundle = BUNDLE_RE.search(orig_html)
    orig_script = MAIN_SCRIPT_RE.search(orig_html)
    assert orig_bundle and orig_script
    orig_prefix = orig_html[:orig_script.start(2)]
    orig_suffix = orig_html[orig_script.end(2):]
    assert "setTimeout(function () { botTimer = 0; botTurn(); }, 220);" in orig_script.group(2)

    for name, path in variants.items():
        txt = path.read_text(encoding="utf-8")
        bm = BUNDLE_RE.search(txt)
        sm = MAIN_SCRIPT_RE.search(txt)
        assert bm and sm, f"{name}: 缺少 bundle 或主 script"
        assert bm.group(2) == orig_bundle.group(2), f"{name}: bundle 与 dist/index.html 不一致"
        assert txt[:sm.start(2)] == orig_prefix, f"{name}: DOM/CSS/bundle 前缀与 dist/index.html 不一致"
        assert txt[sm.end(2):] == orig_suffix, f"{name}: 后缀与 dist/index.html 不一致"
        assert "setTimeout(function () { botTimer = 0; botTurn(); }, 220);" in sm.group(2), f"{name}: botTimer 被改动"


def run_node_vm_checks(paths: dict[str, Path]) -> dict:
    node_code = r"""
'use strict';
const fs = require('fs');
const vm = require('vm');
const files = JSON.parse(process.argv[1]);

function loadHtml(filePath) {
  const html = fs.readFileSync(filePath, 'utf8');
  const jsonText = html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
  const appJs = html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
    .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, ''))
    .filter(s => s.includes('byStart')).pop();
  function fakeEl() {
    return { children: [], _html: '', textContent: '', hidden: false, disabled: false, value: '',
      className: '', dataset: {}, onclick: null, style: {}, checked: true,
      classList: { add() {}, remove() {}, toggle() {} },
      appendChild(c) { this.children.push(c); }, addEventListener() {}, focus() {},
      querySelector() { return { dataset: { mode: 'study' }, children: [] }; },
      set innerHTML(v) { this._html = v; this.children = []; }, get innerHTML() { return this._html; } };
  }
  const reg = {};
  const document = {
    getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg[id] = reg[id] || fakeEl()),
    createElement: () => fakeEl(), body: { scrollHeight: 0 },
  };
  const ls = { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } };
  const ctx = {
    document, window: { scrollTo() {}, addEventListener() {} }, console, setTimeout, clearTimeout,
    JSON, Math, Object, Int32Array, Int8Array, Float64Array, isNaN, Promise, Date, Array, String, Number,
    fetch: async () => ({ ok: false, status: 503, json: async () => ({}) }),
    localStorage: ls,
  };
  vm.createContext(ctx);
  vm.runInContext(appJs, ctx);
  return { ctx, ls };
}

// 确定性伪随机生成器用于可重复检查
function mulberry32(a) {
  return function() {
    let t = a += 0x6D2B79F5;
    t = Math.imul(t ^ t >>> 15, t | 1);
    t ^= t + Math.imul(t ^ t >>> 7, t | 61);
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

const report = {};
for (const [name, p] of Object.entries(files)) {
  const { ctx } = loadHtml(p);
  if (ctx.DB.n !== 30870) throw new Error(`${name}: DB.n=${ctx.DB.n} != 30870`);
  report[name] = { db_n: ctx.DB.n, syls: ctx.DB.syls.length };
}

// 1. 检查 prob_greedy
{
  const { ctx } = loadHtml(files.prob_greedy);
  const DB = ctx.DB;
  const testHeads = [];
  for (const s of ['yi', 'shi', 'bu', 'zhong', 'tian', 'da']) {
    const idx = DB.syls.indexOf(s);
    if (idx >= 0) testHeads.push(idx);
  }
  const pickedMaxCounts = {};
  for (const h of testHeads) {
    ctx.G = ctx.newGame();
    ctx.G.allowTone = true;
    const pool = ctx.cands(h, 0);
    let maxW = -1;
    for (const id of pool) {
      const w = ctx.G.rem[DB.ends[id] >> 3];
      if (w > maxW) maxW = w;
    }
    const maxIds = new Set(pool.filter(id => ctx.G.rem[DB.ends[id] >> 3] === maxW));
    const seen = new Set();
    for (let k = 0; k < 200; k++) {
      const id = ctx.choose(h, 0);
      if (!maxIds.has(id)) throw new Error(`prob_greedy picked non-max on syl=${DB.syls[h]}`);
      seen.add(id);
    }
    pickedMaxCounts[DB.syls[h]] = { max_rem: maxW, tied_candidates: maxIds.size, distinct_picked_in_200: seen.size };
  }
  // 测一次动态扣减 G.rem 后是否仍严格取最大值
  ctx.G = ctx.newGame();
  const yiIdx = DB.syls.indexOf('yi');
  ctx.G.rem[yiIdx] = 0; // 把 yi 的剩余量置 0，验证不再追 yi
  const buIdx = DB.syls.indexOf('bu');
  const poolBu = ctx.cands(buIdx, 0);
  let maxAfter = -1;
  for (const id of poolBu) {
    const w = ctx.G.rem[DB.ends[id] >> 3];
    if (w > maxAfter) maxAfter = w;
  }
  const pickAfter = ctx.choose(buIdx, 0);
  if (ctx.G.rem[DB.ends[pickAfter] >> 3] !== maxAfter) throw new Error('prob_greedy failed after rem mutation');
  // 验证 PF 未被污染
  ctx.noteKnown(0); ctx.noteSeen(1, 2); ctx.noteAnswer(yiIdx, 1); ctx.pfFinish(50);
  if (ctx.PF.games !== 0 || Object.keys(ctx.PF.kn).length !== 0 || Object.keys(ctx.PF.ok).length !== 0 || Object.keys(ctx.PF.sn).length !== 0) {
    throw new Error('prob_greedy PF mutated!');
  }
  report.prob_greedy.check = pickedMaxCounts;
  report.prob_greedy.pf_frozen = true;
}

// 2. 检查 prob_weighted
{
  const { ctx } = loadHtml(files.prob_weighted);
  const DB = ctx.DB;
  const origRand = ctx.Math.random;
  ctx.Math.random = mulberry32(12345);
  ctx.G = ctx.newGame();
  // 选一个候选数量适中且 tail 权重差异大的音节（如 'a' 或 'ba'，挑第一个候选 10..40 且总权重 > 0）
  let h = -1;
  for (let s = 0; s < DB.syls.length; s++) {
    const p = DB.byStart[s] || [];
    if (p.length >= 10 && p.length <= 40) {
      const ws = p.map(id => ctx.G.rem[DB.ends[id] >> 3]);
      if (Math.max(...ws) > 5 * Math.min(...ws) && ws.some(w => w > 0)) { h = s; break; }
    }
  }
  const pool = ctx.cands(h, 0);
  const tot = pool.reduce((a, id) => a + ctx.G.rem[DB.ends[id] >> 3], 0);
  // 比较高权重半区 vs 低权重半区
  const sorted = pool.slice().sort((a, b) => ctx.G.rem[DB.ends[b] >> 3] - ctx.G.rem[DB.ends[a] >> 3]);
  const topSet = new Set(sorted.slice(0, 3));
  const expTopProb = sorted.slice(0, 3).reduce((a, id) => a + ctx.G.rem[DB.ends[id] >> 3], 0) / tot;
  let hits = 0;
  const N = 10000;
  for (let i = 0; i < N; i++) {
    const id = ctx.choose(h, 0);
    if (topSet.has(id)) hits++;
  }
  const empTopProb = hits / N;
  if (Math.abs(empTopProb - expTopProb) > 0.025) {
    throw new Error(`prob_weighted mismatch: emp=${empTopProb} exp=${expTopProb}`);
  }
  // 测 sum=0 均匀兜底
  for (const id of pool) ctx.G.rem[DB.ends[id] >> 3] = 0;
  const fbSeen = new Set();
  for (let i = 0; i < 500; i++) {
    const id = ctx.choose(h, 0);
    if (id < 0 || !pool.includes(id)) throw new Error('prob_weighted fallback invalid');
    fbSeen.add(id);
  }
  if (fbSeen.size < Math.floor(pool.length * 0.9)) throw new Error('prob_weighted fallback not uniform');
  ctx.Math.random = origRand;
  // 验证 PF 冻结
  ctx.noteKnown(0); ctx.noteSeen(1, 2); ctx.noteAnswer(h, 1); ctx.pfFinish(50);
  if (ctx.PF.games !== 0 || Object.keys(ctx.PF.kn).length !== 0 || Object.keys(ctx.PF.ok).length !== 0 || Object.keys(ctx.PF.sn).length !== 0) {
    throw new Error('prob_weighted PF mutated!');
  }
  report.prob_weighted.check = {
    test_syl: DB.syls[h],
    pool_size: pool.length,
    n_samples: N,
    expected_top3_prob: +expTopProb.toFixed(4),
    empirical_top3_prob: +empTopProb.toFixed(4),
    zero_sum_fallback_samples: 500,
    zero_sum_fallback_distinct: fbSeen.size,
  };
  report.prob_weighted.pf_frozen = true;
}

// 3. 检查 static_freq
{
  const { ctx } = loadHtml(files.static_freq);
  const DB = ctx.DB;
  const yiIdx = DB.syls.indexOf('yi');
  const pool = ctx.cands(yiIdx, 0);
  const idCommon = pool.find(id => DB.level[id] >= 7 && DB.ends[id] >> 3 !== yiIdx);
  const idRare = pool.find(id => DB.level[id] === 0 && DB.ends[id] >> 3 !== yiIdx);
  ctx.G = ctx.newGame();
  const sBeforeCommon = ctx.scoreStudy(idCommon, yiIdx, 0);
  const sBeforeRare = ctx.scoreStudy(idRare, yiIdx, 0);
  if (!(sBeforeCommon > sBeforeRare + 1.0)) {
    throw new Error(`static_freq commonness check failed: common=${sBeforeCommon}, rare=${sBeforeRare}`);
  }
  // 注入大量玩家画像信号，确认完全被冻结无影响
  const rareTail = DB.ends[idRare] >> 3;
  const rareCand = (DB.byStart[rareTail] || [])[0];
  ctx.noteKnown(rareCand);
  ctx.noteSeen(rareCand, 5.0);
  ctx.noteAnswer(rareTail, 10.0);
  ctx.noteAnswer(DB.ends[idCommon] >> 3, -10.0);
  ctx.pfFinish(250);
  if (ctx.PF.games !== 0 || ctx.PF.sum !== 0 || ctx.PF.best !== 0 ||
      Object.keys(ctx.PF.kn).length !== 0 || Object.keys(ctx.PF.sn).length !== 0 ||
      Object.keys(ctx.PF.ok).length !== 0 || Object.keys(ctx.PF.bad).length !== 0) {
    throw new Error('static_freq PF mutated!');
  }
  if (ctx.skillBias() !== 0 || ctx.playerFit(rareTail) !== 0 || ctx.pfKnows(rareTail, 0) !== 0 || ctx.pfSeen(rareTail, 0) !== 0) {
    throw new Error('static_freq PF getters non-zero!');
  }
  const sAfterCommon = ctx.scoreStudy(idCommon, yiIdx, 0);
  const sAfterRare = ctx.scoreStudy(idRare, yiIdx, 0);
  if (sBeforeCommon !== sAfterCommon || sBeforeRare !== sAfterRare) {
    throw new Error('static_freq scoreStudy changed after PF calls!');
  }
  report.static_freq.check = {
    score_common: +sBeforeCommon.toFixed(4),
    score_rare: +sBeforeRare.toFixed(4),
    score_delta_after_pf_calls: +(sAfterCommon - sBeforeCommon + sAfterRare - sBeforeRare).toFixed(6),
    pf_frozen: true,
    rp_kept: typeof ctx.RP === 'object',
  };
  // 验证在大量 PF 写入及不同轮次（0/25/45/65/400）下 scoreStudy 严格不变（无加压无衰减）
  const checkpoints = [0, 25, 45, 65, 400];
  const beforeSched = {};
  for (const rd of checkpoints) {
    ctx.G = ctx.newGame();
    ctx.G.rounds = rd;
    beforeSched[rd] = {
      common: ctx.scoreStudy(idCommon, yiIdx, 0),
      rare: ctx.scoreStudy(idRare, yiIdx, 0),
    };
  }
  ctx.noteKnown(rareCand);
  ctx.noteSeen(rareCand, 5.0);
  ctx.noteAnswer(rareTail, 10.0);
  ctx.pfFinish(300);
  ctx.pfFinish(300);
  let maxAbsDelta = 0;
  const schedRows = {};
  for (const rd of checkpoints) {
    ctx.G = ctx.newGame();
    ctx.G.rounds = rd;
    const sc = ctx.scoreStudy(idCommon, yiIdx, 0);
    const sr = ctx.scoreStudy(idRare, yiIdx, 0);
    const dc = Math.abs(sc - beforeSched[rd].common);
    const dr = Math.abs(sr - beforeSched[rd].rare);
    if (dc > maxAbsDelta) maxAbsDelta = dc;
    if (dr > maxAbsDelta) maxAbsDelta = dr;
    schedRows[`r${rd}`] = {
      score_common: +sc.toFixed(4),
      score_rare: +sr.toFixed(4),
      max_delta: +Math.max(dc, dr).toFixed(8),
    };
  }
  if (ctx.skillBias() !== 0 || maxAbsDelta !== 0) {
    throw new Error(`static_freq schedule invariance failed: sb=${ctx.skillBias()}, maxAbsDelta=${maxAbsDelta}`);
  }
  report.static_freq.schedule_invariance = {
    pf_finish_calls: 2,
    pf_finish_arg: 300,
    skill_bias_after_pf_finish_300: ctx.skillBias(),
    zero_pressure: true,
    max_abs_delta: maxAbsDelta,
    checkpoints: schedRows,
  };
}

// 4. 检查 ours (dist/index.html) 确实满足四项新规则
{
  const { ctx } = loadHtml(files.ours);
  const DB = ctx.DB;
  const yiIdx = DB.syls.indexOf('yi');
  const pool = ctx.cands(yiIdx, 0);
  const idRare = pool.find(id => DB.level[id] === 0 && DB.ends[id] >> 3 !== yiIdx);
  const rareTail = DB.ends[idRare] >> 3;
  const rareCand = (DB.byStart[rareTail] || [])[0];
  ctx.G = ctx.newGame();
  ctx.PF = ctx.newProfile();
  const s0 = ctx.scoreStudy(idRare, yiIdx, 0);
  const co0 = ctx.commonOut(rareTail, 0);
  const sbBefore = ctx.skillBias();

  // noteAnswer (顺手度) 必须零影响
  ctx.noteAnswer(rareTail, -10.0);
  const sAfterBad = ctx.scoreStudy(idRare, yiIdx, 0);
  if (sAfterBad !== s0) throw new Error(`ours still uses playerFit: s0=${s0}, afterBad=${sAfterBad}`);

  // noteKnown (玩家真会且本轮未用) 必须显著拉升 commonOut 与总分，用掉后立即回落
  ctx.noteKnown(rareCand);
  const co1 = ctx.commonOut(rareTail, 0);
  const s1 = ctx.scoreStudy(idRare, yiIdx, 0);
  if (!(co1 > co0 + 0.25 && s1 > s0 + 1.5)) {
    throw new Error(`ours did not boost known unused word: co ${co0}->${co1}, s ${s0}->${s1}`);
  }
  ctx.G.used[rareCand] = 1;
  const coUsed = ctx.commonOut(rareTail, 0);
  if (Math.abs(coUsed - co0) > 1e-9) {
    throw new Error(`ours commonOut did not drop after used: ${coUsed} vs ${co0}`);
  }
  ctx.G.used[rareCand] = 0;

  // pfFinish(300) 无真会词不改变 skillBias
  ctx.PF = ctx.newProfile();
  ctx.pfFinish(300);
  const sbAfterFinishOnly = ctx.skillBias();
  if (sbBefore !== 0 || sbAfterFinishOnly !== 0) {
    throw new Error(`ours skillBias changed on pfFinish alone: before=${sbBefore}, after=${sbAfterFinishOnly}`);
  }
  // 写入 300 条真会词后平滑升至 0.5
  let added = 0;
  for (let i = 0; i < DB.n && added < 300; i++) {
    const h = DB.starts[i] >> 3;
    const prev = (ctx.PF.kn['s' + h] || []).length;
    ctx.noteKnown(i);
    if ((ctx.PF.kn['s' + h] || []).length > prev) added++;
  }
  const sb300 = ctx.skillBias();
  if (Math.abs(sb300 - 0.5) > 1e-9) {
    throw new Error(`ours skillBias at 300 known expected 0.5, got ${sb300}`);
  }
  report.ours.check = {
    score_before_pf: +s0.toFixed(4),
    score_after_known: +s1.toFixed(4),
    score_after_bad10: +sAfterBad.toFixed(4),
    common_out_before: +co0.toFixed(4),
    common_out_after_known: +co1.toFixed(4),
    common_out_after_used: +coUsed.toFixed(4),
    skill_bias_cold: sbBefore,
    skill_bias_after_pf_finish_only: sbAfterFinishOnly,
    skill_bias_at_300_known: +sb300.toFixed(4),
    player_fit_removed: true,
    zero_pressure: true,
    pf_active: true,
  };
}

console.log(JSON.stringify(report, null, 2));
"""
    arg = json.dumps({k: str(v) for k, v in paths.items()})
    proc = subprocess.run(["node", "-e", node_code, arg], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Node VM 校验失败:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return json.loads(proc.stdout)


def main() -> int:
    EXP_DIR.mkdir(parents=True, exist_ok=True)
    orig_html = DIST_HTML.read_text(encoding="utf-8")

    outputs = {
        "prob_weighted": EXP_DIR / "baseline_prob_weighted.html",
        "prob_greedy": EXP_DIR / "baseline_prob_greedy.html",
        "static_freq": EXP_DIR / "baseline_static_freq.html",
    }
    for name, out_path in outputs.items():
        variant_html = build_variant(orig_html, name)
        out_path.write_text(variant_html, encoding="utf-8")
        print(f"[生成] {out_path} ({len(variant_html)} bytes)")

    verify_invariants(orig_html, outputs)
    print("[校验] 静态一致性检查通过：bundle / DOM / CSS / 220ms botTimer 100% 相同")

    all_paths = {"ours": DIST_HTML, **outputs}
    vm_report = run_node_vm_checks(all_paths)
    print("[校验] Node VM 行为检查通过：")
    print(json.dumps(vm_report, ensure_ascii=False, indent=2))
    (EXP_DIR / "baseline_vm_check.json").write_text(
        json.dumps(vm_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
