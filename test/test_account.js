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

// 假的云端：模拟 D1，POST 时按 MAX(云端+1, 客户端累计) 合并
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

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
