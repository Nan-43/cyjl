// 新旧策略对照：同一个「真实玩家」模型下，旧字频策略 vs 新常用度策略。
// 旧策略 = 用字频（DB.cf）当常用度，且没有 commonOut 项 —— 也就是改之前的行为。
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
const ctx = { document, window: { scrollTo() {} }, console, setTimeout, clearTimeout,
  JSON, Math, Object, Int32Array, Float64Array, Int8Array, isNaN, Promise,
  localStorage: { getItem: () => null, setItem: () => {} } };
vm.createContext(ctx);
vm.runInContext(appJs, ctx);
const DB = ctx.DB;

const LOG_CF = Math.log(1 + 3000), LOG_MAX = Math.log(1 + 1400);

// ---- 旧策略：字频当常用度，没有 commonOut，没有 press ----
function oldCharScore(id) {
  const w = DB.words[id];
  let mn = 9, sum = 0;
  for (let k = 0; k < w.length; k++) {
    const f = Math.log(1 + (DB.cf[w.charAt(k)] || 0));
    if (f < mn) mn = f;
    sum += f;
  }
  return (sum / w.length) * 0.75 + (mn / LOG_CF) * 0.25;
}
function oldEasyOut(sylId) {
  const list = DB.byStart[DB.syls[sylId]] || [];
  let best = 0;
  for (const id of list) best = Math.max(best, oldCharScore(id));
  return best;
}
const oldEasyCache = new Float64Array(DB.syls.length).fill(-1);
function oldEasy(sylId) {
  if (oldEasyCache[sylId] < 0) oldEasyCache[sylId] = oldEasyOut(sylId);
  return oldEasyCache[sylId];
}
function oldChoose(head, prevTone) {
  const pool = ctx.cands(head, prevTone);
  if (!pool.length) return -1;
  let best = -1, bv = -1e9;
  for (const id of pool) {
    const tail = DB.ends[id] >> 3;
    const v = 1.0 * Math.log(1 + ctx.G.rem[tail]) / LOG_MAX
      + 1.6 * oldEasy(tail)
      + 1.0 * oldCharScore(id)
      + 0.4 * (ctx.natural(id, head) + 1)
      + 0.6 * Math.log(1 + ctx.minOut(tail)) / LOG_MAX
      + (DB.starts[id] & 7) === prevTone ? 0.15 : 0;
    if (v > bv) { bv = v; best = id; }
  }
  return best;
}

// ---- 玩家模型 ----
let seed = 20261129;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
function makePlayer(pCommon, pRare) {
  const know = new Set();
  for (let i = 0; i < DB.n; i++) if (rnd() < (ctx.isCommon(i) ? pCommon : pRare)) know.add(i);
  return know;
}

function runGame(know, start, chooser) {
  ctx.resetGame();
  ctx.PF = ctx.newProfile();
  ctx.RP = Object.create(null);
  if (!ctx.userPlay(DB.words[start])) return { rounds: 0, why: 'start', rare: 0, total: 0 };
  let rare = 0, total = 0;
  for (let step = 0; step < 500; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = chooser(head, ctx.needTone());
    if (id < 0) return { rounds: ctx.G.rounds, why: 'bot', rare, total };
    total++;
    if (!ctx.isCommon(id)) rare++;
    ctx.play(id, 'bot');
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) return { rounds: ctx.G.rounds, why: 'user', rare, total };
    ctx.userPlay(DB.words[pool[Math.floor(Math.random() * pool.length)]]);
    if (ctx.G.over) return { rounds: ctx.G.rounds, why: 'over', rare, total };
  }
  return { rounds: ctx.G.rounds, why: 'cap', rare, total };
}

const starts = [];
for (let i = 0; i < 30; i++) starts.push(Math.floor(Math.random() * DB.n));

console.log('旧策略 = 字频当常用度、无常用出口项、无 press');
console.log('新策略 = CCL/五级表标定的 level + commonOut + press\n');
console.log('玩家画像        | 旧策略轮数 | 新策略轮数 | 旧出冷门占比 | 新出冷门占比');
for (const [pc, pr, name] of [[0.15, 0.005, '初学者'], [0.35, 0.02, '普通人'], [0.7, 0.05, '熟手']]) {
  const know = makePlayer(pc, pr);
  let oSum = 0, nSum = 0, oRare = 0, oTot = 0, nRare = 0, nTot = 0;
  for (const s of starts) {
    const o = runGame(know, s, oldChoose);
    oSum += o.rounds; oRare += o.rare; oTot += o.total;
    const n = runGame(know, s, (h, t) => ctx.choose(h, t));
    nSum += n.rounds; nRare += n.rare; nTot += n.total;
  }
  const k = starts.length;
  console.log(`${name.padEnd(7)}(${String(know.size).padStart(5)}条) | `
    + `${(oSum / k).toFixed(1).padStart(8)} 轮 | ${(nSum / k).toFixed(1).padStart(8)} 轮 | `
    + `${(oRare / Math.max(oTot, 1) * 100).toFixed(1).padStart(11)}% | `
    + `${(nRare / Math.max(nTot, 1) * 100).toFixed(1).padStart(11)}%`);
}
