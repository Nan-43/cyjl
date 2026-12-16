// GET  /api/user?list=1[&q=...]         → 查询账号列表摘要
// GET  /api/user?name=xxx[&history=1]   → 查询该账号的局数、学习画像与每局记录
// POST /api/user → 局数 +1 并同步画像与本局明细，返回最新数据
// PUT  /api/user → 仅同步画像/回复记录（不累加局数）
// 依赖 Pages Functions 的 D1 绑定，变量名必须是 DB

function json(body, status) {
  return new Response(JSON.stringify(body), {
    status: status || 200,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store'
    }
  });
}

// 2–20 个字符：中英文、数字、下划线、连字符
const NAME_RE = /^[\w\u4e00-\u9fa5-]{2,20}$/;

function parseJsonObj(raw) {
  if (!raw || typeof raw !== 'string') return null;
  try {
    const v = JSON.parse(raw);
    return (v && typeof v === 'object' && !Array.isArray(v)) ? v : null;
  } catch (e) {
    return null;
  }
}

function parseJsonArr(raw) {
  if (!raw || typeof raw !== 'string') return null;
  try {
    const v = JSON.parse(raw);
    return Array.isArray(v) ? v : null;
  } catch (e) {
    return null;
  }
}

function serializeProfile(o) {
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  const clean = {
    ok: (o.ok && typeof o.ok === 'object' && !Array.isArray(o.ok)) ? o.ok : {},
    bad: (o.bad && typeof o.bad === 'object' && !Array.isArray(o.bad)) ? o.bad : {},
    kn: (o.kn && typeof o.kn === 'object' && !Array.isArray(o.kn)) ? o.kn : {},
    sn: (o.sn && typeof o.sn === 'object' && !Array.isArray(o.sn)) ? o.sn : {},
    games: Number.isFinite(o.games) && o.games >= 0 ? Math.floor(o.games) : 0,
    sum: Number.isFinite(o.sum) && o.sum >= 0 ? o.sum : 0,
    best: Number.isFinite(o.best) && o.best >= 0 ? Math.floor(o.best) : 0
  };
  const s = JSON.stringify(clean);
  return s.length <= 200000 ? s : null;
}

function serializeReplies(o) {
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  const s = JSON.stringify(o);
  return s.length <= 50000 ? s : null;
}

function serializeChain(arr) {
  if (!Array.isArray(arr) || !arr.length) return null;
  const clean = [];
  for (let i = 0; i < arr.length && clean.length < 500; i++) {
    const item = arr[i];
    if (!Array.isArray(item) || item.length < 2) continue;
    const id = item[0];
    const who = item[1];
    if (!Number.isInteger(id) || id < 0 || id >= 100000) continue;
    if (who !== 'u' && who !== 'h' && who !== 'b') continue;
    clean.push([id, who]);
  }
  if (!clean.length) return null;
  const s = JSON.stringify(clean);
  return s.length <= 30000 ? s : null;
}

function summarizeProfile(prof) {
  if (!prof) {
    return { has_profile: false, games: 0, sum: 0, best: 0, known_count: 0, seen_count: 0, ok_syls: 0, bad_syls: 0 };
  }
  let known = 0;
  if (prof.kn && typeof prof.kn === 'object') {
    for (const k in prof.kn) if (Array.isArray(prof.kn[k])) known += prof.kn[k].length;
  }
  let seen = 0;
  if (prof.sn && typeof prof.sn === 'object') {
    for (const k in prof.sn) if (Array.isArray(prof.sn[k])) seen += prof.sn[k].length;
  }
  const okSyls = prof.ok && typeof prof.ok === 'object' ? Object.keys(prof.ok).length : 0;
  const badSyls = prof.bad && typeof prof.bad === 'object' ? Object.keys(prof.bad).length : 0;
  return {
    has_profile: true,
    games: Number.isFinite(prof.games) ? prof.games : 0,
    sum: Number.isFinite(prof.sum) ? prof.sum : 0,
    best: Number.isFinite(prof.best) ? prof.best : 0,
    known_count: known,
    seen_count: seen,
    ok_syls: okSyls,
    bad_syls: badSyls
  };
}

