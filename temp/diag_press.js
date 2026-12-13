// 看看「难度爬升」到底该用什么指标衡量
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

function measure(rounds, sb) {
  let cw = 0, easy = 0, nonCommon = 0, n = 0;
  for (let s = 0; s < DB.syls.length; s += 7) {
    if (!DB.byStart[s]) continue;
    ctx.PF = ctx.newProfile();
    if (sb) { ctx.PF.games = 20; ctx.PF.sum = 20 * (sb > 0 ? 300 : 30); }  // 固定水平
    ctx.resetGame();
    ctx.G.last = DB.byStart[s][0];
    ctx.G.rounds = rounds;
    ctx.RP = Object.create(null);
    const id = ctx.choose(s, 0);
    if (id < 0) continue;
    cw += ctx.commonness(id);
    easy += ctx.easyOut(DB.ends[id] >> 3);
    if (!ctx.isCommon(id)) nonCommon++;
    n++;
  }
  return { cw: cw / n, easy: easy / n, nonCommon: nonCommon / n, n };
}

for (const sb of [0, -1, 1]) {
  for (const r of [0, 40, 100, 200, 400]) {
    const m = measure(r, sb);
    console.log(`sb=${sb} rounds=${String(r).padStart(3)}  chosen commonness ${m.cw.toFixed(3)}  tail easyOut ${m.easy.toFixed(3)}  非常用 ${(m.nonCommon * 100).toFixed(0)}%`);
  }
  console.log('');
}
