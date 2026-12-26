import json
import shutil
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 6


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


def _columns(con: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in con.execute(f"PRAGMA table_info({table})")}


def _add_column(con: sqlite3.Connection, table: str, name: str, decl: str):
    if name not in _columns(con, table):
        con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")


def backup_sqlite(path: Path, tag: str = "week1") -> Path | None:
    if not path.exists():
        return None
    dest = path.with_name(path.name + f".bak-{tag}")
    if not dest.exists():
        shutil.copy2(path, dest)
    return dest


def migrate(con: sqlite3.Connection):
    """Thêm cột/bảng mới. Chạy lại không đổi dữ liệu đã có."""
    _add_column(con, "scans", "content_hash", "TEXT DEFAULT ''")
    _add_column(con, "scans", "status", "TEXT DEFAULT ''")
    _add_column(con, "scans", "error", "TEXT DEFAULT ''")
    _add_column(con, "scans", "scanned_at", "TEXT DEFAULT ''")
    _add_column(con, "messages", "record_index", "INTEGER DEFAULT 0")
    _add_column(con, "messages", "native_id", "TEXT DEFAULT ''")
    _add_column(con, "messages", "mirror_key", "TEXT DEFAULT ''")
    _add_column(con, "messages", "independent", "INTEGER DEFAULT 1")
    _add_column(con, "files", "status", "TEXT DEFAULT ''")
    _add_column(con, "messages", "original_project", "TEXT DEFAULT ''")
    _add_column(con, "messages", "mapping_method", "TEXT DEFAULT ''")
    _add_column(con, "messages", "mapping_status", "TEXT DEFAULT ''")
    _add_column(con, "messages", "mapping_confidence", "TEXT DEFAULT ''")
    _add_column(con, "messages", "mapping_version", "TEXT DEFAULT ''")
    _add_column(con, "messages", "evidence_scope", "TEXT DEFAULT ''")
    _add_column(con, "messages", "evidence_reason", "TEXT DEFAULT ''")
    _add_column(con, "messages", "ingested_at", "TEXT DEFAULT ''")
    _add_column(con, "scans", "mtime_ns", "INTEGER DEFAULT 0")
    _add_column(con, "scans", "parsed_offset", "INTEGER DEFAULT 0")
    _add_column(con, "scans", "file_id", "TEXT DEFAULT ''")
    # Query plan trước tối ưu: SCAN messages + correlated SCAN cho mirror Cursor/Grok.
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_agent_session_hash ON messages(agent, session_id, text_hash)"
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_source_session_hash ON messages(source_path, session_id, text_hash)"
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_session_hash ON messages(session_id, text_hash)"
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_hits_source_session_hash ON hits(source_path, session_id, text_hash)"
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_independent ON messages(independent)"
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_ingested_at ON messages(ingested_at)"
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS discovery_obs (
          message_id TEXT,
          clause_key TEXT,
          polarity TEXT,
          session_id TEXT,
          seen TEXT,
          project TEXT,
          agent TEXT,
          excerpt TEXT,
          kind TEXT,
          source_path TEXT,
          candidate_id TEXT DEFAULT '',
          PRIMARY KEY (message_id, clause_key)
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS discovery_candidates (
          id TEXT PRIMARY KEY,
          category TEXT,
          phrase TEXT,
          rule TEXT,
          scope TEXT,
          repository_id TEXT,
          first_seen TEXT,
          last_seen TEXT,
          sessions INTEGER,
          days INTEGER,
          repos INTEGER,
          sources INTEGER,
          independent INTEGER,
          corrections INTEGER,
          opposing INTEGER,
          score REAL,
          status TEXT,
          novelty TEXT,
          similarity TEXT,
          extractor_version TEXT,
          updated_at TEXT
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS discovery_decisions (
          candidate_id TEXT PRIMARY KEY,
          decision TEXT,
          decided_at TEXT,
          rule TEXT,
          scope TEXT,
          repository_id TEXT,
          original_rule TEXT,
          reason TEXT
        )
        """
    )
    _add_column(con, "discovery_obs", "candidate_id", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "record_index", "INTEGER DEFAULT 0")
    _add_column(con, "discovery_obs", "observation_id", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "sanitized_clause", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "normalized_clause", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "fingerprint", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "extractor_version", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "eligibility_reason", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "redaction_status", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "scope", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "content_type", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "provenance", "TEXT DEFAULT ''")
    _add_column(con, "discovery_obs", "created_at", "TEXT DEFAULT ''")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS semantic_proposals (
          proposal_id TEXT PRIMARY KEY,
          source_candidate_ids TEXT,
          evidence_ids TEXT,
          category TEXT,
          scope TEXT,
          repository_id TEXT,
          proposed_rule TEXT,
          reason TEXT,
          status TEXT,
          provenance TEXT,
          imported_at TEXT
        )
        """
    )
    _add_column(con, "discovery_candidates", "habit_class", "TEXT DEFAULT ''")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS discovery_processed (
          message_id TEXT PRIMARY KEY,
          extractor_version TEXT,
          obs_count INTEGER,
          reason TEXT,
          processed_at TEXT
        )
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_discovery_obs_clause ON discovery_obs(clause_key)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_discovery_obs_session ON discovery_obs(session_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_discovery_obs_message ON discovery_obs(message_id)")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS tick_runs (
          run_id TEXT PRIMARY KEY,
          started_at TEXT,
          finished_at TEXT,
          duration_ms INTEGER,
          status TEXT,
          exit_code INTEGER,
          summary_json TEXT
        )
        """
    )
    con.execute(
        "INSERT INTO meta(key, value) VALUES('schema_version', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (str(SCHEMA_VERSION),),
    )
    con.commit()


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            probe = sqlite3.connect(path)
            try:
                version = ""
                try:
                    row = probe.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
                    version = row[0] if row else ""
                except sqlite3.Error:
                    version = ""
                if version != str(SCHEMA_VERSION):
                    if version in {"", "1"}:
                        tag = "week1"
                    elif version == "2":
                        tag = "week2"
                    elif version == "4":
                        tag = "disc"
                    elif version == "5":
                        tag = "durable"
                    else:
                        tag = "perf"
                    backup_sqlite(path, tag)
            finally:
                probe.close()
        self.path = path
        self.con = sqlite3.connect(path, timeout=30)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        migrate(self.con)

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
        if rows and len(rows[0]) >= 7:
            self.con.executemany(
                "INSERT INTO files(path, agent, kind, size, mtime, note, status) VALUES(?,?,?,?,?,?,?)",
                rows,
            )
        else:
            self.con.executemany(
                "INSERT INTO files(path, agent, kind, size, mtime, note) VALUES(?,?,?,?,?,?)",
                rows,
            )
        self.con.commit()

    def scan_row(self, path: str):
        return self.con.execute("SELECT * FROM scans WHERE path=?", (path,)).fetchone()

    def scanned(self, path: str, size: int, mtime: float, pattern_hash: str) -> bool:
        row = self.scan_row(path)
        if not row:
            return False
        if row["status"] in {"failed", "partial"}:
            return False
        return row["size"] == size and abs(row["mtime"] - mtime) < 0.001 and row["pattern_hash"] == pattern_hash

    def mark_scanned(
        self,
        path: str,
        size: int,
        mtime: float,
        pattern_hash: str,
        content_hash: str = "",
        status: str = "parsed",
        error: str = "",
        scanned_at: str = "",
        mtime_ns: int = 0,
        parsed_offset: int = 0,
        file_id: str = "",
    ):
        self.con.execute(
            """
            INSERT INTO scans(path, size, mtime, pattern_hash, content_hash, status, error, scanned_at, mtime_ns, parsed_offset, file_id)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET
              size=excluded.size,
              mtime=excluded.mtime,
              pattern_hash=excluded.pattern_hash,
              content_hash=excluded.content_hash,
              status=excluded.status,
              error=excluded.error,
              scanned_at=excluded.scanned_at,
              mtime_ns=excluded.mtime_ns,
              parsed_offset=excluded.parsed_offset,
              file_id=excluded.file_id
            """,
            (path, size, mtime, pattern_hash, content_hash, status, error, scanned_at, mtime_ns, parsed_offset, file_id),
        )

    def rename_source(self, old: str, new: str):
        self.con.execute("UPDATE messages SET source_path=? WHERE source_path=?", (new, old))
        self.con.execute("UPDATE hits SET source_path=? WHERE source_path=?", (new, old))
        self.con.execute("UPDATE scans SET path=? WHERE path=?", (new, old))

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
