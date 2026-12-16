-- Cloudflare D1 建表语句
-- 在 Cloudflare 控制台 → D1 → 你的数据库 → Console 里整段粘贴执行

CREATE TABLE IF NOT EXISTS users (
  name       TEXT PRIMARY KEY,
  rounds     INTEGER NOT NULL DEFAULT 0,
  profile    TEXT,
  replies    TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  name       TEXT NOT NULL,
  steps      INTEGER NOT NULL,
  mode       TEXT NOT NULL DEFAULT 'study',
  allow_tone INTEGER NOT NULL DEFAULT 1,
  stuck_syl  TEXT NOT NULL DEFAULT '',
  winner     TEXT NOT NULL DEFAULT '',
  chain      TEXT,
  played_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_games_name ON games(name, id);

-- 如果是从旧表结构升级，只需补跑下面语句：
-- ALTER TABLE users ADD COLUMN profile TEXT;
-- ALTER TABLE users ADD COLUMN replies TEXT;
-- ALTER TABLE games ADD COLUMN winner TEXT NOT NULL DEFAULT '';
-- ALTER TABLE games ADD COLUMN chain TEXT;

-- 自查用（可选）：看看有哪些账号、各玩了几局
-- SELECT name, rounds, updated_at FROM users ORDER BY rounds DESC LIMIT 20;

