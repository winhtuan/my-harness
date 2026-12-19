import json
import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
  path TEXT PRIMARY KEY,
  agent TEXT,
  kind TEXT,
  size INTEGER,
  mtime REAL,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS scans (
  path TEXT PRIMARY KEY,
  size INTEGER,
  mtime REAL,
  pattern_hash TEXT
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  source_path TEXT,
  session_id TEXT,
  agent TEXT,
  project TEXT,
  seen TEXT,
  chars INTEGER,
  is_correction INTEGER,
  text_hash TEXT
);
CREATE TABLE IF NOT EXISTS hits (
  id TEXT PRIMARY KEY,
  pattern TEXT,
  text_hash TEXT,
  session_id TEXT,
  agent TEXT,
  project TEXT,
  seen TEXT,
  is_correction INTEGER,
  excerpt TEXT,
  source_path TEXT
);
CREATE TABLE IF NOT EXISTS prs (
  number INTEGER PRIMARY KEY,
  title TEXT,
  url TEXT,
  state TEXT,
  merged_at TEXT,
  created_at TEXT,
  review_decision TEXT,
  files_json TEXT,
  reviews_json TEXT
);
CREATE TABLE IF NOT EXISTS review_comments (
  id TEXT PRIMARY KEY,
  pr INTEGER,
  url TEXT,
  path TEXT,
  body TEXT,
  created TEXT,
  resolved INTEGER,
  outdated INTEGER,
  commit_id TEXT,
  kind TEXT,
  tags TEXT
);
CREATE TABLE IF NOT EXISTS git_stats (
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)

    def close(self):
        self.con.close()

    def meta_get(self, key: str, default: str = "") -> str:
        row = self.con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def meta_set(self, key: str, value: str):
        self.con.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.con.commit()

    def replace_file_rows(self, rows: list[tuple]):
        self.con.execute("DELETE FROM files")
        self.con.executemany(
            "INSERT INTO files(path, agent, kind, size, mtime, note) VALUES(?,?,?,?,?,?)",
            rows,
        )
        self.con.commit()

    def scanned(self, path: str, size: int, mtime: float, pattern_hash: str) -> bool:
        row = self.con.execute("SELECT size, mtime, pattern_hash FROM scans WHERE path=?", (path,)).fetchone()
        if not row:
            return False
        return row["size"] == size and abs(row["mtime"] - mtime) < 0.001 and row["pattern_hash"] == pattern_hash

    def mark_scanned(self, path: str, size: int, mtime: float, pattern_hash: str):
        self.con.execute(
            """
            INSERT INTO scans(path, size, mtime, pattern_hash) VALUES(?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET size=excluded.size, mtime=excluded.mtime, pattern_hash=excluded.pattern_hash
            """,
            (path, size, mtime, pattern_hash),
        )

    def clear_source(self, path: str):
        self.con.execute("DELETE FROM messages WHERE source_path=?", (path,))
        self.con.execute("DELETE FROM hits WHERE source_path=?", (path,))

    def reset_local(self):
        self.con.execute("DELETE FROM messages")
        self.con.execute("DELETE FROM hits")
        self.con.execute("DELETE FROM scans")
        self.con.commit()

    def commit(self):
        self.con.commit()

    def set_git(self, key: str, value):
        self.con.execute(
            "INSERT INTO git_stats(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value, ensure_ascii=False)),
        )
        self.con.commit()

    def git(self, key: str, default=None):
        row = self.con.execute("SELECT value FROM git_stats WHERE key=?", (key,)).fetchone()
        if not row:
            return default
        return json.loads(row["value"])
