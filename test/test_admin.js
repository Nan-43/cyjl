// 管理查询页测试：验证主页面无入口按钮，以及 /admin 解码展示各账号画像、已会成语与每局记录
const fs = require('fs'), vm = require('vm'), path = require('path');

const distDir = path.join(__dirname, '..', 'dist');
const mainHtml = fs.readFileSync(path.join(distDir, 'index.html'), 'utf8');
const adminHtml = fs.readFileSync(path.join(distDir, 'admin.html'), 'utf8');

let fail = 0;
const check = (name, cond, extra) => {
  console.log((cond ? '  ✓ ' : '  ✗ ') + name + (extra ? '  ' + extra : ''));
  if (!cond) fail++;
};

console.log('\n[1] 主界面严格不包含查询入口');
check('主页面不含 admin.html', mainHtml.indexOf('admin.html') < 0);
check('主页面不含 /admin', mainHtml.indexOf('/admin') < 0);
check('主页面不含「账号数据查询」', mainHtml.indexOf('账号数据查询') < 0);
check('管理页存在且不含 byEnd 死代码', adminHtml.indexOf('byEnd') < 0);

const jsonText = adminHtml.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs = adminHtml.match(/<script>\s*\n?([\s\S]*?)<\/script>/g)
  .map(s => s.replace(/^<script[^>]*>|<\/script>$/g, '')).filter(s => s.includes('decodeAccount')).pop();

function fakeEl() {
  return {
    children: [], _html: '', textContent: '', hidden: false, disabled: false, value: '',
    className: '', dataset: {}, onclick: null, onchange: null, oninput: null, style: {},
    addEventListener() {}, focus() {},
    set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; }
  };
}
const reg = {};
const document = {
  getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg[id] = reg[id] || fakeEl()),
  createElement: () => fakeEl()
};

// 先建一次词典查真实成语 id
const tmpCtx = { document, console, JSON, Int32Array, Int8Array, Math, Object, Date, isNaN, Promise, fetch: async () => ({ ok: false, status: 404, json: async () => ({}) }) };
vm.createContext(tmpCtx);
// 只执行到 encode/decode 前？简单起见我们直接共享一套 mock fetch 并运行 appJs
const sampleList = [
  { name: '测试号', rounds: 2, has_profile: true, games: 2, sum: 35, best: 20, known_count: 2, seen_count: 1, ok_syls: 2, bad_syls: 1, game_rows: 1, created_at: '2026-12-16T08:00:00Z', updated_at: '2026-12-16T09:00:00Z' },
  { name: '11', rounds: 3, has_profile: false, games: 0, sum: 0, best: 0, known_count: 0, seen_count: 0, ok_syls: 0, bad_syls: 0, game_rows: 0, created_at: '2026-12-16T08:24:39Z', updated_at: '2026-12-16T08:40:53Z' }
];

let sampleDetails = {};
const fetchMock = async (url) => {
  if (url.indexOf('list=1') >= 0) {
    return { ok: true, status: 200, json: async () => ({ users: sampleList, total: sampleList.length }) };
  }
  const m = url.match(/name=([^&]+)/);
  const name = m ? decodeURIComponent(m[1]) : '';
  if (sampleDetails[name]) {
    return { ok: true, status: 200, json: async () => sampleDetails[name] };
  }
  return { ok: true, status: 200, json: async () => ({ name, rounds: 0, exists: false, profile: null, replies: null, history: [] }) };
};

const reg2 = {};
const doc2 = {
  getElementById: id => id === 'bundle' ? { textContent: jsonText } : (reg2[id] = reg2[id] || fakeEl()),
  createElement: () => fakeEl()
};
const ctx = {
  document: doc2, console, JSON, Int32Array, Int8Array, Math, Object, Date, Array, String, Number,
  isNaN, encodeURIComponent, decodeURIComponent, URLSearchParams, URL, Promise, fetch: fetchMock
};
vm.createContext(ctx);
vm.runInContext(appJs, ctx);

const tick = () => new Promise(r => setTimeout(r, 30));

