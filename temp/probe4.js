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
const VS = ['luv', 'luve', 'nuv', 'nuve'];
const isUi = s => s.endsWith('ui');
let uiWord = 0, uiEnd = 0, vWord = 0, vEnd = 0;
const ex = [];
for (let i = 0; i < DB.n; i++) {
  const f = DB.syls[DB.starts[i] >> 3], e = DB.syls[DB.ends[i] >> 3];
  if (isUi(f) || isUi(e)) { uiWord++; if (isUi(e)) uiEnd++; }
  if (VS.indexOf(f) >= 0 || VS.indexOf(e) >= 0) { vWord++; if (VS.indexOf(e) >= 0) vEnd++; }
  if (ex.length < 6 && (isUi(e) || VS.indexOf(e) >= 0)) ex.push([DB.words[i], f + '/' + e, ctx.say(DB.ends[i])]);
}
console.log('ui 相关成语', uiWord, '其中末字是 ui', uiEnd);
console.log('luv/luve/nuv/nuve 相关', vWord, '末字', vEnd);
console.log('示例', ex);
console.log('dui4 ->', ctx.say(DB.syls.indexOf('dui') * 8 + 4));
console.log('shui3 ->', ctx.say(DB.syls.indexOf('shui') * 8 + 3));
console.log('gui4 ->', ctx.say(DB.syls.indexOf('gui') * 8 + 4));
