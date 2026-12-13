// 学习曲线测试：九类人群 × N 局，看接龙次数怎么随局数长起来
//
// 玩家模型见 test/player_model.js（与 test_ai.js 的 [7] 共用同一套）。
// 九类人群 = 三档词汇量 × 三档常用库占比：
//   初学者 500 条 / 普通人 1000 条 / 熟手 2000 条
//   × 常用成语占比 0.7 / 0.8 / 0.9
//
// 断言：
//   - 每一类人群，后一段都比前一段接得长（学得会）；
//   - 整体上熟手 > 普通人 > 初学者（水平越高接得越长）；
//   - 没有哪一类是一局就死的（平均 > 30 轮）；
//   - 每一类都在长词汇量（真的在学）。
//
// 用法：
//   node test/curve.js                        # 九类 × 100 局（约 12 分钟）
//   node test/curve.js --games 20             # 快速自检（约 1 分钟）
//   node test/curve.js --json temp/curve.json # 顺带把结果写成 json
//   node test/curve.js --see 0.2 --rev 0.1    # 学得慢一点的玩家
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const PM = require('./player_model.js');

const html = fs.readFileSync(path.join(__dirname, '..', 'dist', 'index.html'), 'utf8');
const jsonText = html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs = html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
  .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, '')).filter(s => s.includes('byStart')).pop();

function numArg(name, dflt) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? +process.argv[i + 1] : dflt;
}
const GAMES = numArg('--games', 100);
const CAP = numArg('--cap', 600);          // 单局上限，防止病态长局拖死测试
const P_SEE = numArg('--see', 0.45);       // 当场记住的概率
const P_REVIEW = numArg('--rev', 0.25);    // 收局复习记住的概率
const LOOK = process.argv.indexOf('--look') >= 0;
const JSON_OUT = (() => { const i = process.argv.indexOf('--json'); return i >= 0 ? process.argv[i + 1] : ''; })();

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
const ctx = {
  document, window: { scrollTo() {} }, console, setTimeout, clearTimeout, JSON, Math, Object,
  Int32Array, Float64Array, isNaN, Promise,
  fetch: async () => ({ ok: false, status: 503, json: async () => ({}) }),   // 不连云端
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } },
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);
const DB = ctx.DB;

const TIERS = [['初学者', 500], ['普通人', 1000], ['熟手', 2000]];
const RATIOS = [0.7, 0.8, 0.9];