export async function onRequestGet({ request, env }) {
  if (!env.DB) return json({ error: 'D1 binding "DB" is missing' }, 500);
  const url = new URL(request.url);

  if (url.searchParams.get('list') === '1') {
    const q = (url.searchParams.get('q') || '').trim().slice(0, 40);
    let rows;
    if (q) {
      const like = '%' + q.replace(/[\\%_]/g, '\\$&') + '%';
      rows = await env.DB
        .prepare(
          "SELECT u.name, u.rounds, u.profile, u.created_at, u.updated_at, " +
          "(SELECT COUNT(*) FROM games g WHERE g.name = u.name) AS game_rows " +
          "FROM users u WHERE u.name LIKE ? ESCAPE '\\' ORDER BY u.updated_at DESC LIMIT 200"
        )
        .bind(like)
        .all();
    } else {
      rows = await env.DB
        .prepare(
          'SELECT u.name, u.rounds, u.profile, u.created_at, u.updated_at, ' +
          '(SELECT COUNT(*) FROM games g WHERE g.name = u.name) AS game_rows ' +
          'FROM users u ORDER BY u.updated_at DESC LIMIT 200'
        )
        .all();
    }
    const users = ((rows && rows.results) || []).map(function (r) {
      const s = summarizeProfile(parseJsonObj(r.profile));
      return {
        name: r.name,
        rounds: r.rounds,
        has_profile: s.has_profile,
        games: s.games,
        sum: s.sum,
        best: s.best,
        known_count: s.known_count,
        seen_count: s.seen_count,
        ok_syls: s.ok_syls,
        bad_syls: s.bad_syls,
        game_rows: r.game_rows | 0,
        created_at: r.created_at,
        updated_at: r.updated_at
      };
    });
    return json({ users: users, total: users.length });
  }

  const name = url.searchParams.get('name') || '';
  if (!NAME_RE.test(name)) return json({ error: 'invalid name' }, 400);

  const row = await env.DB
    .prepare('SELECT name, rounds, profile, replies, created_at, updated_at FROM users WHERE name = ?')
    .bind(name)
    .first();

  const res = row
    ? {
        name: row.name,
        rounds: row.rounds,
        exists: true,
        profile: parseJsonObj(row.profile),
        replies: parseJsonObj(row.replies),
        created_at: row.created_at,
        updated_at: row.updated_at
      }
    : { name: name, rounds: 0, exists: false, profile: null, replies: null };

  if (url.searchParams.get('history') === '1') {
    const h = await env.DB
      .prepare('SELECT id, steps, mode, allow_tone, stuck_syl, winner, chain, played_at FROM games WHERE name = ? ORDER BY id DESC LIMIT 500')
      .bind(name)
      .all();
    const list = ((h && h.results) || []).slice().reverse();
    res.history = list.map(function (r) {
      return {
        id: r.id,
        steps: r.steps,
        mode: r.mode,
        allow_tone: r.allow_tone,
        stuck_syl: r.stuck_syl,
        winner: r.winner || '',
        chain: parseJsonArr(r.chain),
        played_at: r.played_at
      };
    });
  }

  return json(res);
}

export async function onRequestPost({ request, env }) {
  if (!env.DB) return json({ error: 'D1 binding "DB" is missing' }, 500);

  const body = await request.json().catch(function () { return null; });
  const name = body && body.name;
  if (!NAME_RE.test(name || '')) return json({ error: 'invalid name' }, 400);

  // 客户端会把本机累计局数一起送来：离线期间打的局也能补上，
  // 因此取 MAX(云端 + 1, 本机累计)，避免两边计数越差越远
  const claimed = Number.isInteger(body.rounds) && body.rounds >= 0 ? body.rounds : 0;
  const profJson = serializeProfile(body.profile);
  const repJson = serializeReplies(body.replies);

  const now = new Date().toISOString();
  await env.DB
    .prepare(
      'INSERT INTO users (name, rounds, profile, replies, created_at, updated_at) VALUES (?, MAX(1, ?), ?, ?, ?, ?) ' +
      'ON CONFLICT(name) DO UPDATE SET rounds = MAX(users.rounds + 1, ?), ' +
      'profile = COALESCE(excluded.profile, users.profile), ' +
      'replies = COALESCE(excluded.replies, users.replies), ' +
      'updated_at = excluded.updated_at'
    )
    .bind(name, claimed, profJson, repJson, now, now, claimed)
    .run();

  if (body.game && typeof body.game === 'object'
      && Number.isInteger(body.game.steps) && body.game.steps > 0) {
    const mode = body.game.mode === 'battle' ? 'battle' : 'study';
    const allowTone = (body.game.allowTone === 0 || body.game.allowTone === false) ? 0 : 1;
    const stuck = typeof body.game.stuck === 'string' ? body.game.stuck.slice(0, 16) : '';
    const winner = (body.game.winner === 'user' || body.game.winner === 'bot') ? body.game.winner : '';
    const chainJson = serializeChain(body.game.chain);
    await env.DB
      .prepare('INSERT INTO games (name, steps, mode, allow_tone, stuck_syl, winner, chain, played_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)')
      .bind(name, body.game.steps, mode, allowTone, stuck, winner, chainJson, now)
      .run();
  }

  const row = await env.DB
    .prepare('SELECT name, rounds, profile, replies FROM users WHERE name = ?')
    .bind(name)
    .first();

  return json({
    name: row.name,
    rounds: row.rounds,
    profile: parseJsonObj(row.profile),
    replies: parseJsonObj(row.replies)
  });
}

export async function onRequestPut({ request, env }) {
  if (!env.DB) return json({ error: 'D1 binding "DB" is missing' }, 500);

  const body = await request.json().catch(function () { return null; });
  const name = body && body.name;
  if (!NAME_RE.test(name || '')) return json({ error: 'invalid name' }, 400);

  const claimed = Number.isInteger(body.rounds) && body.rounds >= 0 ? body.rounds : 0;
  const profJson = serializeProfile(body.profile);
  const repJson = serializeReplies(body.replies);

  const now = new Date().toISOString();
  await env.DB
    .prepare(
      'INSERT INTO users (name, rounds, profile, replies, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?) ' +
      'ON CONFLICT(name) DO UPDATE SET rounds = MAX(users.rounds, excluded.rounds), ' +
      'profile = COALESCE(excluded.profile, users.profile), ' +
      'replies = COALESCE(excluded.replies, users.replies), ' +
      'updated_at = excluded.updated_at'
    )
    .bind(name, claimed, profJson, repJson, now, now)
    .run();

  const row = await env.DB
    .prepare('SELECT name, rounds, profile, replies FROM users WHERE name = ?')
    .bind(name)
    .first();

  return json({
    name: row.name,
    rounds: row.rounds,
    profile: parseJsonObj(row.profile),
    replies: parseJsonObj(row.replies)
  });
}

