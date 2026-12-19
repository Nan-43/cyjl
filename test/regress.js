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
  const lvTone = { 2: 'lǘ', 3: 'lǚ', 4: 'lǜ', 5: 'lü' };
  const lvIds = [];
  for (let i = 0; i < DB.n; i++) if ((DB.ends[i] >> 3) === syls.indexOf('lv')) lvIds.push(i);
  const badLv = lvIds.filter(i => ctx.say(DB.ends[i]) !== lvTone[DB.ends[i] & 7]);
  check('lv 结尾的成语都按声调正确显示', lvIds.length > 0 && badLv.length === 0,
    lvIds.length + ' 条，错 ' + badLv.length + ' 条' + (badLv.length ? '：' + DB.words[badLv[0]] : ''));

  // ---------- P2-d：yie 假音节必须消失 ----------
  console.log('\n[3] 源数据拼音笔误（P2-d）');
  check('没有 yie 音节', syls.indexOf('yie') < 0);
  check('闭壁清野读 yě 结尾', (DB.ends[DB.word2id['闭壁清野']] >> 3) === syls.indexOf('ye'));
  check('成家立业读 yè 结尾', (DB.ends[DB.word2id['成家立业']] >> 3) === syls.indexOf('ye'));
  check('枝附叶著第二个音是 yè', (DB.starts[DB.word2id['枝附叶著']] >> 3) === syls.indexOf('zhi'));
  const noHead = syls.filter((s, i) => !(DB.byStart[i] || []).length);
  check('无出口音节只剩源数据固有的 6 个（修复感戴二天 gǎ→gǎn 后暴露 ga）', noHead.join(',') === 'cou,fou,ga,ha,niang,nou', noHead.join(','));

  // j/q/x/y 后面不会出现 ü：源数据把 jù/xú/yú 误写成 jǜ/xǘ/yǘ，解析时已纠正
  check('没有 jv/xv/yv 假音节', !['jv', 'xv', 'yv'].some(s => syls.indexOf(s) >= 0));
  // 这 5 条的 ü 音在词中不在首尾，只能查编码后的明细表
  const coded = fs.readFileSync(path.join(__dirname, '..', 'out', 'idioms_coded.csv'), 'utf8')
    .split(String.fromCharCode(10)).map(l => l.replace(String.fromCharCode(13), ''))
    .filter(Boolean).slice(1).map(l => l.split(','));
  const rowOf = w => coded.find(c => c[1] === w) || [];
  check('卑谄足恭不含 jv', rowOf('卑谄足恭').join(',').indexOf('jv') < 0);
  check('城北徐公不含 xv', rowOf('城北徐公').join(',').indexOf('xv') < 0);
  check('歌于斯哭于斯不含 yv', rowOf('歌于斯，哭于斯').join(',').indexOf('yv') < 0);
  check('明细表里没有任何 jv/xv/yv', !coded.some(c => /(^|,)(jv|xv|yv)(,|$)/.test(c.join(','))));
  check('只有 n/l 后面保留 ü', syls.filter(s => s.indexOf('v') >= 0)
    .every(s => s[0] === 'l' || s[0] === 'n'), syls.filter(s => s.indexOf('v') >= 0).join(','));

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
  check('棋盘仍然是空的', ctx.chainEl._html === '', JSON.stringify(ctx.chainEl._html));

  // 正常路径不能被一起取消掉
  ctx.resetGame();
  ctx.userPlay('一心一意');
  ctx.pick(ctx.cands(DB.ends[ctx.G.last] >> 3, 0)[0]);
  await sleep(320);
  check('正常点选后机器照常应一手', ctx.G.rounds === 3, 'rounds=' + ctx.G.rounds);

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
  for (let i = 0; i < 5; i++) {         // 断网打 5 局
    ctx.resetGame();
    ctx.userPlay('不哼不哈');
    ctx.botTurn();
    await sleep(10);
  }
  check('断网时本地记到 5', ctx.localStorage.store['cyjl.rounds.离线侠'] === '5',
    ctx.localStorage.store['cyjl.rounds.离线侠']);
  check('断网时界面也到 5', ctx.acct.rounds === 5, String(ctx.acct.rounds));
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

  // ---------- [8] 全库拼音体检与重点词修复 ----------
  console.log('\n[8] 全库拼音体检与重点词修复');
  const expectHT = [
    ['物美价廉', 'wu', 4, 'lian', 2],
    ['各有所长', 'ge', 4, 'chang', 2],
    ['官运亨通', 'guan', 1, 'tong', 1],
    ['以德报德', 'yi', 3, 'de', 2],
    ['味同嚼蜡', 'wei', 4, 'la', 4],
    ['贩夫走卒', 'fan', 4, 'zu', 2],
    ['不越雷池', 'bu', 4, 'chi', 2],
    ['内圣外王', 'nei', 4, 'wang', 2],
    ['苍白无力', 'cang', 1, 'li', 4],
    ['虚晃一枪', 'xu', 1, 'qiang', 1],
  ];
  expectHT.forEach(([w, hs, ht, ts, tt]) => {
    const id = DB.word2id[w];
    const gotH = syls[DB.starts[id] >> 3], gotHT = DB.starts[id] & 7;
    const gotT = syls[DB.ends[id] >> 3], gotTT = DB.ends[id] & 7;
    check(`${w} 首尾拼音正确 (${hs}${ht} → ${ts}${tt})`,
      gotH === hs && gotHT === ht && gotT === ts && gotTT === tt,
      `${gotH}${gotHT} → ${gotT}${gotTT}`);
  });
  ['puo', 'jion', 'xhao', 'bui', 'yie', 'jv', 'xv', 'yv'].forEach(bad => {
    check('音节表不含非法拼写 ' + bad, syls.indexOf(bad) < 0);
  });

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
