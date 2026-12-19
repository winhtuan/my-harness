"""Chỉ mục tài liệu local bằng FTS5. Không sửa file gốc và không nhét cả kho vào prompt."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path

from personal_harness.paths import harness_home

DEFAULT_ROOTS = (
    (Path("H:/Railway/docs/Ban_Giao_Ky_Thuat"), "RailwayPatrol", "Ban_Giao_Ky_Thuat"),
    (Path("H:/Railway/docs/Deep_Business-Rules"), "RailwayPatrol", "Deep_Business-Rules"),
)
HEADING = re.compile(r"^(#{1,3})\s+(.+)$", re.M)


class _HtmlText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1
        if tag in {"h1", "h2", "h3"}:
            self.parts.append("\n## ")
        elif tag in {"p", "li", "tr", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1
        if tag in {"h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_text(raw: str) -> str:
    parser = _HtmlText()
    parser.feed(raw)
    return re.sub(r"\n{3,}", "\n\n", "".join(parser.parts))


def sections(text: str, fallback: str) -> list[tuple[str, str]]:
    matches = list(HEADING.finditer(text))
    if not matches:
        body = text.strip()
        return [(fallback, body)] if body else []
    found = []
    intro = text[: matches[0].start()].strip()
    if intro:
        found.append((fallback, intro))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end() : end].strip()
        title = match.group(2).strip()
        if title or body:
            found.append((title, body or title))
    return found


def knowledge_db() -> Path:
    return harness_home() / "data" / "knowledge.sqlite"


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL, size INTEGER, digest TEXT)")
    con.execute(
        """CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(
            heading, body, path UNINDEXED, repo UNINDEXED, domain UNINDEXED,
            module UNINDEXED, digest UNINDEXED, mtime UNINDEXED, related UNINDEXED, status UNINDEXED,
            tokenize='unicode61'
        )"""
    )
    return con


def _domain(name: str, group: str) -> str:
    low = name.lower()
    for key, label in (
        ("gps", "gps"),
        ("loa", "loa"),
        ("vi-pham", "vi-pham"),
        ("ly-trinh", "ly-trinh"),
        ("cung-chan", "ly-trinh"),
        ("ca-lam", "ca-lam"),
        ("an-toan", "an-toan"),
    ):
        if key in low:
            return label
    return group


def _read_sections(path: Path) -> list[tuple[str, str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in {".html", ".htm"}:
        raw = html_text(raw)
    return sections(raw, path.stem)


def index_knowledge(roots: tuple | list | None = None, db: Path | None = None) -> dict:
    """Cập nhật mục thêm, sửa, xóa. File không đổi thì bỏ qua."""
    roots = list(roots or DEFAULT_ROOTS)
    db = db or knowledge_db()
    con = connect(db)
    seen: set[str] = set()
    added = updated = removed = section_count = 0
    try:
        known = {row["path"]: (row["mtime"], row["size"]) for row in con.execute("SELECT path, mtime, size FROM files")}
        for root, repo, group in roots:
            root = Path(root)
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if not path.is_file() or path.suffix.lower() not in {".md", ".html", ".htm"}:
                    continue
                key = str(path)
                seen.add(key)
                stat = path.stat()
                if known.get(key) == (stat.st_mtime, stat.st_size):
                    section_count += con.execute("SELECT count(*) AS n FROM docs WHERE path=?", (key,)).fetchone()["n"]
                    continue
                parts = _read_sections(path)
                con.execute("DELETE FROM docs WHERE path=?", (key,))
                module = path.stem
                domain = _domain(path.name, group)
                for heading, body in parts:
                    blob = f"{heading}\n{body}".encode("utf-8")
                    digest = hashlib.sha1(blob).hexdigest()
                    con.execute(
                        "INSERT INTO docs (heading, body, path, repo, domain, module, digest, mtime, related, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (heading, body[:8000], key, repo, domain, module, digest, stat.st_mtime, "", "documented"),
                    )
                    section_count += 1
                con.execute(
                    "INSERT INTO files (path, mtime, size, digest) VALUES (?,?,?,?) ON CONFLICT(path) DO UPDATE SET mtime=excluded.mtime, size=excluded.size, digest=excluded.digest",
                    (key, stat.st_mtime, stat.st_size, ""),
                )
                if key in known:
                    updated += 1
                else:
                    added += 1
        for key in known:
            if key not in seen:
                con.execute("DELETE FROM docs WHERE path=?", (key,))
                con.execute("DELETE FROM files WHERE path=?", (key,))
                removed += 1
        con.commit()
        files = con.execute("SELECT count(*) AS n FROM files").fetchone()["n"]
        sections_n = con.execute("SELECT count(*) AS n FROM docs").fetchone()["n"]
    finally:
        con.close()
    return {"files": files, "sections": sections_n, "added": added, "updated": updated, "removed": removed}


STOP = {
    "và", "các", "cho", "của", "một", "khi", "này", "được", "với", "vào", "trên", "từ",
    "có", "không", "phải", "đang", "là", "những", "trong", "hoặc", "nếu", "cần", "việc",
}


def _words(query: str) -> list[str]:
    return [word.lower() for word in re.findall(r"\w{2,}", query, flags=re.UNICODE) if word.lower() not in STOP]


def _has(text: str, word: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags=re.IGNORECASE) is not None


def ask(query: str, repo: str | None = None, db: Path | None = None, limit: int = 5) -> list[dict]:
    words = _words(query)
    if not words:
        return []
    db = db or knowledge_db()
    if not db.exists():
        return []
    con = connect(db)
    try:
        sql = "SELECT heading, body, path, repo, domain, module, digest, mtime, related, status FROM docs"
        args: list = []
        if repo:
            sql += " WHERE repo = ?"
            args.append(repo)
        rows = con.execute(sql, args).fetchall()
    finally:
        con.close()
    doc_freq = {word: 0 for word in words}
    prepared = []
    for row in rows:
        heading = row["heading"] or ""
        body = row["body"] or ""
        prepared.append((row, heading, body))
        for word in words:
            if _has(heading, word) or _has(body, word):
                doc_freq[word] += 1
    ranked = []
    for row, heading, body in prepared:
        score = 0
        hit = []
        for word in words:
            rare = 3 if doc_freq[word] <= 8 else 1
            if _has(heading, word):
                score += 5 * rare
                hit.append(word)
            elif _has(body, word):
                score += 1 * rare
                hit.append(word)
        if len(words) >= 2 and len(hit) < 2:
            continue
        if not hit:
            continue
        item = dict(row)
        item.pop("body", None)
        item["why"] = " ".join(hit)
        ranked.append((score, len(hit), item))
    rarest = min(words, key=lambda word: (doc_freq[word], word))
    ranked.sort(key=lambda item: (rarest not in item[2]["why"].split(), -item[0], -item[1], item[2]["heading"]))
    return [item[2] for item in ranked[:limit]]
