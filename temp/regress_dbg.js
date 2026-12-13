// 回归测试：锁定第六节修掉的每个 bug，防止以后再犯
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

// 假云端，按 MAX(云端+1, 客户端累计) 合并
const cloud = {};
let online = true;
const fetchMock = async (url, opts) => {
  if (!online) throw new Error('offline');
  const body = opts && opts.method === 'POST' ? JSON.parse(opts.body) : null;
  const name = body ? body.name : decodeURIComponent((url.split('name=')[1] || ''));
  if (!name) return { ok: false, status: 400, json: async () => ({ error: 'name' }) };
  if (body) {
    const claimed = Number.isInteger(body.rounds) && body.rounds >= 0 ? body.rounds : 0;
    cloud[name] = Math.max((cloud[name] || 0) + 1, claimed);
  }
  return { ok: true, status: 200, json: async () => ({ name, rounds: cloud[name] || 0 }) };
};

const ctx = {
  document, window: { scrollTo() {} }, console, setTimeout, clearTimeout, JSON, Math, Object, Int32Array,
  isNaN, Promise, fetch: fetchMock,
  localStorage: { store: {}, getItem(k) { return this.store[k] || null; }, setItem(k, v) { this.store[k] = String(v); } },
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

let fail = 0;
const check = (name, cond, extra) => {
  console.log((cond ? '  ✓ ' : '  ✗ ') + name + (extra ? '  ' + extra : ''));
  if (!cond) fail++;
};
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  await sleep(30);
  const DB = ctx.DB;

  // ---------- P1-b：ui 的调号要落在 i 上 ----------
  console.log('\n[1] 调号位置（P1-b）');
  const tm = ctx.toneMark;
  check('gui4 → guì', tm('gui', 4) === 'guì', tm('gui', 4));
  check('shui3 → shuǐ', tm('shui', 3) === 'shuǐ', tm('shui', 3));
  check('dui4 → duì', tm('dui', 4) === 'duì', tm('dui', 4));
  check('hui2 → huí', tm('hui', 2) === 'huí', tm('hui', 2));
  check('liu2 → liú（iu 分支没被带坏）', tm('liu', 2) === 'liú', tm('liu', 2));
  check('jiu3 → jiǔ', tm('jiu', 3) === 'jiǔ', tm('jiu', 3));
  check('tone 5 不标调', tm('de', 5) === 'de', tm('de', 5));

  // ---------- P1-c：ü 音节必须是 lv/lve/nv/nve ----------
  console.log('\n[2] ü 音节编码（P1-c）');
  const syls = DB.syls;
  ['lv', 'lve', 'nv', 'nve'].forEach(s => check('有 ' + s, syls.indexOf(s) >= 0));
  ['luv', 'luve', 'nuv', 'nuve'].forEach(s => check('没有假音节 ' + s, syls.indexOf(s) < 0));
  check('lv4 显示 lǜ', tm('lv', 4) === 'lǜ', tm('lv', 4));
  check('lve4 显示 lüè', tm('lve', 4) === 'lüè', tm('lve', 4));
  check('nve4 显示 nüè', tm('nve', 4) === 'nüè', tm('nve', 4));
  const lvWords = DB.words.filter((w, i) => (DB.ends[i] >> 3) === syls.indexOf('lv'));
  check('lv 结尾的成语能被正确显示', lvWords.length > 0 &&
    lvWords.every((w, k) => ctx.say(DB.ends[DB.word2id[w]]) === 'lǜ'), lvWords.length + ' 条');

  // ---------- P2-d：yie 假音节必须消失 ----------
  console.log('\n[3] 源数据拼音笔误（P2-d）');
  check('没有 yie 音节', syls.indexOf('yie') < 0);
  check('闭壁清野读 yě 结尾', (DB.ends[DB.word2id['闭壁清野']] >> 3) === syls.indexOf('ye'));
  check('成家立业读 yè 结尾', (DB.ends[DB.word2id['成家立业']] >> 3) === syls.indexOf('ye'));
  check('枝附叶著读 yè 结尾', (DB.ends[DB.word2id['枝附叶著']] >> 3) === syls.indexOf('ye'));
  check('每个音节都至少有一条以它开头',
    syls.every((s, i) => (DB.byStart[i] || []).length > 0),
    syls.filter((s, i) => !(DB.byStart[i] || []).length).join(','));

  // ---------- P1-a：220ms 内点「新一轮」不能空盘落子 ----------
  console.log('\n[4] 定时器竞态（P1-a）');
  ctx.resetGame();
  ctx.userPlay('一心一意');
  const head = DB.ends[ctx.G.last] >> 3;
  const opt = ctx.cands(head, 0)[0];
  ctx.pick(opt);                       // 排了一个 220ms 后的机器回合
  ctx.resetGame();                     // 立刻点新一轮
  check('新一轮后 last 归位', ctx.G.last === -1, String(ctx.G.last));
  await sleep(320);                    // 等过原来的 220ms
  check('过期定时器没有落子', ctx.G.last === -1 && ctx.G.rounds === 0,
    'last=' + ctx.G.last + ' rounds=' + ctx.G.rounds);
  check('棋盘仍然是空的', ctx.chainEl.children.length === 0, ctx.chainEl.children.length + ' 个气泡');

  // 正常路径不能被一起取消掉
  ctx.resetGame();
  ctx.userPlay('一心一意');
  ctx.pick(ctx.cands(DB.ends[ctx.G.last] >> 3, 0)[0]);
  await sleep(320);
  check('正常点选后机器照常应一手', ctx.G.rounds === 2, 'rounds=' + ctx.G.rounds);

  // ---------- P3-h：轻声在严格模式下不设限 ----------
  console.log('\n[5] 轻声（P3-h）');
  const lightId = DB.words.findIndex((w, i) => (DB.ends[i] & 7) === 5 && (DB.byStart[DB.ends[i] >> 3] || []).length > 0);
  if (lightId < 0) {
    check('词库里有末字轻声的成语', false);
  } else {
    ctx.resetGame();
    ctx.G.last = lightId;
    ctx.G.allowTone = false;
    check('轻声不强制同调', ctx.needTone() === 0, 'needTone=' + ctx.needTone());
    const pool = ctx.cands(DB.ends[lightId] >> 3, ctx.needTone());
    check('轻声后面还有候选可接', pool.length > 0, pool.length + ' 条');
    check('严格模式照样拒绝异调',
      (() => {
        const other = DB.words.findIndex((w, i) => (DB.ends[i] & 7) === 2 && (DB.starts[i] & 7) !== 2);
        return other >= 0 && ctx.userPlay(DB.words[other]) === false;
      })());
  }

  // ---------- P3-g：离线局数不会让云端掉队 ----------
  console.log('\n[6] 账号局数漂移（P3-g）');
  ctx.setAccount('离线侠');
  await sleep(30);
  online = false;
  console.log('  DBG after setAccount acct=', ctx.acct.rounds, 'store=', JSON.stringify(ctx.localStorage.store));
  for (let i = 0; i < 5; i++) {         // 断网打 5 局
    ctx.resetGame();
    ctx.userPlay('不哼不哈');
    ctx.botTurn();
    await sleep(10);
    console.log('  DBG i='+i+' store=', ctx.localStorage.store['cyjl.rounds.离线侠'], 'acct=', ctx.acct.rounds);
  }
  check('断网时本地记到 5', ctx.localStorage.store['cyjl.rounds.离线侠'] === '5',
    ctx.localStorage.store['cyjl.rounds.离线侠']);
  online = true;
  ctx.resetGame();                      // 恢复联网，再打一局
  ctx.userPlay('不哼不哈');
  ctx.botTurn();
  await sleep(50);
  check('联网后云端追上本地而不是只 +1', cloud['离线侠'] === 6, String(cloud['离线侠']));
  check('界面局数一致', ctx.acct.rounds === 6, String(ctx.acct.rounds));

  // ---------- P3-f：死代码清干净 ----------
  console.log('\n[7] 死代码（P3-f）');
  check('DB 里没有 byEnd', DB.byEnd === undefined);
  check('源码里没有 byEnd', appJs.indexOf('byEnd') < 0);

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
