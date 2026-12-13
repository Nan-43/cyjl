// 快速冒烟：加载、开局、接三轮、非法输入校验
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
const ctx = { document, window: { scrollTo() {} }, console, setTimeout, clearTimeout, JSON, Math, Object, Int32Array, isNaN };
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const t0 = Date.now();
const DB = ctx.DB;
console.log(`加载并建索引 ${Date.now() - t0} ms | ${DB.n} 条 | ${DB.syls.length} 音节`);

// 1. 开局
ctx.resetGame();
console.log('开局输入「一心一意」:', ctx.userPlay('一心一意'));
let t = Date.now();
ctx.botTurn();
console.log('机器回应:', DB.words[ctx.G.last], '| 用时', Date.now() - t, 'ms');

// 2. 连续三轮机器决策耗时
for (let i = 0; i < 3; i++) {
  const need = DB.ends[ctx.G.last] >> 3;
  const pool = (DB.byStart[need] || []).filter(id => !ctx.G.used[id]);
  const uw = DB.words[pool[0]];
  ctx.userPlay(uw);
  t = Date.now();
  ctx.botTurn();
  const bw = DB.words[ctx.G.last];
  const okLink = (DB.starts[ctx.G.last] >> 3) === (DB.ends[DB.word2id[uw]] >> 3);
  console.log(`第 ${i + 2} 手: ${uw} → ${bw} | ${Date.now() - t} ms | 链接${okLink ? "合法" : "非法"} | 出口 ${ctx.G.rem[DB.ends[ctx.G.last] >> 3]}`);
}

// 3. 非法输入
ctx.resetGame();
console.log('词库外:', ctx.userPlay('子虚乌有不存在'));
ctx.userPlay('一心一意');
console.log('首字不符:', ctx.userPlay('万紫千红'));
console.log('重复:', ctx.userPlay('一心一意'));
console.log('带标点输入:', ctx.userPlay('八仙过海，各显神通') || '（词库中无此条，属正常）');

// 4. 死路演示：找一条末字极罕见的
const rare = DB.words.findIndex((w, i) => ctx.G.rem[DB.ends[i] >> 3] === 0);
if (rare >= 0) console.log('示例：单条出口为 0 的成语', DB.words[rare]);
