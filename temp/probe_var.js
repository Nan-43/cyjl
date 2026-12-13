// 变体对照：找出「学习模式」里压制成长的那一项
// 用法：node temp/probe_var.js --sb0 --noknows --look --only 1,5,9
const fs = require('fs'), vm = require('vm'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'dist', 'index.html'), 'utf8');
const jsonText = html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
let appJs = html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
  .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, '')).filter(s => s.includes('byStart')).pop();

const has = f => process.argv.indexOf(f) >= 0;
const SB0 = has('--sb0'), NOK = has('--noknows'), LOOK = has('--look');
const oi = process.argv.indexOf('--only');
const ONLY = oi >= 0 ? process.argv[oi + 1].split(',').map(Number) : [1, 5, 9];

function patch(from, to, tag) {
  const before = appJs;
  appJs = appJs.replace(from, to);
  if (appJs === before) throw new Error('patch failed: ' + tag);
}
if (SB0) patch('var sb = skillBias();', 'var sb = 0;', 'sb');
if (NOK) patch('- press * (1.4 * easy + 1.8 * knows)', '- press * 1.4 * easy', 'knows');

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
const P_SEE = 0.45, P_REVIEW = 0.25;
function pickWord(pool, know, rnd) {
  if (!LOOK) return pool[Math.floor(rnd() * pool.length)];
  const safe = [];
  for (const id of pool) {
    const tail = DB.ends[id] >> 3, list = DB.byStart[tail] || [];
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
  for (let step = 0; step < 400; step++) {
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

const PROFILES = { 1: [500, 0.7, '初学者500·70%'], 2: [500, 0.8, '初学者500·80%'], 3: [500, 0.9, '初学者500·90%'],
  4: [1000, 0.7, '普通人1000·70%'], 5: [1000, 0.8, '普通人1000·80%'], 6: [1000, 0.9, '普通人1000·90%'],
  7: [2000, 0.7, '熟手2000·70%'], 8: [2000, 0.8, '熟手2000·80%'], 9: [2000, 0.9, '熟手2000·90%'] };
const GAMES = 100;

(async () => {
  await new Promise(r => setTimeout(r, 20));
  ctx.setAccount('');
  await new Promise(r => setTimeout(r, 20));
  ctx.acct.name = '';
  const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
  const sum = a => a.reduce((x, y) => x + y, 0);
  console.log('变体: ' + [SB0 && 'sb0', NOK && 'noknows', LOOK && 'look'].filter(Boolean).join(' ') || '基线');
  for (const k of ONLY) {
    const [n, ratio, name] = PROFILES[k];
    const know = makePlayer(n, ratio, 1000 + k);
    ctx.PF = ctx.newProfile();
    const rnd = prng(7000 + k);
    const games = [], growth = [];
    for (let g = 0; g < GAMES; g++) {
      const before = know.size;
      games.push(playGame(know, rnd));
      growth.push(know.size - before);
    }
    const b = [], gb = [];
    for (let i = 0; i < 10; i++) { b.push(avg(games.slice(i * 10, i * 10 + 10)).toFixed(1)); gb.push(sum(growth.slice(i * 10, i * 10 + 10))); }
    console.log(`${name.padEnd(20)} 均值 ${avg(games).toFixed(1)} | ` + b.join(' '));
  }
})();
