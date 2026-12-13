// 更真实的玩家模型：认识「常用成语库」的一部分 + 少量冷门成语。
// 旧模型是「每个音只认识最眼熟的 K 条」——等于假设玩家对每个音都平均认识几条，
// 既不真实（常用成语扎堆在某些音上），也高估了冷门音的可接性。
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

// 确定性伪随机，保证每次跑出同一批玩家
let seed = 20261129;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }

// 玩家模型：常用库（level>=3）每条以 pCommon 的概率认识；冷门（level<3）以 pRare 的概率认识。
// pCommon=0.35 大约等于「认得三分之一常用成语」，接近普通成年人；
// pRare=0.02 表示冷门成语零星认识几个。
function makePlayer(pCommon, pRare) {
  const know = new Set();
  for (let i = 0; i < DB.n; i++) {
    const p = ctx.isCommon(i) ? pCommon : pRare;
    if (rnd() < p) know.add(i);
  }
  return know;
}

function playerMove(know, head, tone) {
  const pool = ctx.cands(head, tone).filter(id => know.has(id));
  return pool.length ? pool[Math.floor(Math.random() * pool.length)] : -1;
}

function runGame(know, start) {
  ctx.resetGame();
  ctx.PF = ctx.newProfile();
  ctx.RP = Object.create(null);
  if (!ctx.userPlay(DB.words[start])) return { rounds: 0, why: 'start' };
  for (let step = 0; step < 500; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = ctx.choose(head, ctx.needTone());
    if (id < 0) return { rounds: ctx.G.rounds, why: 'bot' };
    ctx.play(id, 'bot');
    if (!ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).length) {
      return { rounds: ctx.G.rounds, why: 'bot' };
    }
    const mv = playerMove(know, DB.ends[ctx.G.last] >> 3, ctx.needTone());
    if (mv < 0) return { rounds: ctx.G.rounds, why: 'user' };
    ctx.userPlay(DB.words[mv]);
    if (ctx.G.over) return { rounds: ctx.G.rounds, why: 'over' };
  }
  return { rounds: ctx.G.rounds, why: 'cap' };
}

const starts = [];
for (let i = 0; i < 40; i++) starts.push(Math.floor(Math.random() * DB.n));

console.log('玩家模型：认识 pCommon 比例的常用成语 + pRare 比例的冷门成语\n');
console.log('pCommon pRare | 认识条数 | 平均轮数 | 中位 | 最长 | 断在玩家 | 断在机器');
for (const [pc, pr] of [[0.15, 0.005], [0.25, 0.01], [0.35, 0.02], [0.5, 0.03], [0.7, 0.05], [0.9, 0.08]]) {
  const know = makePlayer(pc, pr);
  const res = [];
  let byUser = 0, byBot = 0;
  for (const s of starts) {
    const r = runGame(know, s);
    res.push(r.rounds);
    if (r.why === 'user') byUser++;
    if (r.why === 'bot' || r.why === 'cap') byBot++;
  }
  res.sort((a, b) => a - b);
  const avg = res.reduce((a, b) => a + b, 0) / res.length;
  console.log(`${pc.toFixed(2)}    ${pr.toFixed(3)} | ${String(know.size).padStart(6)} 条 | `
    + `${avg.toFixed(1).padStart(7)} 轮 | ${String(res[res.length >> 1]).padStart(3)} | `
    + `${String(res[res.length - 1]).padStart(3)} | ${String(byUser).padStart(8)} | ${String(byBot).padStart(6)}`);
}