(async () => {
  await tick();
  const DB = ctx.DB;
  let idYi = -1, idHao = -1, idRare = -1;
  for (let i = 0; i < DB.n; i++) {
    if (DB.words[i] === '一心一意') idYi = i;
    if (DB.words[i] === '好高骛远') idHao = i;
    if (idRare < 0 && DB.level[i] === 0) idRare = i;
  }
  const sYi = DB.starts[idYi] >> 3;
  const sHao = DB.starts[idHao] >> 3;
  const sRare = DB.starts[idRare] >> 3;

  sampleDetails['测试号'] = {
    name: '测试号',
    rounds: 2,
    exists: true,
    created_at: '2026-12-16T08:00:00Z',
    updated_at: '2026-12-16T09:00:00Z',
    profile: {
      ok: { ['s' + sYi]: 3 },
      bad: { ['s' + sHao]: 2 },
      kn: { ['s' + sYi]: [idYi], ['s' + sRare]: [idRare] },
      sn: { ['s' + sHao]: [[idHao, 1.5, 1, 4]] },
      games: 2,
      sum: 35,
      best: 20
    },
    replies: { ['s' + sYi]: [idYi] },
    history: [
      { id: 1, steps: 15, mode: 'study', allow_tone: 1, stuck_syl: 'hao', winner: 'bot', chain: [[idYi, 'u'], [idHao, 'h'], [idRare, 'b']], played_at: '2026-12-16T08:30:00Z' },
      { id: 2, steps: 20, mode: 'battle', allow_tone: 0, stuck_syl: '', winner: 'user', chain: [[idYi, 'u']], played_at: '2026-12-16T09:00:00Z' }
    ]
  };
  sampleDetails['11'] = {
    name: '11',
    rounds: 3,
    exists: true,
    created_at: '2026-12-16T08:24:39Z',
    updated_at: '2026-12-16T08:40:53Z',
    profile: null,
    replies: null,
    history: []
  };

  console.log('\n[2] 词库解码与转义检查');
  check('词库共 30870 条', DB.n === 30870, String(DB.n));
  check('toneMark(gui, 4) === guì', ctx.toneMark('gui', 4) === 'guì');
  check('esc 转义 XSS 字符串', ctx.esc('<img src=x onerror="1">') === '&lt;img src=x onerror=&quot;1&quot;&gt;');

  console.log('\n[3] 账号列表加载');
  await ctx.loadAccountList();
  check('列表读取成功', ctx.state.list.length === 2);
  check('列表 HTML 含账号名', reg2['acct-list']._html.indexOf('测试号') >= 0 && reg2['acct-list']._html.indexOf('未同步画像') >= 0);

  console.log('\n[4] 查询并解码完整学习画像、会词与每局记录');
  const d = await ctx.loadAccount('测试号');
  check('已会成语总数 2（常用 1 + 生僻 1）', d.known.length === 2 && d.knownCommon === 1 && d.knownRare === 1);
  check('待巩固成语 1 条', d.seen.length === 1 && d.seen[0].word === '好高骛远');
  check('薄弱音节命中 bad 音节', d.weakSyls.some(s => s.sylId === sHao));
  check('擅长音节命中 ok 音节', d.strongSyls.some(s => s.sylId === sYi));
  check('replies 解码正确', d.replies.length === 1 && d.replies[0].words[0].word === '一心一意');
  check('每局接龙链与角色标签解码正确',
    d.history.length === 2
    && d.history[0].chain.length === 3
    && d.history[0].chain[0].roleText === '手打'
    && d.history[0].chain[1].roleText === '提示'
    && d.history[0].chain[2].roleText === '电脑'
    && d.history[1].winner === 'user');
  check('画像页含趋势 SVG', reg2['detail']._html.indexOf('<svg ') >= 0);
  ctx.switchTab('known');
  check('切换到会的成语 Tab 含「一心一意」', reg2['detail']._html.indexOf('一心一意') >= 0);
  ctx.switchTab('history');
  check('切换到每局记录 Tab 含「查看本局接龙」与「提示」',
    reg2['detail']._html.indexOf('查看本局接龙') >= 0 && reg2['detail']._html.indexOf('提示') >= 0);
  const exp = ctx.buildExportPayload(d);
  check('导出 payload 完整', exp.known_idioms.length === 2 && exp.history.length === 2);

  console.log('\n[5] 老账号与不存在账号容错');
  const d11 = await ctx.loadAccount('11');
  check('老账号 11 渲染提示且不报错', d11.exists && !d11.hasProfile && reg2['detail']._html.indexOf('画像尚未上云') >= 0);
  const dMissing = await ctx.loadAccount('不存在99');
  check('不存在账号渲染提示', dMissing && !dMissing.exists && reg2['detail']._html.indexOf('账号不存在') >= 0);

  console.log(fail === 0 ? '\n全部通过' : `\n${fail} 项失败`);
  process.exit(fail ? 1 : 0);
})();
