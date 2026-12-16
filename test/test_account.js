// 账号同步测试：用假 fetch 模拟 /api/user，验证 GET / POST 与本地回退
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

// 假的云端：模拟 D1，POST 时按 MAX(云端+1, 客户端累计) 合并，PUT 仅同步画像
const cloud = {}, cloudProfiles = {}, cloudReplies = {}, cloudGames = {};
let online = true;
const fetchMock = async (url, opts) => {
  if (!online) throw new Error('offline');
  const method = (opts && opts.method) || 'GET';
  const body = (method === 'POST' || method === 'PUT') ? JSON.parse(opts.body) : null;
  const name = body ? body.name : decodeURIComponent((url.split('name=')[1] || '').split('&')[0]);
  if (!name) return { ok: false, status: 400, json: async () => ({ error: 'name' }) };
  if (method === 'POST') {
    const claimed = Number.isInteger(body.rounds) && body.rounds >= 0 ? body.rounds : 0;
    cloud[name] = Math.max((cloud[name] || 0) + 1, claimed);
    if (body.profile) cloudProfiles[name] = JSON.parse(JSON.stringify(body.profile));
    if (body.replies) cloudReplies[name] = JSON.parse(JSON.stringify(body.replies));
    if (body.game) (cloudGames[name] = cloudGames[name] || []).push(body.game);
  } else if (method === 'PUT') {
    const claimed = Number.isInteger(body.rounds) && body.rounds >= 0 ? body.rounds : 0;
    cloud[name] = Math.max(cloud[name] || 0, claimed);
    if (body.profile) cloudProfiles[name] = JSON.parse(JSON.stringify(body.profile));
    if (body.replies) cloudReplies[name] = JSON.parse(JSON.stringify(body.replies));
  }
  return {
    ok: true,
    status: 200,
    json: async () => ({
      name,
      rounds: cloud[name] || 0,
      profile: cloudProfiles[name] || null,
      replies: cloudReplies[name] || null
    })
  };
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
const tick = () => new Promise(r => setTimeout(r, 30));

(async () => {
  console.log('\n[1] 首次进入自动生成账号');
  await tick();
  check('有默认账号名', !!ctx.acct.name && ctx.acct.name.startsWith('游客-'), ctx.acct.name);
  check('云端连接成功', ctx.acct.cloud === true);
  check('初始局数为 0', ctx.acct.rounds === 0);

  console.log('\n[2] 切换账号并查询');
  ctx.setAccount('小明');
  await tick();
  check('账号名已切换', ctx.acct.name === '小明');
  check('名字已写入 localStorage', ctx.localStorage.store['cyjl.user'] === '小明');
  check('云端查到 0 局', ctx.acct.rounds === 0);

  console.log('\n[3] 打完一局，局数 +1');
  ctx.resetGame();
  ctx.userPlay('不哼不哈');           // 末字 ha 出口为 0，机器接不上
  ctx.botTurn();
  await tick();
  check('对局已结束', ctx.G.over === true);
  check('云端记了 1 局', cloud['小明'] === 1, JSON.stringify(cloud));
  check('界面局数为 1', ctx.acct.rounds === 1, String(ctx.acct.rounds));
  check('本地也存了 1', ctx.localStorage.store['cyjl.rounds.小明'] === '1');
  check('云端已同步保存画像与单局记录',
    cloudProfiles['小明'] && cloudProfiles['小明'].games === 1 && (cloudGames['小明'] || []).length === 1);
  check('单局记录包含胜负与接龙链',
    cloudGames['小明'][0].winner === 'user'
    && Array.isArray(cloudGames['小明'][0].chain)
    && cloudGames['小明'][0].chain.length === 1
    && cloudGames['小明'][0].chain[0][0] === ctx.DB.word2id['不哼不哈']
    && cloudGames['小明'][0].chain[0][1] === 'u');

  console.log('\n[4] 再打一局，局数累加');
  ctx.resetGame();
  ctx.userPlay('不哼不哈');
  ctx.botTurn();
  await tick();
  check('云端累加到 2', cloud['小明'] === 2);
  check('界面局数为 2', ctx.acct.rounds === 2);

  console.log('\n[5] 认输也计一局');
  ctx.resetGame();
  ctx.userPlay('一心一意');
  ctx.giveUp();
  await tick();
  check('对局已结束', ctx.G.over === true);
  check('云端累加到 3', cloud['小明'] === 3, String(cloud['小明']));
  check('界面局数为 3', ctx.acct.rounds === 3);
  check('认输记录 winner=bot 与起手链',
    cloudGames['小明'][2] && cloudGames['小明'][2].winner === 'bot'
    && Array.isArray(cloudGames['小明'][2].chain) && cloudGames['小明'][2].chain[0][0] === ctx.DB.word2id['一心一意']);

  console.log('\n[6] 一手没接就点新一轮，不计');
  ctx.resetGame();
  await tick();
  check('云端仍是 3', cloud['小明'] === 3, String(cloud['小明']));

  console.log('\n[7] 接了几手后点新一轮，计一局');
  ctx.resetGame();
  ctx.userPlay('一心一意');
  ctx.botTurn();
  ctx.resetGame();
  await tick();
  check('云端累加到 4', cloud['小明'] === 4, String(cloud['小明']));
  check('界面局数为 4', ctx.acct.rounds === 4);

  console.log('\n[8] 断网时回退到本地');
  online = false;
  ctx.setAccount('小红');
  await tick();
  check('标记为仅本机', ctx.acct.cloud === false);
  ctx.resetGame();
  ctx.userPlay('不哼不哈');
  ctx.botTurn();
  await tick();
  check('本地局数仍 +1', ctx.localStorage.store['cyjl.rounds.小红'] === '1', ctx.localStorage.store['cyjl.rounds.小红']);
  check('云端没有小红', cloud['小红'] === undefined);

  console.log('\n[9] 跨设备拉取云端学习画像与去重记录');
  online = true;
  const yid = ctx.DB.word2id['一心一意'];
  const yh = ctx.DB.starts[yid] >> 3;
  cloud['跨设备'] = 2;
  cloudProfiles['跨设备'] = {
    ok: { ['s' + yh]: 2 }, bad: {}, kn: { ['s' + yh]: [yid] }, sn: {},
    games: 2, sum: 35, best: 20
  };
  cloudReplies['跨设备'] = { ['s' + yh]: [yid] };
  ctx.setAccount('跨设备');
  await tick();
  check('拉取云端局数', ctx.acct.rounds === 2);
  check('拉取云端学习画像', ctx.PF.games === 2 && ctx.PF.best === 20
    && (ctx.PF.kn['s' + yh] || []).indexOf(yid) >= 0);
  check('拉取云端回复历史', (ctx.RP['s' + yh] || []).indexOf(yid) >= 0);

  console.log('\n[10] 老云端账号自动补传本地画像且不增局数');
  cloud['老账号'] = 3;
  delete cloudProfiles['老账号'];
  ctx.localStorage.store['cyjl.rounds.老账号'] = '3';
  ctx.localStorage.store['cyjl.pf.老账号'] = JSON.stringify({
    ok: { ['s' + yh]: 1 }, bad: {}, kn: { ['s' + yh]: [yid] }, sn: {},
    games: 3, sum: 40, best: 18
  });
  ctx.setAccount('老账号');
  await tick();
  check('局数未被重复累加', cloud['老账号'] === 3);
  check('老账号画像自动 PUT 补传上云',
    cloudProfiles['老账号'] && cloudProfiles['老账号'].games === 3 && cloudProfiles['老账号'].best === 18);

  console.log('\n[11] 离线新学词汇上线后与云端合并');
  const wid = ctx.DB.word2id['万紫千红'];
  const wh = ctx.DB.starts[wid] >> 3;
  const qid = ctx.DB.word2id['千军万马'];
  const qh = ctx.DB.starts[qid] >> 3;
  cloud['合并侠'] = 2;
  cloudProfiles['合并侠'] = {
    ok: { ['s' + wh]: 1 }, bad: {}, kn: { ['s' + wh]: [wid] }, sn: {},
    games: 2, sum: 20, best: 12
  };
  ctx.localStorage.store['cyjl.rounds.合并侠'] = '2';
  ctx.localStorage.store['cyjl.pf.合并侠'] = JSON.stringify({
    ok: { ['s' + qh]: 1 }, bad: {}, kn: { ['s' + qh]: [qid] }, sn: {},
    games: 2, sum: 24, best: 14
  });
  ctx.setAccount('合并侠');
  await tick();
  check('双端词汇合并保留且上传云端',
    cloudProfiles['合并侠'].kn['s' + wh] && cloudProfiles['合并侠'].kn['s' + wh].indexOf(wid) >= 0
    && cloudProfiles['合并侠'].kn['s' + qh] && cloudProfiles['合并侠'].kn['s' + qh].indexOf(qid) >= 0
    && cloudProfiles['合并侠'].best === 14);

  console.log('\n[12] 提示点选记录 h 标记');
  ctx.resetGame();
  ctx.userPlay('一心一意');
  const hPick = ctx.cands(ctx.DB.ends[ctx.G.last] >> 3, 0)[0];
  ctx.pick(hPick);
  await new Promise(r => setTimeout(r, 260));
  check('提示点选记录 u / h / b 三种来源',
    Array.isArray(ctx.G.chain) && ctx.G.chain.length === 3
    && ctx.G.chain[0][1] === 'u'
    && ctx.G.chain[1][0] === hPick && ctx.G.chain[1][1] === 'h'
    && ctx.G.chain[2][1] === 'b');

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
