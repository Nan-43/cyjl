-- Cloudflare D1 建表语句
-- 在 Cloudflare 控制台 → D1 → 你的数据库 → Console 里整段粘贴执行

CREATE TABLE IF NOT EXISTS users (
  name       TEXT PRIMARY KEY,
  rounds     INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- 自查用（可选）：看看有哪些账号、各玩了几局
-- SELECT name, rounds, updated_at FROM users ORDER BY rounds DESC LIMIT 20;
