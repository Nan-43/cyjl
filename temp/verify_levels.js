// 解码验证：新等级表在浏览器端算出来的 commonness / commonOut 是否合理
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

let nz = 0;
const dist = {};
for (let i = 0; i < DB.n; i++) {
  const L = DB.level[i];
  dist[L] = (dist[L] || 0) + 1;
  if (L > 0) nz++;
}
console.log('总条数', DB.n, '| level 非零', nz, '| commonMax', DB.commonMax);
console.log('等级分布', Object.keys(dist).sort((a, b) => b - a).map(k => `${k}:${dist[k]}`).join(' '));

let sylWithCommon = 0;
for (let s = 0; s < DB.syls.length; s++) if ((DB.commonAt[s] || 0) > 0) sylWithCommon++;
console.log('有常用出口的音节', sylWithCommon, '/', DB.syls.length);

const probe = ['一心一意', '画蛇添足', '守株待兔', '亡羊补牢', '自相矛盾', '井底之蛙',
  '对牛弹琴', '掩耳盗铃', '刻舟求剑', '实事求是', '四面八方', '五颜六色',
  '阿鼻地狱', '百世流芳', '继晷焚膏', '短褐穿结', '犁庭扫穴', '安步当车', '蚍蜉撼树'];
console.log('\n探针成语的 commonness / isCommon:');
for (const w of probe) {
  const id = DB.word2id[w];
  if (id === undefined) { console.log(`  ${w} 不在词库`); continue; }
  console.log(`  ${w.padEnd(6)} level=${DB.level[id]} common=${ctx.isCommon(id)} `
    + `commonness=${ctx.commonness(id).toFixed(3)}`);
}

// 常用库覆盖：随机取 20 个音，看 commonAt
console.log('\n随机 12 个音节的常用出口数:');
for (let k = 0; k < 12; k++) {
  const s = Math.floor(Math.random() * DB.syls.length);
  console.log(`  ${DB.syls[s]}  commonAt=${DB.commonAt[s]}  total=${(DB.byStart[DB.syls[s]] || []).length}`);
}
