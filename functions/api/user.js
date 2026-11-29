// POST /api/user  → 局数 +1，返回最新局数
// GET  /api/user?name=xxx → 查询该账号的局数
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

export async function onRequestGet({ request, env }) {
  if (!env.DB) return json({ error: 'D1 binding "DB" is missing' }, 500);
  const name = new URL(request.url).searchParams.get('name') || '';
  if (!NAME_RE.test(name)) return json({ error: 'invalid name' }, 400);

  const row = await env.DB
    .prepare('SELECT name, rounds FROM users WHERE name = ?')
    .bind(name)
    .first();

  return json(row ? { name: row.name, rounds: row.rounds, exists: true }
                  : { name: name, rounds: 0, exists: false });
}

export async function onRequestPost({ request, env }) {
  if (!env.DB) return json({ error: 'D1 binding "DB" is missing' }, 500);

  const body = await request.json().catch(function () { return null; });
  const name = body && body.name;
  if (!NAME_RE.test(name || '')) return json({ error: 'invalid name' }, 400);

  const now = new Date().toISOString();
  await env.DB
    .prepare(
      'INSERT INTO users (name, rounds, created_at, updated_at) VALUES (?, 1, ?, ?) ' +
      'ON CONFLICT(name) DO UPDATE SET rounds = rounds + 1, updated_at = excluded.updated_at'
    )
    .bind(name, now, now)
    .run();

  const row = await env.DB
    .prepare('SELECT name, rounds FROM users WHERE name = ?')
    .bind(name)
    .first();

  return json({ name: row.name, rounds: row.rounds });
}
