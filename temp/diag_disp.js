// 定标 test_modes [2] 的「尾音分散度」：多跑几次看分布，选一个不抖的阈值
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

const rows = [];
for (let run = 0; run < 20; run++) {
  ctx.setAccount('');
  ctx.acct.name = '';
  ctx.PF = ctx.newProfile();
  ctx.resetGame();
  const start = DB.byStart[0][0];
  ctx.userPlay(DB.words[start]);
  const seq = [], count = Object.create(null);
  for (let i = 0; i < 300; i++) {
    const h = DB.ends[ctx.G.last] >> 3;
    const list = ctx.makeOptions(h, 0);
    if (!list.length) break;
    const pick = list[0];
    seq.push(DB.syls[DB.ends[pick] >> 3]);
    const t = DB.ends[pick] >> 3;
    count[t] = (count[t] || 0) + 1;
    ctx.userPlay(DB.words[pick]);
    ctx.botTurn();
    if (ctx.G.over) break;
  }
  const distinct = new Set(seq).size;
  const maxCount = Math.max(...Object.values(count));
  rows.push({ steps: seq.length, distinct, ratio: distinct / seq.length, maxCount, maxShare: maxCount / seq.length });
}
const avg = f => rows.reduce((a, r) => a + f(r), 0) / rows.length;
console.log('20 次跑的分布：');
console.log(`  步数      ${Math.min(...rows.map(r => r.steps))}–${Math.max(...rows.map(r => r.steps))} 均值 ${avg(r => r.steps).toFixed(0)}`);
console.log(`  尾音种类  ${Math.min(...rows.map(r => r.distinct))}–${Math.max(...rows.map(r => r.distinct))} 均值 ${avg(r => r.distinct).toFixed(1)}`);
console.log(`  种类/步数 ${Math.min(...rows.map(r => r.ratio)).toFixed(3)}–${Math.max(...rows.map(r => r.ratio)).toFixed(3)} 均值 ${avg(r => r.ratio).toFixed(3)}`);
console.log(`  最热的音  ${Math.min(...rows.map(r => r.maxCount))}–${Math.max(...rows.map(r => r.maxCount))} 次，占比 ${Math.min(...rows.map(r => r.maxShare)).toFixed(3)}–${Math.max(...rows.map(r => r.maxShare)).toFixed(3)}`);
