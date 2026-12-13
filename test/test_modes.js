// 新功能测试：四个候选、两种模式、严格同调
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
    querySelector() { return { dataset: { mode: 'normal' } }; },
    set innerHTML(v) { this._html = v; this.children = []; }, get innerHTML() { return this._html; } };
}
const reg = {};
const document = {
  getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg[id] = reg[id] || fakeEl()),
  createElement: () => fakeEl(), body: { scrollHeight: 0 },
};
const ctx = { document, window: { scrollTo() {} }, console, setTimeout, clearTimeout, JSON, Math, Object, Int32Array, isNaN };
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const DB = ctx.DB;
let fail = 0;
function check(name, cond, extra) {
  console.log((cond ? '  ✓ ' : '  ✗ ') + name + (extra ? '  ' + extra : ''));
  if (!cond) fail++;
}

// ---------- 1. 四个候选 ----------
console.log('\n[1] 四选一候选');
ctx.resetGame();
ctx.userPlay('一心一意');
const head = DB.ends[ctx.G.last] >> 3;
const opts = ctx.makeOptions(head, 0);
check('返回 4 个', opts.length === 4, `实际 ${opts.length}`);
check('互不重复', new Set(opts).size === 4);
const tails = opts.map(id => DB.ends[id] >> 3);
check('末字读音两两不同', new Set(tails).size === tails.length,
  tails.map(t => DB.syls[t]).join(' / '));
check('全部能接上', opts.every(id => (DB.starts[id] >> 3) === head));
check('没有原地打转', tails.every(t => t !== head));
opts.forEach(id => console.log('     ', DB.words[id], '→', DB.syls[DB.ends[id] >> 3]));
const exits = opts.map(id => ctx.G.rem[DB.ends[id] >> 3]);
check('每个候选的出口都不少于 30 条', exits.every(r => r >= 30), exits.join(','));

// ---------- 2. 正常模式能持续多久 ----------
console.log('\n[2] 正常接龙（一路点第一个候选）');
ctx.resetGame();
ctx.userPlay('一心一意');
let stuck = 0, loops = 0, seq = [];
for (let i = 0; i < 300; i++) {
  const h = DB.ends[ctx.G.last] >> 3;
  const list = ctx.makeOptions(h, 0);
  if (!list.length) { stuck = 1; break; }
  const pick = list[0];
  if ((DB.ends[pick] >> 3) === h) loops++;
  seq.push(DB.syls[DB.ends[pick] >> 3]);
  ctx.userPlay(DB.words[pick]);      // 用户接这一手（不走 pick 的 220ms 定时器）
  ctx.botTurn();                     // 机器应对
  if (ctx.G.over) break;
}
const distinct = new Set(seq).size;
check('300 步内没有卡死', stuck === 0, `步数 ${seq.length}`);
check('首尾同音没有连成串', loops === 0, `原地打转 ${loops} 次`);
let run = 1, maxRun = 1;
for (let i = 1; i < seq.length; i++) {
  run = seq[i] === seq[i - 1] ? run + 1 : 1;
  if (run > maxRun) maxRun = run;
}
check('同一个音不会连着出现 3 次以上', maxRun < 3, `最长连 ${maxRun} 次`);
// 尾音分散度：既不能老在同一个音上打转，也不该要求固定条数（步数本身随随机性波动）。
// 标定：连跑 20 次 300 步，尾音种类 43–48 种（均值 46），最热的音占 21%–23%。
// 之前写成 distinct/步数 >= 0.28 是错的——300 步最多也就 47 种，比值必然只有 0.15 左右，
// 那个阈值无论实现多好都过不了。改成「种类数 + 最热音占比」两个都卡。
const share = {};
for (const s of seq) share[s] = (share[s] || 0) + 1;
const maxShare = Math.max(...Object.values(share)) / seq.length;
check('用到的尾音足够分散', distinct >= 30, `${distinct} 种 / ${seq.length} 步`);
check('没有哪个音被反复用烂', maxShare < 0.35,
  `最热的音占 ${(maxShare * 100).toFixed(0)}%`);

// ---------- 3. 严格同调 ----------
console.log('\n[3] 关闭「允许谐音」');
ctx.resetGame();
ctx.G.allowTone = false;
ctx.userPlay('一心一意');
const h3 = DB.ends[ctx.G.last] >> 3, t3 = DB.ends[ctx.G.last] & 7;
const strict = ctx.cands(h3, t3);
check('候选全部同调', strict.every(id => (DB.starts[id] & 7) === t3),
  `${strict.length} 条`);
const loose = ctx.cands(h3, 0);
check('严格模式范围更小', strict.length < loose.length, `${strict.length} vs ${loose.length}`);
const wrong = strict.length ? DB.words[strict.find(id => (DB.starts[id] & 7) !== t3)] : null;
check('严格模式选不到异调成语', !wrong);

// ---------- 4. 对抗模式 ----------
console.log('\n[4] 对抗模式');
let botWin = 0, userWin = 0, totalRounds = 0;
for (let game = 0; game < 60; game++) {
  ctx.resetGame();
  ctx.G.mode = 'battle';
  const w0 = DB.words[Math.floor(Math.random() * DB.n)];
  if (!ctx.userPlay(w0)) continue;
  for (let r = 0; r < 400; r++) {
    ctx.botTurn();
    if (ctx.G.over) { ctx.G.winner === 'bot' ? botWin++ : userWin++; break; }
    const h = DB.ends[ctx.G.last] >> 3;
    const pool = ctx.cands(h, 0);
    if (!pool.length) { botWin++; break; }
    const pick = pool[Math.floor(Math.random() * pool.length)];
    if (!ctx.userPlay(DB.words[pick])) throw new Error('拒绝合法输入');
  }
  totalRounds += ctx.G.rounds;
}
check('对抗模式能正常结束', botWin + userWin > 0, `机器赢 ${botWin} 局 / 输 ${userWin} 局`);
console.log(`     平均 ${(totalRounds / 60).toFixed(0)} 步`);

// 对抗模式的一局样例
ctx.resetGame();
ctx.G.mode = 'battle';
ctx.userPlay('一心一意');
let trace = ['一心一意'];
for (let r = 0; r < 40 && !ctx.G.over; r++) {
  ctx.botTurn();
  if (ctx.G.over) break;
  trace.push('→' + DB.words[ctx.G.last]);
  const h = DB.ends[ctx.G.last] >> 3;
  const pool = ctx.cands(h, 0);
  if (!pool.length) break;
  ctx.userPlay(DB.words[pool[0]]);
  trace.push('→' + DB.words[ctx.G.last]);
}
console.log('     样例：' + trace.slice(0, 8).join(' '));
console.log('     结局：' + (ctx.G.winner === 'bot' ? '机器赢' : '机器输') + `，共 ${ctx.G.rounds} 轮`);

console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
process.exit(fail ? 1 : 0);
