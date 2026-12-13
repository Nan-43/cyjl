// 对照：旧策略（只用字频 commonness）vs 新策略（真实词频 + 常用出口）
// 用同一个真实玩家模型，看机器出词的「常用度」和玩家体验。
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
const LOG_MAX = Math.log(1 + 1400), LOG_CF = Math.log(1 + 3000);

// 旧的字频 commonness（改动前那一版）
function oldChar(id) {
  const w = DB.words[id];
  let mn = 9, sum = 0;
  for (let k = 0; k < w.length; k++) {
    const f = Math.log(1 + (DB.cf[w.charAt(k)] || 0));
    if (f < mn) mn = f;
    sum += f;
  }
  return 0.7 * (mn / LOG_CF) + 0.3 * (sum / w.length / LOG_CF);
}
function oldScore(id, head, prevTone) {
  const g = ctx.G, tail = DB.ends[id] >> 3, r = g.rem[tail];
  let v = 2.0 * Math.log(1 + r) / LOG_MAX
        + 1.2 * Math.log(1 + ctx.minOut(tail)) / LOG_MAX
        + 0.5 * (ctx.natural(id, head) + 1)
        + 1.5 * oldChar(id);
  if ((DB.starts[id] & 7) === prevTone) v += 0.15;
  if (tail === head) v -= 1.0;
  if (g.recent.indexOf(tail) >= 0) v -= 0.45;
  v -= 0.35 * Math.log(1 + (g.sylUsed[tail] || 0));
  return v;
}
function oldChoose(head, prevTone) {
  const pool = ctx.cands(head, ctx.G.allowTone ? 0 : prevTone);
  let best = -1, bv = -Infinity;
  for (const id of pool) { const v = oldScore(id, head, prevTone); if (v > bv) { bv = v; best = id; } }
  return best;
}

let seed = 20261129;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
function makePlayer(pCommon, pRare) {
  const know = new Set();
  for (let i = 0; i < DB.n; i++) if (rnd() < (ctx.isCommon(i) ? pCommon : pRare)) know.add(i);
  return know;
}

function runGame(chooser, know, start) {
  ctx.resetGame();
  ctx.PF = ctx.newProfile();
  ctx.RP = Object.create(null);
  if (!ctx.userPlay(DB.words[start])) return null;
  const botWords = [];
  for (let step = 0; step < 500; step++) {
    const id = chooser(DB.ends[ctx.G.last] >> 3, ctx.needTone());
    if (id < 0) return { rounds: ctx.G.rounds, botWords, why: 'bot' };
    botWords.push(id);
    ctx.play(id, 'bot');
    if (!ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).length) {
      return { rounds: ctx.G.rounds, botWords, why: 'bot' };
    }
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) return { rounds: ctx.G.rounds, botWords, why: 'user' };
    ctx.userPlay(DB.words[pool[Math.floor(Math.random() * pool.length)]]);
    if (ctx.G.over) return { rounds: ctx.G.rounds, botWords, why: 'over' };
  }
  return { rounds: ctx.G.rounds, botWords, why: 'cap' };
}

const starts = [];
for (let i = 0; i < 40; i++) starts.push(Math.floor(Math.random() * DB.n));

function report(name, chooser, pc, pr) {
  const know = makePlayer(pc, pr);
  let sum = 0, common = 0, tot = 0, deadTail = 0, byUser = 0;
  const rounds = [];
  for (const s of starts) {
    const r = runGame(chooser, know, s);
    if (!r) continue;
    rounds.push(r.rounds); sum += r.rounds;
    if (r.why === 'user') byUser++;
    for (const id of r.botWords) {
      tot++;
      if (ctx.isCommon(id)) common++;
      if (!DB.commonAt[DB.ends[id] >> 3]) deadTail++;
    }
  }
  rounds.sort((a, b) => a - b);
  return {
    name, avg: sum / rounds.length, med: rounds[rounds.length >> 1], max: rounds[rounds.length - 1],
    commonPct: common / tot * 100, deadPct: deadTail / tot * 100, byUser, tot,
  };
}

console.log('玩家模型：认识 35% 常用成语 + 2% 冷门成语（约 2 650 条）\n');
const rows = [
  report('旧策略', oldChoose, 0.35, 0.02),
  report('新策略', ctx.choose, 0.35, 0.02),
];
console.log('策略   | 平均轮数 | 中位 | 最长 | 机器出词中常用占比 | 落点无常用出口');
for (const r of rows) {
  console.log(`${r.name} | ${r.avg.toFixed(1).padStart(7)} 轮 | ${String(r.med).padStart(3)} | `
    + `${String(r.max).padStart(3)} | ${r.commonPct.toFixed(1).padStart(15)}% | ${r.deadPct.toFixed(1).padStart(13)}%`);
}

console.log('\n不同水平的玩家（旧 → 新，平均轮数）：');
console.log('pCommon | 认识条数 | 旧策略 | 新策略');
for (const [pc, pr] of [[0.10, 0.003], [0.15, 0.005], [0.25, 0.01], [0.35, 0.02], [0.5, 0.03], [0.7, 0.05]]) {
  const a = report('old', oldChoose, pc, pr);
  const b = report('new', ctx.choose, pc, pr);
  const know = (() => { let n = 0; for (let i = 0; i < DB.n; i++) if (ctx.isCommon(i) ? pc : pr) n++; return n; })();
  console.log(`${pc.toFixed(2)}    | ${String(Math.round(know * 0.5)).padStart(6)} 条 | `
    + `${a.avg.toFixed(1).padStart(6)} | ${b.avg.toFixed(1).padStart(6)}`);
}
