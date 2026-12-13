// press 到底改变了什么：直接对比「同一局面、press=0 与 press=1」选出的词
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
  fetch: async () => ({ ok: false, status: 503, json: async () => ({}) }),
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } },
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);
const DB = ctx.DB;

// 直接复刻 scoreStudy，press 作为参数，便于对比
function scoreStudyAt(id, head, prevTone, rounds, sb, press) {
  const tail = DB.ends[id] >> 3, r = ctx.G.rem[tail];
  const ramp = 1 / (1 + rounds / 40);
  const easy = ctx.easyOut(tail), knows = ctx.pfKnows(tail);
  const cw = ctx.commonness(id), ctail = ctx.commonOut(tail);
  const relax = 1 / (1 + 0.7 * press);
  let v = 1.0 * Math.log(1 + r) / ctx.LOG_MAX
        + (1.6 - 0.45 * sb) * ramp * easy
        + 2.2 * ramp * ctail * relax
        + (1.1 - 0.25 * sb) * ramp * ctx.playerFit(tail)
        + 1.5 * ramp * knows
        - press * (1.4 * easy + 0.6 * knows)
        + (2.6 - 0.9 * sb) * cw * relax
        + 0.4 * (ctx.natural(id, head) + 1)
        + 0.6 * Math.log(1 + ctx.minOut(tail)) / ctx.LOG_MAX;
  if ((DB.starts[id] & 7) === prevTone) v += 0.15;
  if (tail === head) v -= 1.2;
  if (ctx.G.recent.indexOf(tail) >= 0) v -= 0.5;
  v -= 0.35 * Math.log(1 + (ctx.G.sylUsed[tail] || 0));
  return v;
}

function pickBest(head, rounds, sb, press) {
  ctx.PF = ctx.newProfile();
  ctx.resetGame();
  ctx.G.last = DB.byStart[head][0];
  ctx.G.rounds = rounds;
  ctx.RP = Object.create(null);
  const pool = ctx.cands(head, 0);
  let best = -1, bv = -Infinity;
  for (const id of pool) {
    const v = scoreStudyAt(id, head, 0, rounds, sb, press);
    if (v > bv) { bv = v; best = id; }
  }
  return best;
}

const rows = [];
for (let s = 0; s < DB.syls.length; s++) {
  if (!DB.byStart[s]) continue;
  const a = pickBest(s, 0, 0, 0), b = pickBest(s, 400, 0, 1.0);
  if (a < 0 || b < 0) continue;
  rows.push({
    same: a === b,
    cwA: ctx.commonness(a), cwB: ctx.commonness(b),
    easyA: ctx.easyOut(DB.ends[a] >> 3), easyB: ctx.easyOut(DB.ends[b] >> 3),
    tailA: ctx.commonOut(DB.ends[a] >> 3), tailB: ctx.commonOut(DB.ends[b] >> 3),
  });
}
const avg = f => rows.reduce((x, r) => x + f(r), 0) / rows.length;
console.log(`样本 ${rows.length} 个音节`);
console.log(`选同一个词的比例 ${(rows.filter(r => r.same).length / rows.length * 100).toFixed(0)}%`);
console.log(`出词常用度  ${avg(r => r.cwA).toFixed(3)} → ${avg(r => r.cwB).toFixed(3)}`);
console.log(`出口 easyOut ${avg(r => r.easyA).toFixed(3)} → ${avg(r => r.easyB).toFixed(3)}`);
console.log(`出口 commonOut ${avg(r => r.tailA).toFixed(3)} → ${avg(r => r.tailB).toFixed(3)}`);
