// 验证「个性化选词」是否真的让人接得更久
// 模拟一个有词汇量上限的玩家：每个音只认识最眼熟的 K 条成语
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
const store = {};
const document = {
  getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg[id] = reg[id] || fakeEl()),
  createElement: () => fakeEl(), body: { scrollHeight: 0 },
};
const ctx = { document, window: { scrollTo() {} }, console, setTimeout, clearTimeout,
  JSON, Math, Object, Int32Array, Float64Array, isNaN, Promise,
  // 探针里不落盘：每手都 JSON.stringify 画像太慢
  localStorage: { getItem: () => null, setItem: () => {} } };
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const DB = ctx.DB, G = () => ctx.G;
const LOG_MAX = Math.log(1 + 1400);

// 旧策略（改动前的 scoreStudy），用于对照
function oldScore(id, head, prevTone) {
  const g = ctx.G, tail = DB.ends[id] >> 3, r = g.rem[tail];
  let v = 2.0 * Math.log(1 + r) / LOG_MAX
        + 1.2 * Math.log(1 + ctx.minOut(tail)) / LOG_MAX
        + 0.5 * (ctx.natural(id, head) + 1)
        + 1.5 * ctx.commonness(id);
  if ((DB.starts[id] & 7) === prevTone) v += 0.15;
  if (tail === head) v -= 1.0;
  if (g.recent.indexOf(tail) >= 0) v -= 0.45;
  v -= 0.35 * Math.log(1 + (g.sylUsed[tail] || 0));
  return v;
}
function oldChoose(head, prevTone) {
  const pool = ctx.cands(head, ctx.G.allowTone ? 0 : prevTone);
  let best = -1, bv = -Infinity;
  for (const id of pool) { const v = oldScore(id, head, prevTone); if (v > bv) { bv = v; best = id; } }
  return best;
}

// 模拟玩家：每个开头音节只认识 K 条最眼熟的
const knowCache = {};
function makePlayer(K) {
  if (knowCache[K]) return knowCache[K];
  const know = new Set();
  for (const s in DB.byStart) {
    const list = DB.byStart[s].slice().sort((a, b) => ctx.commonness(b) - ctx.commonness(a));
    for (let i = 0; i < Math.min(K, list.length); i++) know.add(list[i]);
  }
  return (knowCache[K] = know);
}
function playerMove(know) {
  const g = ctx.G, head = DB.ends[g.last] >> 3, tone = ctx.needTone();
  const pool = ctx.cands(head, tone).filter(id => know.has(id));
  return pool.length ? pool[Math.floor(Math.random() * pool.length)] : -1;
}

function runGame(chooser, know, start) {
  ctx.resetGame();
  ctx.G.mode = 'study';
  if (!ctx.userPlay(DB.words[start])) return 0;
  for (let step = 0; step < 500; step++) {
    const head = DB.ends[ctx.G.last] >> 3, tone = ctx.needTone();
    const id = chooser(head, tone);
    if (id < 0) { ctx.endGame('bot stuck', 'user'); break; }
    ctx.play(id, 'bot');                    // 机器落子（跳过定时器）
    if (!ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).length) {
      ctx.endGame('user stuck', 'bot'); break;
    }
    const mv = playerMove(know);
    if (mv < 0) { ctx.endGame('user stuck', 'bot'); break; }
    ctx.userPlay(DB.words[mv]);
    if (ctx.G.over) break;
  }
  return ctx.G.rounds;
}

// 开局词固定，避免开局不同带来的噪声
const starts = [];
for (let i = 0; i < 400; i++) starts.push(Math.floor(Math.random() * DB.n));

function avg(chooser, K, n) {
  const know = makePlayer(K);
  let sum = 0, cnt = 0, zero = 0;
  for (let i = 0; i < n; i++) {
    const r = runGame(chooser, know, starts[i % starts.length]);
    if (r === 0) zero++;
    sum += r; cnt++;
  }
  return { avg: sum / cnt, zero };
}

const N = 120;
console.log('玩家词汇量 K = 每个音认识的成语条数\n');
console.log('K\t旧策略\t新策略\t提升');
for (const K of [1, 2, 3, 5, 8, 15]) {
  const a = avg(oldChoose, K, N);
  const b = avg(ctx.choose, K, N);
  console.log(`${K}\t${a.avg.toFixed(1)}\t${b.avg.toFixed(1)}\t${((b.avg / a.avg - 1) * 100).toFixed(0)}%`);
}

// 冷启动（没有任何画像）时也不能变差
console.log('\n冷启动对照（K=5，profile 清空）');
ctx.PF = ctx.newProfile();
const c1 = avg(oldChoose, 5, N);
ctx.PF = ctx.newProfile();
const c2 = avg(ctx.choose, 5, N);
console.log(`旧 ${c1.avg.toFixed(1)} / 新 ${c2.avg.toFixed(1)}`);

// 个性化：让玩家对某些音特别熟/特别生，看机器会不会避开生的
console.log('\n针对性：玩家只熟「yi」音，怕「shi」音');
ctx.PF = ctx.newProfile();
for (let i = 0; i < 6; i++) { ctx.noteAnswer(DB.word2id['一心一意'] !== undefined ? (DB.starts[DB.word2id['一心一意']] >> 3) : 0, 1); }
const bad = DB.word2id['实事求是'];
if (bad !== undefined) { for (let i = 0; i < 6; i++) ctx.noteAnswer(DB.starts[bad] >> 3, -1); }
console.log('  playerFit(怕的音) =', ctx.playerFit(DB.starts[bad] >> 3).toFixed(2));
