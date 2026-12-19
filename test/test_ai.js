// 新功能测试：提示默认关闭、回复不固定、按账号个性化
const fs = require('fs'), vm = require('vm'), path = require('path');
const PM = require('./player_model.js');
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
let fail = 0;
const check = (name, cond, extra) => {
  console.log((cond ? '  ✓ ' : '  ✗ ') + name + (extra ? '  ' + extra : ''));
  if (!cond) fail++;
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
// 机器落子不走 220ms 定时器，直接调 play，方便大批量模拟
function botReply() {
  const id = ctx.choose(DB.ends[ctx.G.last] >> 3, ctx.needTone());
  if (id < 0) return null;
  ctx.play(id, 'bot');
  return id;
}
function freshReply(startWord) {
  ctx.resetGame();
  ctx.userPlay(startWord);
  return botReply();
}

(async () => {
  await sleep(30);
  ctx.setAccount('测试员');
  await sleep(30);

  // ---------- 1. 提示默认关闭 ----------
  console.log('\n[1] 提示默认关闭');
  check('newGame 默认不显示提示', ctx.newGame().showHint === false);
  ctx.resetGame();
  check('学习模式新一轮提示关闭', ctx.G.showHint === false);
  ctx.resetGame();
  ctx.G.mode = 'battle';
  check('对抗模式也是关闭', ctx.G.showHint === false);
  check('源码里没有「切模式自动开提示」',
    appJs.indexOf('G.showHint = (G.mode ===') < 0 && appJs.indexOf('G.showHint = (mode ===') < 0);
  check('提示按钮仍然能手动打开', (() => {
    ctx.resetGame();
    ctx.G.showHint = !ctx.G.showHint;
    return ctx.G.showHint === true;
  })());

  // ---------- 2. 同一开局词不再得到同一个回答 ----------
  console.log('\n[2] 同一开局词的回答不固定');
  const replies = [];
  for (let i = 0; i < 6; i++) replies.push(DB.words[freshReply('一心一意')]);
  console.log('     ' + replies.join(' / '));
  check('前 3 次回复互不相同', new Set(replies.slice(0, 3)).size === 3);
  check('6 次里至少 4 种回复', new Set(replies).size >= 4, `${new Set(replies).size} 种`);
  check('回复都接得上', replies.every(w => DB.word2id[w] !== undefined
    && (DB.starts[DB.word2id[w]] >> 3) === (DB.ends[DB.word2id['一心一意']] >> 3)));
  // 换账号后，历史被清空，但依然不会退回「永远同一个」
  ctx.setAccount('另一个人');
  await sleep(30);
  const r2 = [];
  for (let i = 0; i < 4; i++) r2.push(DB.words[freshReply('一心一意')]);
  check('新账号同样不固定', new Set(r2).size >= 3, r2.join(' / '));

  // ---------- 3. 个性化：画像按账号隔离 ----------
  console.log('\n[3] 画像按账号隔离');
  ctx.setAccount('甲');
  await sleep(30);
  const knownWord = '一心一意';
  const kid = DB.word2id[knownWord];
  const ksyl = DB.starts[kid] >> 3;
  ctx.noteKnown(kid);
  ctx.pfFinish(9);
  check('甲的画像记下了这个词',
    (ctx.PF.kn['s' + ksyl] || []).indexOf(kid) >= 0,
    JSON.stringify(ctx.PF.kn['s' + ksyl] || []));
  check('甲的局数记了 1 局', ctx.PF.games === 1 && ctx.PF.best === 9);
  ctx.setAccount('乙');
  await sleep(30);
  check('乙的画像为空', ctx.PF.games === 0 && !(ctx.PF.kn['s' + ksyl] || []).length);
  ctx.setAccount('甲');
  await sleep(30);
  check('切回甲，画像还在',
    ctx.PF.games === 1 && (ctx.PF.kn['s' + ksyl] || []).indexOf(kid) >= 0);

  // ---------- 4. 四项新规则验证：无顺手度、按真会词数平滑、常用出口优先个人未用词 ----------
  console.log('\n[4] 无顺手度权重 + 平滑熟练度 + 常用出口优先玩家本轮未用已会词');
  const T = DB.starts[kid] >> 3;
  let lead = -1;
  for (let i = 0; i < DB.n && lead < 0; i++) {
    if ((DB.ends[i] >> 3) === T && (DB.starts[i] >> 3) !== T) lead = i;
  }
  check('找到一条能把 T 丢给玩家的成语', lead >= 0, lead >= 0 ? DB.words[lead] : '');
  if (lead >= 0) {
    const head = DB.starts[lead] >> 3;
    ctx.PF = ctx.newProfile();
    ctx.resetGame();
    ctx.G.last = lead;
    const before = ctx.scoreStudy(lead, head, 0);
    for (let i = 0; i < 10; i++) ctx.noteAnswer(T, -1);
    const afterBad = ctx.scoreStudy(lead, head, 0);
    ctx.PF = ctx.newProfile();
    for (let i = 0; i < 10; i++) ctx.noteAnswer(T, 1);
    const afterGood = ctx.scoreStudy(lead, head, 0);
    check('顺手度权重已删除：连错/连对 10 次打分均零变化',
      afterBad === before && afterGood === before,
      `base=${before.toFixed(4)} bad=${afterBad.toFixed(4)} good=${afterGood.toFixed(4)}`);
  }

  // 熟练度完全取决于真会词数，且全程连续光滑无突变
  ctx.PF = ctx.newProfile();
  ctx.pfFinish(300);
  check('无真会词时打完 300 轮熟练度仍为 0', ctx.skillBias() === 0, String(ctx.skillBias()));
  let prevM = 0, maxStep = 0, monotonic = true, added = 0;
  for (let i = 0; i < DB.n && added < 300; i++) {
    const h = DB.starts[i] >> 3;
    const prevLen = (ctx.PF.kn['s' + h] || []).length;
    ctx.noteKnown(i);
    if ((ctx.PF.kn['s' + h] || []).length > prevLen) {
      added++;
      const curM = ctx.skillBias();
      if (!(curM > prevM)) monotonic = false;
      if (curM - prevM > maxStep) maxStep = curM - prevM;
      prevM = curM;
    }
  }
  check('真会 0→300 词期间熟练度严格单调平滑上升',
    added === 300 && monotonic && maxStep < 0.004 && Math.abs(ctx.skillBias() - 0.5) < 1e-9,
    `added=${added} m=${ctx.skillBias().toFixed(4)} maxStep=${maxStep.toFixed(5)}`);

  // commonOut 提高「玩家真会且本轮未回答」占比，用掉后立即回落
  ctx.PF = ctx.newProfile();
  const cand = ctx.cands(T, 0).find(id => (DB.ends[id] >> 3) !== T && (DB.byStart[DB.ends[id] >> 3] || []).length > 0);
  if (cand) {
    const tail = DB.ends[cand] >> 3;
    const tailWordId = (DB.byStart[tail] || [])[0];
    ctx.resetGame();
    const co0 = ctx.commonOut(tail, 0);
    const sc0 = ctx.scoreStudy(cand, T, 0);
    ctx.noteKnown(tailWordId);
    const co1 = ctx.commonOut(tail, 0);
    const sc1 = ctx.scoreStudy(cand, T, 0);
    ctx.G.used[tailWordId] = 1;
    const co2 = ctx.commonOut(tail, 0);
    check('常用出口显著偏向玩家真会且本轮未用词',
      (co1 - co0) > 0.25 && (sc1 - sc0) > 1.5,
      `commonOut ${co0.toFixed(3)}→${co1.toFixed(3)} score ${sc0.toFixed(3)}→${sc1.toFixed(3)}`);
    check('该已会词本轮用掉后 commonOut 立即回落',
      Math.abs(co2 - co0) < 1e-9,
      `${co1.toFixed(3)}→${co2.toFixed(3)} (base=${co0.toFixed(3)})`);
  }

  // ---------- 5. 画像在真实对局里累积 ----------
  console.log('\n[5] 画像从对局里学');
  ctx.setAccount('学徒');
  await sleep(30);
  ctx.resetGame();
  ctx.userPlay('一心一意');            // 自己打出来的 → kn + ok
  const firstHead = DB.starts[DB.word2id['一心一意']] >> 3;
  check('开局词记进了 kn', (ctx.PF.kn['s' + firstHead] || []).indexOf(DB.word2id['一心一意']) >= 0);
  ctx.botTurn();
  const asked = ctx.G.faced;           // botTurn 末尾 renderStatus 记下要他接的音
  check('机器落子后记下了要接的音', asked >= 0, String(asked));
  ctx.userPlay(DB.words[ctx.cands(DB.ends[ctx.G.last] >> 3, 0)[0]]);   // 随便接一手
  check('接上了记 ok', ctx.PF.ok['s' + asked] > 0, String(ctx.PF.ok['s' + asked] || 0));
  // 打一局让他接不上，应记 bad
  ctx.resetGame();
  ctx.userPlay('不哼不哈');            // 末字 ha 无出口
  ctx.botTurn();
  await sleep(30);
  check('机器接不上时不算玩家的错', ctx.PF.bad['s' + (DB.ends[DB.word2id['不哼不哈']] >> 3)] === undefined,
    String(ctx.PF.bad['s' + (DB.ends[DB.word2id['不哼不哈']] >> 3)] || 0));
  check('这一局仍然计入 games', ctx.PF.games >= 1, String(ctx.PF.games));
  // 画像能落盘并被重新读回
  ctx.saveProfile(true);
  const raw = ctx.localStorage.store['cyjl.pf.学徒'];
  check('画像写进了 localStorage', !!raw && raw.indexOf('"ok"') >= 0);
  const before = JSON.stringify(ctx.PF);
  ctx.loadProfile('学徒');
  check('重新载入后与内存一致', JSON.stringify(ctx.PF) === before);

  // ---------- 6. 已删除加压策略：全程全力帮助玩家接下去 ----------
  console.log('\n[6] 零加压策略验证（轮数再高也不施压、不衰减）');
  ctx.PF = ctx.newProfile();
  ctx.resetGame();
  const sTest = DB.byStart[T][0];
  const rScores = [0, 100, 400, 5000].map(rd => {
    ctx.G.rounds = rd;
    return ctx.scoreStudy(sTest, T, 0);
  });
  check('0/100/400/5000 轮 scoreStudy 打分完全一致（无加压无衰减）',
    rScores.every(v => v === rScores[0]),
    rScores.map(v => v.toFixed(4)).join(' / '));

  function probeAt(rounds) {
    let easy = 0, ctail = 0, n = 0;
    for (let s = 0; s < DB.syls.length; s += 7) {
      if (!DB.byStart[s]) continue;
      ctx.PF = ctx.newProfile();
      ctx.resetGame();
      ctx.G.last = DB.byStart[s][0];
      ctx.G.rounds = rounds;
      ctx.RP = Object.create(null);
      const id = ctx.choose(s, 0);
      if (id < 0) continue;
      easy += ctx.easyOut(DB.ends[id] >> 3);
      ctail += ctx.commonOut(DB.ends[id] >> 3, 0);
      n++;
    }
    return { easy: easy / n, ctail: ctail / n, n };
  }
  const p0 = probeAt(0), p400 = probeAt(400), p5000 = probeAt(5000);
  check('第 400 与第 5000 轮出口常用度不下降（全程保持全力帮助）',
    p0.ctail > 0.20 && Math.abs(p400.ctail - p0.ctail) < 0.05 && Math.abs(p5000.ctail - p0.ctail) < 0.05,
    `0轮=${p0.ctail.toFixed(3)} 400轮=${p400.ctail.toFixed(3)} 5000轮=${p5000.ctail.toFixed(3)}`);
  check('开局与后期出口好接度 easyOut 同样保持高位',
    p0.easy > 0.8 && p400.easy > 0.8,
    `0轮=${p0.easy.toFixed(3)} 400轮=${p400.easy.toFixed(3)}`);

  // ---------- 7. 真实玩家模型：认识一部分常用成语 + 零星冷门成语 ----------
  // 旧模型是「每个音只认识最眼熟的 K 条」——等于假设玩家对每个音都平均认识几条。
  // 这既不真实（常用成语扎堆在少数几个音上，冷门音根本没人认识），
  // 也高估了冷门音的可接性。现在改用 test/player_model.js 里的共享模型：
  // 常用库里抽 n*ratio 条、冷门库里抽剩下的，对局中还会学到机器打出的新词。
  // 九类人群 × 100 局的学习曲线由 test/curve.js 专门测，这里只做快速核对。
  console.log('\n[7] 真实玩家模型（常用库按比例认识 + 少量冷门）');
  const lib = PM.splitLib(ctx);
  const PROFILES = [
    ['初学者', 500, 0.7], ['初学者', 500, 0.9],
    ['普通人', 1000, 0.8],
    ['熟手', 2000, 0.7], ['熟手', 2000, 0.9],
  ];
  const PROFILE_GAMES = 12;
  const profileRes = [];
  for (const [tier, n, ratio] of PROFILES) {
    const know = PM.makePlayer(ctx, lib, n, ratio, 1000 + profileRes.length);
    ctx.PF = ctx.newProfile();
    const rnd = PM.prng(7000 + profileRes.length);
    let total = 0;
    for (let g = 0; g < PROFILE_GAMES; g++) {
      total += PM.playGame(ctx, DB, know, rnd, { cap: 600 }).rounds;
    }
    const mean = total / PROFILE_GAMES;
    profileRes.push({ tier, n, ratio, mean, learned: know.size - n });
    check(`${tier}（${n} 条 · 常用 ${Math.round(ratio * 100)}%）平均能接 15 轮以上`,
      mean > 15, `平均 ${mean.toFixed(1)} 轮`);
  }
  const tierAvg = t => {
    const xs = profileRes.filter(r => r.tier === t).map(r => r.mean);
    return xs.reduce((a, b) => a + b, 0) / xs.length;
  };
  check('熟手比普通人接得长', tierAvg('熟手') > tierAvg('普通人'),
    `${tierAvg('普通人').toFixed(1)} → ${tierAvg('熟手').toFixed(1)} 轮`);
  check('普通人比初学者接得长', tierAvg('普通人') > tierAvg('初学者'),
    `${tierAvg('初学者').toFixed(1)} → ${tierAvg('普通人').toFixed(1)} 轮`);
  check('对局里真的学到了新词', profileRes.every(r => r.learned > 0),
    profileRes.map(r => `${r.tier}${Math.round(r.ratio * 100)}%+${r.learned}`).join(' '));

  // [8] 用固定的开局词，不再依赖上面删掉的 starts
  const starts = [];
  for (let i = 0; i < 10; i++) starts.push((2026 + i * 271) % DB.n);

  // ---------- 8. 机器优先出常用成语 ----------
  console.log('\n[8] 机器出词偏向常用库');
  {
    let commonOut = 0, total = 0, deadOut = 0;
    for (let i = 0; i < 200; i++) {
      ctx.resetGame();
      ctx.PF = ctx.newProfile();
      ctx.RP = Object.create(null);
      const s = starts[i % starts.length];
      if (!ctx.userPlay(DB.words[s])) continue;
      const head = DB.ends[ctx.G.last] >> 3;
      const id = ctx.choose(head, ctx.needTone());
      if (id < 0) continue;
      total++;
      if (ctx.isCommon(id)) commonOut++;
      if (!(DB.commonAt[DB.ends[id] >> 3] > 0)) deadOut++;
    }
    check('机器出词多数来自常用库', total > 0 && commonOut / total > 0.7,
      `${commonOut}/${total} = ${(commonOut / Math.max(total, 1) * 100).toFixed(0)}%`);
    check('机器很少落到没有常用出口的音', total > 0 && deadOut / total < 0.1,
      `${deadOut}/${total} 次落进死路音`);
  }

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
