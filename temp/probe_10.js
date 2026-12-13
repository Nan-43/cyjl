// 九类人群 × 100 局：接龙次数随局数的成长
// 用法：node temp/probe_10.js [--sb0] [--look] [--only 1,4,7]
//   --sb0   把 scoreStudy 里的 skillBias 置 0（实验：不让历史战绩压低帮助）
//   --look  玩家会挑「接得下去」的词（真实玩家不会主动走进死路）
//   --only  只跑指定序号的画像（1..9），调试用
const fs = require('fs'), vm = require('vm'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'dist', 'index.html'), 'utf8');
const jsonText = html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
let appJs = html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
  .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, '')).filter(s => s.includes('byStart')).pop();

const SB0 = process.argv.indexOf('--sb0') >= 0;
const LOOK = process.argv.indexOf('--look') >= 0;
const oi = process.argv.indexOf('--only');
const ONLY = oi >= 0 ? process.argv[oi + 1].split(',').map(Number) : null;
if (SB0) {
  const before = appJs;
  appJs = appJs.replace('var sb = skillBias();', 'var sb = 0;');
  if (appJs === before) throw new Error('patch sb failed');
}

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
  fetch: async () => ({ ok: false, status: 500, json: async () => ({}) }),
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } },
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const DB = ctx.DB, N = DB.n;
function prng(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
const commonIds = [], rareIds = [];
for (let i = 0; i < N; i++) (ctx.isCommon(i) ? commonIds : rareIds).push(i);
function shuffle(a, rnd) {
  a = a.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); const t = a[i]; a[i] = a[j]; a[j] = t; }
  return a;
}
function makePlayer(nKnow, ratio, seed) {
  const rnd = prng(seed), nC = Math.round(nKnow * ratio), nR = nKnow - nC;
  const know = new Set();
  for (const id of shuffle(commonIds, rnd).slice(0, nC)) know.add(id);
  for (const id of shuffle(rareIds, rnd).slice(0, nR)) know.add(id);
  return know;
}

const CAP = 400;
// 学习率：看到机器出的词，当场记住的概率；收局时再复习一次的概率。
// 可用 --see=0.25 --rev=0.15 调低，模拟「学得慢一点的人」。
function numArg(name, dflt) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? +process.argv[i + 1] : dflt;
}
const P_SEE = numArg('--see', 0.45), P_REVIEW = numArg('--rev', 0.25);

// 玩家在 pool 里挑一手：认识 look-ahead 就只挑「接得下去」的
function pickWord(pool, know, rnd) {
  if (!LOOK) return pool[Math.floor(rnd() * pool.length)];
  const safe = [];
  for (const id of pool) {
    const tail = DB.ends[id] >> 3;
    const list = DB.byStart[tail] || [];
    for (const nx of list) if (know.has(nx) && !ctx.G.used[nx]) { safe.push(id); break; }
  }
  const from = safe.length ? safe : pool;
  return from[Math.floor(rnd() * from.length)];
}

function playGame(know, rnd) {
  ctx.resetGame();
  const knownArr = Array.from(know);
  const start = knownArr[Math.floor(rnd() * knownArr.length)];
  if (!ctx.userPlay(DB.words[start])) return 0;
  const seen = new Set();
  for (let step = 0; step < CAP; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = ctx.choose(head, ctx.needTone());
    if (id < 0) break;
    ctx.play(id, 'bot');
    if (!know.has(id)) {
      seen.add(id);
      if (rnd() < P_SEE * (0.25 + 0.75 * ctx.commonness(id))) know.add(id);
    }
    ctx.G.faced = DB.ends[ctx.G.last] >> 3;
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) break;
    if (!ctx.userPlay(DB.words[pickWord(pool, know, rnd)])) break;
    if (ctx.G.over) break;
  }
  const rounds = ctx.G.rounds;
  if (!ctx.G.over) ctx.endGame('probe', 'bot');
  for (const id of seen) if (!know.has(id) && rnd() < P_REVIEW * (0.25 + 0.75 * ctx.commonness(id))) know.add(id);
  return rounds;
}

const TIERS = [['初学者', 500], ['普通人', 1000], ['熟手', 2000]];
const RATIOS = [0.7, 0.8, 0.9];
const GAMES = 100;

(async () => {
  await new Promise(r => setTimeout(r, 20));
  ctx.setAccount('');
  await new Promise(r => setTimeout(r, 20));
  ctx.acct.name = '';

  const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
  const sum = a => a.reduce((x, y) => x + y, 0);
  const t0 = Date.now();
  const rows = [];
  let k = 0;
  for (const [tier, n] of TIERS) {
    for (const ratio of RATIOS) {
      k++;
      if (ONLY && ONLY.indexOf(k) < 0) continue;
      const know = makePlayer(n, ratio, 1000 + k);
      ctx.PF = ctx.newProfile();
      const rnd = prng(7000 + k);
      const games = [], growth = [];
      for (let g = 0; g < GAMES; g++) {
        const before = know.size;
        games.push(playGame(know, rnd));
        growth.push(know.size - before);
      }
      rows.push({ name: `${tier}${n}·常用${Math.round(ratio * 100)}%`, games, growth, know: know.size });
      console.log(`${rows[rows.length - 1].name}  ${n}→${know.size} 条 | ` +
        `前20局 ${avg(games.slice(0, 20)).toFixed(1)} → 后20局 ${avg(games.slice(80)).toFixed(1)} | ` +
        `全程 ${avg(games).toFixed(1)} | ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
  }
  if (ONLY) return;
  console.log('\n每 10 局均值：');
  for (const r of rows) {
    const b = [];
    for (let i = 0; i < 10; i++) b.push(avg(r.games.slice(i * 10, i * 10 + 10)).toFixed(1));
    console.log(r.name.padEnd(20) + b.join('  '));
  }
  console.log('\n每 10 局新学会的词数：');
  for (const r of rows) {
    const b = [];
    for (let i = 0; i < 10; i++) b.push(sum(r.growth.slice(i * 10, i * 10 + 10)));
    console.log(r.name.padEnd(20) + b.join('  '));
  }
})();