(async () => {
  await new Promise(r => setTimeout(r, 20));
  ctx.setAccount('');
  await new Promise(r => setTimeout(r, 20));
  ctx.acct.name = '';                    // 不落盘：saveProfile 在无账号时直接返回

  const lib = PM.splitLib(ctx);
  const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
  const sum = a => a.reduce((x, y) => x + y, 0);
  const t0 = Date.now();
  const rows = [];
  let k = 0;
  for (const [tier, n] of TIERS) {
    for (const ratio of RATIOS) {
      k++;
      const know = PM.makePlayer(ctx, lib, n, ratio, 1000 + k);
      ctx.PF = ctx.newProfile();         // 新玩家 = 新画像
      const rnd = PM.prng(7000 + k);
      const games = [], growth = [], whys = { bot: 0, user: 0, cap: 0 };
      const opts = { cap: CAP, pSee: P_SEE, pReview: P_REVIEW, look: LOOK };
      for (let g = 0; g < GAMES; g++) {
        const before = know.size;
        const r = PM.playGame(ctx, DB, know, rnd, opts);
        games.push(r.rounds);
        growth.push(know.size - before);
        whys[r.why] = (whys[r.why] || 0) + 1;
      }
      const WIN = Math.min(20, Math.max(3, Math.floor(GAMES / 3)));   // 小样本时窗口跟着缩
      const row = {
        name: `${tier}${n}·常用${Math.round(ratio * 100)}%`,
        tier, n, ratio, start: n, end: know.size,
        games, growth, whys, win: WIN,
        first: avg(games.slice(0, WIN)),
        last: avg(games.slice(-WIN)),
        mean: avg(games),
      };
      rows.push(row);
      console.log(`${row.name.padEnd(18)} ${n}→${know.size} 条 | ` +
        `前${WIN}局 ${row.first.toFixed(1)} → 后${WIN}局 ${row.last.toFixed(1)} | ` +
        `均值 ${row.mean.toFixed(1)} | 断在机器 ${whys.bot} 断在他 ${whys.user} 到上限 ${whys.cap}`);
    }
  }

  const blk = Math.max(1, Math.floor(GAMES / 10));
  console.log('\n每 10 局平均轮数：');
  for (const r of rows) {
    const b = [];
    for (let i = 0; i < 10; i++) {
      const seg = r.games.slice(i * blk, (i + 1) * blk);
      if (seg.length) b.push(avg(seg).toFixed(0));
    }
    console.log('  ' + r.name.padEnd(18) + b.join('  '));
  }
  console.log('\n每 10 局新学会的词数：');
  for (const r of rows) {
    const b = [];
    for (let i = 0; i < 10; i++) {
      const seg = r.growth.slice(i * blk, (i + 1) * blk);
      if (seg.length) b.push(sum(seg));
    }
    console.log('  ' + r.name.padEnd(18) + b.join('  '));
  }

  // ---------- 断言 ----------
  let fail = 0;
  const check = (name, cond, extra) => {
    console.log((cond ? '  ✓ ' : '  ✗ ') + name + (extra ? '  ' + extra : ''));
    if (!cond) fail++;
  };
  console.log('');
  // 单类「后段比前段长」在 6 局窗口上噪声太大（实测 100 局必过、20 局偶尔不过），
  // 所以只在样本够大时才逐类断言；小样本仍会打印曲线，聚合断言照常做。
  const PER_PROFILE = GAMES >= 40;
  if (PER_PROFILE) {
    for (const r of rows) {
      check(`${r.name} 后${r.win}局比前${r.win}局长`, r.last > r.first,
        `${r.first.toFixed(1)} → ${r.last.toFixed(1)} 轮`);
    }
  } else {
    const firstAll = avg(rows.map(r => r.first)), lastAll = avg(rows.map(r => r.last));
    console.log(`  （--games ${GAMES} 样本偏小，跳过逐类断言）九类平均 ${firstAll.toFixed(1)} → ${lastAll.toFixed(1)} 轮`);
    check('九类整体后段比前段长', lastAll > firstAll,
      `${firstAll.toFixed(1)} → ${lastAll.toFixed(1)} 轮`);
  }
  const byTier = {};
  for (const r of rows) (byTier[r.tier] = byTier[r.tier] || []).push(r.mean);
  const tierMean = t => avg(byTier[t]);
  check('熟手比普通人接得长', tierMean('熟手') > tierMean('普通人'),
    `${tierMean('普通人').toFixed(1)} → ${tierMean('熟手').toFixed(1)}`);
  check('普通人比初学者接得长', tierMean('普通人') > tierMean('初学者'),
    `${tierMean('初学者').toFixed(1)} → ${tierMean('普通人').toFixed(1)}`);
  check('没有哪一类是一局就死', rows.every(r => r.mean > 30),
    `最低 ${Math.min(...rows.map(r => r.mean)).toFixed(1)} 轮`);
  check('每一类都在长词汇量', rows.every(r => r.end > r.start),
    rows.map(r => `${r.name} +${r.end - r.start}`).join('，'));

  if (JSON_OUT) {
    fs.writeFileSync(JSON_OUT, JSON.stringify({
      games: GAMES, cap: CAP, pSee: P_SEE, pReview: P_REVIEW, look: LOOK,
      rows: rows.map(r => ({ name: r.name, start: r.start, end: r.end,
        first: +r.first.toFixed(2), last: +r.last.toFixed(2), mean: +r.mean.toFixed(2),
        whys: r.whys, games: r.games, growth: r.growth })),
    }, null, 1));
    console.log(`\n结果已写入 ${JSON_OUT}`);
  }

  console.log(`\n用时 ${((Date.now() - t0) / 1000).toFixed(0)}s，${fail ? fail + ' 项未通过' : '全部通过'}`);
  process.exit(fail ? 1 : 0);
})();
