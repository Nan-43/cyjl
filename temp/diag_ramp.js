// 定标：难度爬升断言该用什么阈值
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

function measure(rounds, games, sum) {
  let easy = 0, ctail = 0, cw = 0, n = 0;
  for (let s = 0; s < DB.syls.length; s += 7) {
    if (!DB.byStart[s]) continue;
    ctx.PF = ctx.newProfile();
    if (games) { ctx.PF.games = games; ctx.PF.sum = sum; }
    ctx.resetGame();
    ctx.G.last = DB.byStart[s][0];
    ctx.G.rounds = rounds;
    ctx.RP = Object.create(null);
    const id = ctx.choose(s, 0);
    if (id < 0) continue;
    easy += ctx.easyOut(DB.ends[id] >> 3);
    ctail += ctx.commonOut(DB.ends[id] >> 3);
    cw += ctx.commonness(id);
    n++;
  }
  return { easy: easy / n, ctail: ctail / n, cw: cw / n };
}
const fmt = m => `easy ${m.easy.toFixed(3)}  commonOut ${m.ctail.toFixed(3)}  出词常用度 ${m.cw.toFixed(3)}`;
console.log('sb=0（新玩家）');
for (const r of [0, 50, 100, 150, 200, 300, 400, 600]) {
  console.log(`  rounds=${String(r).padStart(3)}  ` + fmt(measure(r, 0, 0)));
}
console.log('sb=-1（新手，平均 30 轮）');
for (const r of [0, 150, 300]) console.log(`  rounds=${String(r).padStart(3)}  ` + fmt(measure(r, 20, 20 * 30)));
console.log('sb=+1（老手，平均 300 轮）');
for (const r of [0, 150, 300]) console.log(`  rounds=${String(r).padStart(3)}  ` + fmt(measure(r, 20, 20 * 300)));
