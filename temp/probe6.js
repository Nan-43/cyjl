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
    set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; } };
}
const reg = {};
const document = {
  getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg[id] = reg[id] || fakeEl()),
  createElement: () => fakeEl(), body: { scrollHeight: 0 },
};
const ctx = { document, window: { scrollTo() {} }, console, setTimeout, JSON, Math, Object,
  Int32Array, isNaN, Promise,
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } } };
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const DB = ctx.DB;
// 场景：点候选后 220ms 内立刻点「新一轮」
ctx.resetGame();
ctx.userPlay('一心一意');
const list = ctx.makeOptions(DB.ends[ctx.G.last] >> 3, 0);
ctx.pick(list[0]);          // 用户点选，内部 setTimeout(botTurn, 220)
ctx.resetGame();            // 220ms 内点新一轮
console.log('新一轮后立刻：last=', ctx.G.last, 'rounds=', ctx.G.rounds, 'over=', ctx.G.over);
setTimeout(() => {
  console.log('220ms 后：last=', ctx.G.last, 'rounds=', ctx.G.rounds,
    'lastWord=', ctx.G.last >= 0 ? DB.words[ctx.G.last] : '(无)');
  // 同一竞态：输入提交后立刻重开
  ctx.resetGame();
  ctx.userPlay('一心一意');
  ctx.pick(ctx.makeOptions(DB.ends[ctx.G.last] >> 3, 0)[0]);
  ctx.resetGame();
  setTimeout(() => {
    console.log('第二次 220ms 后：last=', ctx.G.last, 'rounds=', ctx.G.rounds);
  }, 260);
}, 260);
