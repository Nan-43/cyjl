// 九类人群 × 100 局：看接龙次数随局数怎么长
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
const cloud = {};
const fetchMock = async (url, opts) => {
  const body = opts && opts.method === 'POST' ? JSON.parse(opts.body) : null;
  const name = body ? body.name : decodeURIComponent((url.split('name=')[1] || ''));
  if (!name) return { ok: false, status: 400, json: async () => ({ error: 'name' }) };
  if (body) cloud[name] = Math.max((cloud[name] || 0) + 1, body.rounds | 0);
  return { ok: true, status: 200, json: async () => ({ name, rounds: cloud[name] || 0 }) };
};
const ctx = {
  document, window: { scrollTo() {} }, console, setTimeout, clearTimeout, JSON, Math, Object,
  Int32Array, Float64Array, isNaN, Promise, fetch: fetchMock,
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } },
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const DB = ctx.DB;
const N = DB.n;

// 确定性 PRNG（mulberry32）
function prng(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

// 常用库 / 冷门库
const commonIds = [], rareIds = [];
for (let i = 0; i < N; i++) (ctx.isCommon(i) ? commonIds : rareIds).push(i);

function shuffle(arr, rnd) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const t = a[i]; a[i] = a[j]; a[j] = t;
  }
  return a;
}

// 认识 nKnow 条，其中 ratio 来自常用库，其余来自冷门库
function makePlayer(nKnow, ratio, seed) {
  const rnd = prng(seed);
  const nC = Math.round(nKnow * ratio), nR = nKnow - nC;
  const know = new Set();
  for (const id of shuffle(commonIds, rnd).slice(0, nC)) know.add(id);
  for (const id of shuffle(rareIds, rnd).slice(0, nR)) know.add(id);
  return know;
}

const CAP = 400;
const NOSB = process.argv.indexOf('--nosb') >= 0;

/* 玩家会从「机器打出来的词」里学到新成语——这正是接龙当学习游戏的意义。
   学得快慢跟词有多常用有关：越常用的词越容易记住。
   一局之内先记个印象（pSee），收局时再复习一遍（pReview）。 */
const P_SEE = 0.45, P_REVIEW = 0.25;

function playGame(know, rnd) {
  ctx.resetGame();
  if (NOSB) { ctx.PF.games = 0; ctx.PF.sum = 0; }   // 实验：让机器不知道玩家水平
  const knownArr = Array.from(know);
  const start = knownArr[Math.floor(rnd() * knownArr.length)];
  if (!ctx.userPlay(DB.words[start])) return 0;
  const seen = new Set();
  for (let step = 0; step < CAP; step++) {
    const head = DB.ends[ctx.G.last] >> 3;
    const id = ctx.choose(head, ctx.needTone());
    if (id < 0) break;
    ctx.play(id, 'bot');
    // 看到机器这个词：有一定概率当场记住
    if (!know.has(id)) {
      seen.add(id);
      const easy = ctx.commonness(id);            // 0..1，常用词高
      if (rnd() < P_SEE * (0.25 + 0.75 * easy)) know.add(id);
    }
    ctx.G.faced = DB.ends[ctx.G.last] >> 3;      // botTurn 里就是这么记的
    const pool = ctx.cands(DB.ends[ctx.G.last] >> 3, ctx.needTone()).filter(x => know.has(x));
    if (!pool.length) break;
    if (!ctx.userPlay(DB.words[pool[Math.floor(rnd() * pool.length)]])) break;
    if (ctx.G.over) break;
  }
  const rounds = ctx.G.rounds;
  if (!ctx.G.over) ctx.endGame('probe', 'bot');  // 触发 finishRound：记失败、累画像
  // 收局复习：这一局见过但没记住的，再给一次机会
  for (const id of seen) {
    if (!know.has(id) && rnd() < P_REVIEW * (0.25 + 0.75 * ctx.commonness(id))) know.add(id);
  }
  return rounds;
}

const TIERS = [
  { name: '初学者', n: 500 },
  { name: '普通人', n: 1000 },
  { name: '熟手', n: 2000 },
];
const RATIOS = [0.7, 0.8, 0.9];
const GAMES = 100;

const only = process.argv[2] ? +process.argv[2] : -1;   // 只跑第几个画像（调试用）

(async () => {
  await new Promise(r => setTimeout(r, 20));
  ctx.setAccount('');
  await new Promise(r => setTimeout(r, 20));
  ctx.acct.name = '';          // 关掉 localStorage 落盘，免得每手 stringify

  const t0 = Date.now();
  const rows = [];
  let k = 0;
  for (const tier of TIERS) {
    for (const ratio of RATIOS) {
      k++;
      if (only > 0 && k !== only) continue;
      const know = makePlayer(tier.n, ratio, 1000 + k);
      ctx.PF = ctx.newProfile();          // 新玩家 = 新画像
      const rnd = prng(7000 + k);
      const games = [], growth = [];
      for (let g = 0; g < GAMES; g++) {
        const before = know.size;
        games.push(playGame(know, rnd));
        growth.push(know.size - before);
      }
      const sum = a => a.reduce((x, y) => x + y, 0);
      const avg = a => sum(a) / a.length;
      const first20 = avg(games.slice(0, 20)), last20 = avg(games.slice(80));
      rows.push({ name: `${tier.name}${tier.n}·常用${Math.round(ratio * 100)}%`,
                  know: know.size, games, first20, last20, growth });
      console.log(`${rows[rows.length - 1].name}  认识 ${tier.n}→${know.size} 条 | ` +
        `前20局 ${first20.toFixed(1)} 轮 → 后20局 ${last20.toFixed(1)} 轮 ` +
        `| 全程均值 ${avg(games).toFixed(1)} 轮 | ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }
  }

  // 每 10 局的均值，看曲线形状
  console.log('\n每 10 局均值：');
  for (const r of rows) {
    const blocks = [];
    for (let b = 0; b < 10; b++) blocks.push(avg(r.games.slice(b * 10, b * 10 + 10)).toFixed(1));
    console.log(r.name.padEnd(22) + blocks.join('  '));
  }
  console.log('\n每 10 局新学会的词数：');
  for (const r of rows) {
    const blocks = [];
    for (let b = 0; b < 10; b++) blocks.push(sum(r.growth.slice(b * 10, b * 10 + 10)));
    console.log(r.name.padEnd(22) + blocks.join('  '));
  }
  function avg(a) { return a.reduce((x, y) => x + y, 0) / a.length; }
  function sum(a) { return a.reduce((x, y) => x + y, 0); }
})();
