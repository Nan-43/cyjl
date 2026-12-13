// 诊断：一局为什么会结束、结束在第几轮、press 与 ramp 的实际取值
const fs = require('fs'), vm = require('vm'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'dist', 'index.html'), 'utf8');
const jsonText = html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs = html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
  .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, '')).filter(s => s.includes('byStart')).pop();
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
function playGame(know, rnd, diag) {
  ctx.resetGame();
  const knownArr = Array.from(know);
  const start = knownArr[Math.floor(rnd() * knownArr.length)];
  if (!ctx.userPlay(DB.words[start])) return { rounds: 0, why: 'start' };
  const seen = new Set();
  for (let step = 0; step < 400; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = ctx.choose(head, ctx.needTone());
    if (id < 0) { diag.machineFail++; return { rounds: ctx.G.rounds, why: 'machine' }; }
    ctx.play(id, 'bot');
    if (!know.has(id)) {
      seen.add(id);
      if (rnd() < P_SEE * (0.25 + 0.75 * ctx.commonness(id))) know.add(id);
    }
    ctx.G.faced = DB.ends[ctx.G.last] >> 3;
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) {
      const all = ctx.cands(ctx.G.faced, ctx.needTone()).length;
      diag.playerFail++;
      diag.failAll.push(all);
      diag.failCommon.push(DB.commonAt[ctx.G.faced] || 0);
      diag.failLevels.push(...pool.length ? [] : []);
      return { rounds: ctx.G.rounds, why: 'player', all, round: ctx.G.rounds };
    }
    if (!ctx.userPlay(DB.words[pool[Math.floor(rnd() * pool.length)]])) break;
    if (ctx.G.over) break;
  }
  const rounds = ctx.G.rounds;
  if (!ctx.G.over) ctx.endGame('probe', 'bot');
  for (const id of seen) if (!know.has(id) && rnd() < P_REVIEW * (0.25 + 0.75 * ctx.commonness(id))) know.add(id);
  return { rounds, why: 'cap' };
}

(async () => {
  await new Promise(r => setTimeout(r, 20));
  ctx.setAccount('');
  await new Promise(r => setTimeout(r, 20));
  ctx.acct.name = '';
  for (const [tier, n] of [['初学者', 500], ['普通人', 1000], ['熟手', 2000]]) {
    for (const ratio of [0.7, 0.8, 0.9]) {
      const know = makePlayer(n, ratio, 1000);
      ctx.PF = ctx.newProfile();
      const rnd = prng(7000);
      const diag = { machineFail: 0, playerFail: 0, failAll: [], failCommon: [], failLevels: [] };
      const games = [];
      for (let g = 0; g < 60; g++) games.push(playGame(know, rnd, diag).rounds);
      const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
      const q = p => { const s = games.slice().sort((a, b) => a - b); return s[Math.floor(p * (s.length - 1))]; };
      console.log(`${tier}${n}·${Math.round(ratio * 100)}%  均值 ${avg(games).toFixed(1)}  ` +
        `p10 ${q(0.1)} p50 ${q(0.5)} p90 ${q(0.9)}  max ${Math.max(...games)}  ` +
        `机器先接不上 ${diag.machineFail} / 玩家接不上 ${diag.playerFail}`);
      console.log(`   卡住时那个音还剩 ${avg(diag.failAll).toFixed(1)} 条可接（中位 ${diag.failAll.slice().sort((a, b) => a - b)[Math.floor(diag.failAll.length / 2)]}），` +
        `其中常用 ${avg(diag.failCommon).toFixed(1)} 条`);
    }
  }
})();
