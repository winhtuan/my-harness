import hashlib
import json
import os
import shutil
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from personal_harness.extract import excerpt_for, parse_jsonl, pattern_hash, patterns_in, text_hash
from personal_harness.evidence import apply_mapping_and_evidence
from personal_harness.identity import canonical_project, resolve_mapping
from personal_harness.inventory import collect_inventory, conversation_files, file_hash
from personal_harness.paths import load_config
from personal_harness.redact import redact
from personal_harness.scan import agent_roots, is_secret, walk_agent

GRAPHQL = """
query($cursor: String) {
  search(query: "repo:%s is:pr author:%s", type: ISSUE, first: 8, after: $cursor) {
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        number
        title
        url
        state
        createdAt
        mergedAt
        reviewDecision
        files(first: 80) { nodes { path } }
        reviews(first: 40) {
          nodes { author { login } state body submittedAt url }
        }
        comments(first: 40) {
          nodes { author { login } body url createdAt }
        }
        reviewThreads(first: 80) {
          nodes {
            isResolved
            isOutdated
            comments(first: 30) {
              nodes {
                author { login }
                body
                url
                path
                createdAt
                outdated
                commit { oid }
              }
            }
          }
        }
      }
    }
  }
}
"""

TAG_RULES = (
    ("hieu-nang", r"n\+1|chậm|query|index|cache|redis|vòng lặp|loop"),
    ("hardcode", r"hard-?code|hằng số|gắn cứng"),
    ("trung-lap", r"trùng|duplicate|lặp lại|thừa"),
    ("dat-ten", r"đặt tên|rename|tên biến|naming|tên hàm"),
    ("pham-vi", r"không liên quan|ngoài phạm vi|xoá giúp|xóa file|dư file"),
    ("test", r"test|phpunit|chưa kiểm tra|assertion"),
    ("migration", r"migration|migrate|schema"),
    ("bao-mat", r"injection|xss|escape|phân quyền|auth"),
    ("nghiep-vu", r"nghiệp vụ|sai logic|không đúng yêu cầu|nhầm"),
    ("tuong-thich", r"tương thích|php\s*[78]|laravel|backward"),
    ("gon", r"đơn giản|thừa|không cần|phức tạp"),
)


def _print(text: str):
    print(text, flush=True)


def _file_date(mtime: float) -> str:
    return datetime.fromtimestamp(mtime, timezone.utc).date().isoformat()


def _project(path: str, cwd: str = "") -> str:
    return canonical_project(path, cwd=cwd)


def _session_cwd(path: Path) -> str:
    try:
        for line in _iter_lines(path):
            raw = line.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else obj
            for key in ("cwd", "workspace", "root"):
                value = payload.get(key) if isinstance(payload, dict) else None
                if isinstance(value, str) and (":" in value or "/" in value or "\\" in value):
                    return value.strip()
            if obj.get("type") not in {None, "session_meta"}:
                break
    except OSError:
        return ""
    return ""


def _partial_tail(path: Path) -> bool:
    if path.name.lower().endswith(".zst"):
        return False
    try:
        size = path.stat().st_size
        with path.open("rb") as handle:
            if size > 65536:
                handle.seek(size - 65536)
            data = handle.read()
    except OSError:
        return False
    if not data:
        return False
    last = data.rstrip(b"\r\n").rsplit(b"\n", 1)[-1]
    if not last.strip():
        return False
    try:
        json.loads(last.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return True
    return False


def _complete_offset(path: Path) -> int:
    try:
        size = path.stat().st_size
    except OSError:
        return 0
    if not _partial_tail(path):
        return size
    try:
        with path.open("rb") as handle:
            data = handle.read()
    except OSError:
        return 0
    cut = data.rfind(b"\n")
    return 0 if cut < 0 else cut + 1


def _iter_lines_from(path: Path, offset: int):
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        if offset:
            handle.seek(offset)
        yield from handle


def _iter_pipe_lines(proc: subprocess.Popen, fail_label: str):
    assert proc.stdout is not None
    try:
        for raw in proc.stdout:
            yield raw.decode("utf-8", "replace")
    finally:
        proc.stdout.close()
        code = proc.wait(timeout=180)
    if code != 0:
        raise RuntimeError(f"{fail_label} thoát {code}")


def _iter_lines(path: Path):
    if path.name.lower().endswith(".zst"):
        binary = shutil.which("zstd")
        if binary:
            proc = subprocess.Popen(
                [binary, "-dc", "-q", str(path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            yield from _iter_pipe_lines(proc, "zstd")
            return
        # Máy không có zstd.exe thì giải nén bằng Node, vì zlib của Node đọc được zstd.
        node = shutil.which("node")
        if not node:
            raise RuntimeError("không có zstd")
        script = (
            "const fs=require('fs');"
            "const zlib=require('zlib');"
            "process.stdout.write(zlib.zstdDecompressSync(fs.readFileSync(process.argv[1])));"
        )
        proc = subprocess.Popen(
            [node, "-e", script, str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        yield from _iter_pipe_lines(proc, "node zstd")
        return
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        yield from handle


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_inventory(store, inventory: dict | None = None) -> dict:
    inventory = inventory or collect_inventory()
    rows = [
        (
            item["path"],
            item["agent"],
            item["kind"],
            item["size"],
            item["mtime"],
            item.get("note") or "",
            item.get("status") or "",
        )
        for item in inventory.get("files") or []
    ]
    store.replace_file_rows(rows)
    summary = {
        "at": inventory.get("at"),
        "home": inventory.get("home"),
        "file_count": inventory.get("file_count"),
        "eligible": inventory.get("eligible"),
        "agents": inventory.get("agents"),
    }
    store.meta_set("discover", json.dumps(summary, ensure_ascii=False))
    store.meta_set("inventory_at", inventory.get("at") or _now())
    store.meta_set("last_discovered_at", inventory.get("at") or _now())
    return inventory


def _file_id(path: Path) -> str:
    try:
        return str(path.stat().st_ino or "")
    except OSError:
        return ""


def _mtime_ns(path: Path, fallback: float = 0) -> int:
    try:
        stat = path.stat()
        return int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000)))
    except OSError:
        return int(fallback * 1_000_000_000)


def _need_full_verify(store) -> bool:
    if os.environ.get("PERSONAL_HARNESS_FULL_VERIFY") == "1":
        return True
    last = store.meta_get("last_full_verify_at")
    if not last:
        store.meta_set("last_full_verify_at", _now())
        return False
    try:
        stamp = datetime.fromisoformat(last.replace("Z", "+00:00"))
    except ValueError:
        return True
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - stamp).total_seconds() >= 86400


def _unchanged(
    store,
    source: str,
    size: int,
    mtime: float,
    current_hash: str,
    path: Path,
    scan_cache: dict | None = None,
    mtime_ns: int = 0,
    file_id: str = "",
    force_verify: bool = False,
) -> tuple[bool, str]:
    row = (scan_cache or {}).get(source) if scan_cache is not None else store.scan_row(source)
    if not row:
        return False, ""
    if row["status"] in {"failed", "partial"}:
        return False, row["content_hash"] or ""
    if row["pattern_hash"] != current_hash:
        return False, row["content_hash"] or ""
    old_id = row["file_id"] if "file_id" in row.keys() else ""
    if file_id and old_id and file_id != old_id:
        return False, row["content_hash"] or ""
    same_meta = row["size"] == size and (
        (mtime_ns and row["mtime_ns"] and int(row["mtime_ns"]) == int(mtime_ns))
        or abs((row["mtime"] or 0) - mtime) < 0.001
    )
    if same_meta and not force_verify:
        return True, ""
    digest = file_hash(path)
    if row["content_hash"] and row["content_hash"] == digest and row["size"] == size:
        store.mark_scanned(
            source,
            size,
            mtime,
            current_hash,
            digest,
            "unchanged",
            "",
            _now(),
            mtime_ns or _mtime_ns(path, mtime),
            size,
            file_id or _file_id(path),
        )
        return True, digest
    return False, digest


def _find_rename(store, digest: str, size: int, live_paths: set[str]) -> str:
    if not digest:
        return ""
    rows = store.con.execute(
        "SELECT path FROM scans WHERE content_hash=? AND size=?",
        (digest, size),
    ).fetchall()
    missing = [row["path"] for row in rows if row["path"] not in live_paths]
    if len(missing) == 1:
        return missing[0]
    return ""


def remap_projects(store, dry_run: bool = False):
    return apply_mapping_and_evidence(store, dry_run=dry_run)


def mark_mirrors(store) -> dict:
    store.con.execute("UPDATE messages SET independent=1, mirror_key=''")
    store.con.execute(
        """
        UPDATE messages
        SET independent=0,
            mirror_key=session_id || '|' || text_hash
        WHERE agent='grok'
          AND EXISTS (
            SELECT 1 FROM messages AS cur
            WHERE cur.agent='cursor'
              AND cur.session_id=messages.session_id
              AND cur.text_hash=messages.text_hash
          )
        """
    )
    store.con.execute(
        """
        UPDATE messages
        SET mirror_key=session_id || '|' || text_hash
        WHERE agent='cursor'
          AND EXISTS (
            SELECT 1 FROM messages AS grok
            WHERE grok.agent='grok'
              AND grok.session_id=messages.session_id
              AND grok.text_hash=messages.text_hash
          )
        """
    )
    store.con.execute(
        """
        UPDATE messages
        SET independent=0,
            mirror_key=session_id || '|' || text_hash
        WHERE source_path LIKE '%.jsonl.zst'
          AND EXISTS (
            SELECT 1 FROM messages AS plain
            WHERE plain.agent=messages.agent
              AND plain.session_id=messages.session_id
              AND plain.text_hash=messages.text_hash
              AND plain.source_path NOT LIKE '%.zst'
              AND plain.source_path != messages.source_path
          )
        """
    )
    exact = store.con.execute(
        """
        SELECT COUNT(*) FROM (
          SELECT source_path, native_id, COUNT(*) n
          FROM messages
          WHERE IFNULL(native_id,'') != ''
          GROUP BY source_path, native_id
          HAVING n>1
        )
        """
    ).fetchone()[0]
    cross = store.con.execute("SELECT COUNT(*) FROM messages WHERE independent=0").fetchone()[0]
    suspected = store.con.execute(
        """
        SELECT COUNT(*) FROM (
          SELECT session_id FROM messages WHERE agent='cursor'
          INTERSECT
          SELECT session_id FROM messages WHERE agent='grok'
        )
        """
    ).fetchone()[0]
    unique_msg = store.con.execute(
        "SELECT COUNT(*) FROM messages WHERE independent=1"
    ).fetchone()[0]
    unique_session = store.con.execute(
        """
        SELECT COUNT(*) FROM (
          SELECT DISTINCT session_id FROM messages WHERE independent=1
        )
        """
    ).fetchone()[0]
    store.commit()
    summary = {
        "exact_duplicate": exact,
        "cross_source_duplicate": cross,
        "suspected_duplicate_sessions": suspected,
        "unique_message": unique_msg,
        "unique_session": unique_session,
    }
    store.meta_set("dedup", json.dumps(summary, ensure_ascii=False))
    return summary


def learn_local(store, full: bool = False, inventory: dict | None = None, progress=None) -> dict:
    current_hash = pattern_hash()
    if full:
        store.reset_local()
    inventory = inventory or collect_inventory()
    save_inventory(store, inventory)
    live_paths = {item["path"] for item in conversation_files(inventory)}
    parsed = skipped = errors = 0
    new = modified = unchanged = failed = partial = missing = 0
    inserted = 0
    pending = 0
    hashed = 0
    bytes_read = 0
    now = _now()
    before_messages = store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    by_agent: dict[str, dict] = {}
    checked = 0
    scan_cache = {row["path"]: row for row in store.con.execute("SELECT * FROM scans")}
    force_verify = False if full else _need_full_verify(store)
    for item in conversation_files(inventory):
        path = Path(item["path"])
        agent = item["agent"]
        size = item["size"]
        mtime = item["mtime"]
        mtime_ns = int(item.get("mtime_ns") or 0)
        file_id = str(item.get("file_id") or "")
        source = item["path"]
        stats = by_agent.setdefault(agent, {"files": 0, "modified": 0, "messages": 0, "unchanged": 0})
        checked += 1
        if progress and checked % 400 == 0:
            progress.line(f"đã kiểm tra {checked} file, đọc {parsed}, bỏ qua {skipped}, lỗi {errors}")
        if item.get("status") == "eligible":
            stats["files"] += 1
        if item.get("status") == "unsupported":
            errors += 1
            failed += 1
            store.mark_scanned(source, size, mtime, current_hash, "", "failed", "unsupported", now)
            continue
        if item.get("status") == "excluded" or is_secret(path):
            continue
        if not path.exists():
            missing += 1
            continue
        digest = ""
        if not full:
            same, digest = _unchanged(
                store,
                source,
                size,
                mtime,
                current_hash,
                path,
                scan_cache=scan_cache,
                mtime_ns=mtime_ns,
                file_id=file_id,
                force_verify=force_verify,
            )
            if digest:
                hashed += 1
                bytes_read += size
            if same:
                skipped += 1
                unchanged += 1
                stats["unchanged"] += 1
                continue
            row = scan_cache.get(source)
            old_offset = int((row["parsed_offset"] if row and "parsed_offset" in row.keys() else 0) or (row["size"] if row else 0) or 0)
            old_id = str((row["file_id"] if row and "file_id" in row.keys() else "") or "")
            can_append = (
                row
                and row["status"] == "parsed"
                and row["pattern_hash"] == current_hash
                and size > int(row["size"] or 0)
                and old_offset == int(row["size"] or 0)
                and not path.name.lower().endswith(".zst")
                and (not file_id or not old_id or file_id == old_id)
            )
            if can_append:
                try:
                    new_messages = parse_jsonl(_iter_lines_from(path, old_offset), source, _file_date(mtime))
                except Exception:
                    new_messages = None
                if new_messages is not None:
                    start_index = store.con.execute(
                        "SELECT IFNULL(MAX(record_index), -1) + 1 FROM messages WHERE source_path=?",
                        (source,),
                    ).fetchone()[0]
                    known_sessions = {
                        item_row[0]
                        for item_row in store.con.execute(
                            "SELECT DISTINCT session_id FROM messages WHERE source_path=?",
                            (source,),
                        )
                    }
                    cwd = "" if canonical_project(source) else _session_cwd(path)
                    mapped = resolve_mapping(source, cwd=cwd)
                    project = mapped["project"] if mapped["mapping_status"] == "verified" else _project(source, cwd)
                    for offset_index, message in enumerate(new_messages):
                        index = start_index + offset_index
                        if message["session_id"] in known_sessions:
                            message["is_correction"] = 1
                        known_sessions.add(message["session_id"])
                        digest_text = text_hash(message["text"])
                        native = f"{message['session_id']}|{index}|{digest_text}"
                        message_id = hashlib.sha1(
                            f"{source}|{message['session_id']}|{digest_text}|{index}".encode("utf-8")
                        ).hexdigest()[:24]
                        store.con.execute(
                            """
                            INSERT OR REPLACE INTO messages
                            (id, source_path, session_id, agent, project, seen, chars, is_correction, text_hash,
                             record_index, native_id, mirror_key, independent, ingested_at)
                            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)
                            """,
                            (
                                message_id,
                                source,
                                message["session_id"],
                                agent,
                                project,
                                message["seen"],
                                len(message["text"]),
                                message["is_correction"],
                                digest_text,
                                index,
                                native,
                                "",
                                now,
                            ),
                        )
                        for pattern in patterns_in(message["text"]):
                            hit_id = hashlib.sha1(
                                f"{pattern.id}|{message['session_id']}|{digest_text}|{source}".encode("utf-8")
                            ).hexdigest()[:24]
                            store.con.execute(
                                """
                                INSERT OR REPLACE INTO hits
                                (id, pattern, text_hash, session_id, agent, project, seen, is_correction, excerpt, source_path)
                                VALUES (?,?,?,?,?,?,?,?,?,?)
                                """,
                                (
                                    hit_id,
                                    pattern.id,
                                    digest_text,
                                    message["session_id"],
                                    agent,
                                    project,
                                    message["seen"],
                                    message["is_correction"],
                                    excerpt_for(message["text"], pattern),
                                    source,
                                ),
                            )
                    inserted += len(new_messages)
                    stats["messages"] += len(new_messages)
                    stats["modified"] += 1
                    tail_partial = _partial_tail(path)
                    offset = _complete_offset(path)
                    digest = file_hash(path)
                    hashed += 1
                    bytes_read += size
                    store.mark_scanned(
                        source,
                        size,
                        mtime,
                        current_hash,
                        digest,
                        "partial" if tail_partial else "parsed",
                        "",
                        now,
                        mtime_ns or _mtime_ns(path, mtime),
                        offset,
                        file_id or _file_id(path),
                    )
                    parsed += 1
                    modified += 1
                    if tail_partial:
                        partial += 1
                    continue
        stats["modified"] += 1
        if progress:
            progress.verbose(f"đọc {agent}: {path.name}")
        try:
            if not digest:
                digest = file_hash(path)
                hashed += 1
                bytes_read += size
        except PermissionError:
            errors += 1
            failed += 1
            store.mark_scanned(source, size, mtime, current_hash, "", "failed", "permission", now)
            continue
        except OSError as exc:
            errors += 1
            failed += 1
            store.mark_scanned(source, size, mtime, current_hash, "", "failed", type(exc).__name__, now)
            continue
        old = "" if full else _find_rename(store, digest, size, live_paths)
        if old and old != source:
            store.rename_source(old, source)
        existed = store.scan_row(source) is not None or bool(old)
        try:
            messages = parse_jsonl(_iter_lines(path), source, _file_date(mtime))
        except PermissionError:
            errors += 1
            failed += 1
            store.mark_scanned(source, size, mtime, current_hash, digest, "failed", "permission", now)
            continue
        except Exception as exc:
            errors += 1
            failed += 1
            if errors <= 3:
                _print(f"lỗi đọc {path.name}: {type(exc).__name__}")
            store.mark_scanned(source, size, mtime, current_hash, digest, "failed", type(exc).__name__, now)
            continue
        tail_partial = _partial_tail(path)
        # Giữ ingested_at cũ trước khi xóa nguồn; scan lại không được đổi timestamp.
        old_ingest = {
            row["id"]: row["ingested_at"]
            for row in store.con.execute(
                "SELECT id, ingested_at FROM messages WHERE source_path=?",
                (source,),
            )
        }
        store.clear_source(source)
        cwd = "" if canonical_project(source) else _session_cwd(path)
        mapped = resolve_mapping(source, cwd=cwd)
        project = mapped["project"] if mapped["mapping_status"] == "verified" else _project(source, cwd)
        for index, message in enumerate(messages):
            digest_text = text_hash(message["text"])
            native = f"{message['session_id']}|{index}|{digest_text}"
            message_id = hashlib.sha1(
                f"{source}|{message['session_id']}|{digest_text}|{index}".encode("utf-8")
            ).hexdigest()[:24]
            ingested_at = old_ingest.get(message_id) or now
            store.con.execute(
                """
                INSERT OR REPLACE INTO messages
                (id, source_path, session_id, agent, project, seen, chars, is_correction, text_hash,
                 record_index, native_id, mirror_key, independent, ingested_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)
                """,
                (
                    message_id,
                    source,
                    message["session_id"],
                    agent,
                    project,
                    message["seen"],
                    len(message["text"]),
                    message["is_correction"],
                    digest_text,
                    index,
                    native,
                    "",
                    ingested_at,
                ),
            )
            for pattern in patterns_in(message["text"]):
                hit_id = hashlib.sha1(
                    f"{pattern.id}|{message['session_id']}|{digest_text}|{source}".encode("utf-8")
                ).hexdigest()[:24]
                store.con.execute(
                    """
                    INSERT OR REPLACE INTO hits
                    (id, pattern, text_hash, session_id, agent, project, seen, is_correction, excerpt, source_path)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        hit_id,
                        pattern.id,
                        digest_text,
                        message["session_id"],
                        agent,
                        project,
                        message["seen"],
                        message["is_correction"],
                        excerpt_for(message["text"], pattern),
                        source,
                    ),
                )
        inserted += len(messages)
        stats["messages"] += len(messages)
        status = "partial" if tail_partial else "parsed"
        store.mark_scanned(
            source,
            size,
            mtime,
            current_hash,
            digest,
            status,
            "",
            now,
            mtime_ns or _mtime_ns(path, mtime),
            _complete_offset(path),
            file_id or _file_id(path),
        )
        parsed += 1
        if tail_partial:
            partial += 1
        elif existed:
            modified += 1
        else:
            new += 1
        pending += 1
        if pending >= 25:
            store.commit()
            pending = 0
            msg = f"local đã đọc {parsed} file, bỏ qua {skipped}, lỗi {errors}"
            if progress:
                progress.line(msg)
            else:
                _print(msg)
    known = {row["path"] for row in store.con.execute("SELECT path FROM scans")}
    from personal_harness.scan import agent_home

    home = str(agent_home())
    for gone in known - live_paths:
        store.con.execute(
            "UPDATE scans SET status=?, scanned_at=? WHERE path=?",
            ("missing", now, gone),
        )
        if gone.lower().startswith(home.lower()):
            missing += 1
    store.commit()
    # Dedup trước, rồi mới gắn evidence; nếu không mirror vẫn bị tính independent.
    # File missing không đổi evidence; remap toàn bộ mỗi tick từng mất ~7s.
    if parsed or full or store.meta_get("mapping_version") != "map-2":
        dedup = mark_mirrors(store)
        remap_projects(store)
        from personal_harness.discovery import backfill_observations

        backfill_observations(store)
    else:
        dedup = json.loads(store.meta_get("dedup") or "{}")
    if force_verify or full:
        store.meta_set("last_full_verify_at", now)
    latest = store.con.execute("SELECT MAX(NULLIF(seen,'')) FROM messages").fetchone()[0] or ""
    after_messages = store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    summary = {
        "parsed": parsed,
        "skipped": skipped,
        "errors": errors,
        "pattern_hash": current_hash,
        "new": new,
        "modified": modified,
        "unchanged": unchanged,
        "failed": failed,
        "partial": partial,
        "missing": missing,
        "messages_parsed": inserted,
        "messages_inserted": max(0, after_messages - before_messages),
        "files_hashed": hashed,
        "bytes_read": bytes_read,
        "full_verify": bool(force_verify or full),
        "eligible": inventory.get("eligible", 0),
        "discovered": inventory.get("file_count", 0),
        "dedup": dedup,
        "by_agent": by_agent,
    }
    store.meta_set("learn_local", json.dumps(summary, ensure_ascii=False))
    store.meta_set("last_scan_at", now)
    store.meta_set("last_successful_scan_at", now if errors == 0 or parsed or unchanged else store.meta_get("last_successful_scan_at"))
    if parsed:
        store.meta_set("last_ingested_at", now)
    if latest:
        store.meta_set("latest_message_at", latest)
    if progress:
        for name, info in (inventory.get("agents") or {}).items():
            if name not in {"cursor", "grok", "codex", "claude", "gemini", "copilot", "antigravity"}:
                if not info.get("present"):
                    progress.line(f"[{name}] source không tồn tại")
                continue
            row = by_agent.get(name) or {"files": 0, "modified": 0, "messages": 0}
            if not info.get("present"):
                progress.line(f"[{name}] source không tồn tại")
            elif (info.get("eligible") or 0) == 0:
                progress.line(f"[{name}] không có transcript hỗ trợ")
            else:
                progress.line(
                    f"[{name}] {info.get('eligible', 0)} files | {row['modified']} modified | {row['messages']} messages"
                )
        if parsed == 0:
            progress.line("Không có dữ liệu mới.")
    else:
        _print(f"local xong: đọc {parsed}, bỏ qua {skipped}, lỗi {errors}")
    return summary


def _login(author) -> str:
    if not isinstance(author, dict):
        return ""
    return str(author.get("login") or "")


def _tags(body: str) -> str:
    import re

    found = [name for name, regex in TAG_RULES if re.search(regex, body, re.I)]
    return ",".join(found) if found else "khac"


def _graphql(query: str, cursor: str | None) -> dict:
    payload = json.dumps({"query": query, "variables": {"cursor": cursor}}).encode("utf-8")
    proc = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=payload,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace")[:500]
        raise RuntimeError(err or "gh graphql lỗi")
    return json.loads(proc.stdout.decode("utf-8"))


def learn_github(store) -> dict:
    config = load_config()
    repo = config.get("github_repo", "Halovi-Vietnam/RailwayPatrol")
    author = config.get("pr_author", "winhtuan")
    reviewer = config.get("reviewer_login", "lehuuthien2").lower()
    query = GRAPHQL % (repo, author)
    cursor = None
    pr_count = 0
    comment_count = 0
    store.con.execute("DELETE FROM prs")
    store.con.execute("DELETE FROM review_comments")
    while True:
        data = _graphql(query, cursor)
        if data.get("errors"):
            raise RuntimeError(json.dumps(data["errors"], ensure_ascii=False)[:500])
        search = data["data"]["search"]
        for node in search["nodes"]:
            if not node or "number" not in node:
                continue
            files = [item["path"] for item in (node.get("files") or {}).get("nodes") or [] if item]
            reviews = []
            for review in (node.get("reviews") or {}).get("nodes") or []:
                if not review:
                    continue
                reviews.append(
                    {
                        "login": _login(review.get("author")),
                        "state": review.get("state") or "",
                        "body": redact(review.get("body") or "")[:1500],
                        "at": review.get("submittedAt") or "",
                        "url": review.get("url") or "",
                    }
                )
            store.con.execute(
                """
                INSERT INTO prs(number, title, url, state, merged_at, created_at, review_decision, files_json, reviews_json)
                VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    node["number"],
                    node.get("title") or "",
                    node.get("url") or "",
                    node.get("state") or "",
                    node.get("mergedAt") or "",
                    node.get("createdAt") or "",
                    node.get("reviewDecision") or "",
                    json.dumps(files, ensure_ascii=False),
                    json.dumps(reviews, ensure_ascii=False),
                ),
            )
            pr_count += 1
            comment_count += _store_review_bodies(store, node["number"], reviews, reviewer)
            for item in (node.get("comments") or {}).get("nodes") or []:
                if _login(item.get("author")).lower() != reviewer:
                    continue
                comment_count += _insert_comment(
                    store,
                    node["number"],
                    item.get("url") or f"issue-{node['number']}-{comment_count}",
                    "",
                    item.get("body") or "",
                    (item.get("createdAt") or "")[:10],
                    0,
                    0,
                    "",
                    "issue",
                )
            for thread in (node.get("reviewThreads") or {}).get("nodes") or []:
                if not thread:
                    continue
                resolved = 1 if thread.get("isResolved") else 0
                outdated = 1 if thread.get("isOutdated") else 0
                for item in (thread.get("comments") or {}).get("nodes") or []:
                    if _login(item.get("author")).lower() != reviewer:
                        continue
                    commit = ((item.get("commit") or {}) or {}).get("oid") or ""
                    comment_count += _insert_comment(
                        store,
                        node["number"],
                        item.get("url") or "",
                        item.get("path") or "",
                        item.get("body") or "",
                        (item.get("createdAt") or "")[:10],
                        resolved,
                        1 if item.get("outdated") or outdated else 0,
                        commit,
                        "inline",
                    )
        if not search["pageInfo"]["hasNextPage"]:
            break
        cursor = search["pageInfo"]["endCursor"]
    store.commit()
    summary = {"prs": pr_count, "reviewer_comments": comment_count}
    store.meta_set("learn_github", json.dumps(summary))
    _print(f"github xong: {pr_count} PR, {comment_count} nhận xét của reviewer")
    return summary


def _store_review_bodies(store, number: int, reviews: list[dict], reviewer: str) -> int:
    saved = 0
    for index, review in enumerate(reviews):
        if review["login"].lower() != reviewer or not review["body"].strip():
            continue
        saved += _insert_comment(
            store,
            number,
            review.get("url") or f"review-{number}-{index}",
            "",
            review["body"],
            (review["at"] or "")[:10],
            0,
            0,
            "",
            f"review-{review['state']}",
        )
    return saved


def _insert_comment(store, number, url, path, body, created, resolved, outdated, commit_id, kind) -> int:
    body = redact(body).strip()
    if not body:
        return 0
    if not url:
        url = hashlib.sha1(f"{number}|{path}|{body[:80]}".encode("utf-8")).hexdigest()[:16]
    store.con.execute(
        """
        INSERT OR REPLACE INTO review_comments
        (id, pr, url, path, body, created, resolved, outdated, commit_id, kind, tags)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            hashlib.sha1(url.encode("utf-8")).hexdigest()[:24],
            number,
            url,
            path,
            body[:2000],
            created,
            resolved,
            outdated,
            commit_id,
            kind,
            _tags(body),
        ),
    )
    return 1


def learn_git(store) -> dict:
    config = load_config()
    repo = Path(config.get("local_repo", ""))
    if not repo.exists():
        raise RuntimeError(f"không thấy repo local {repo}")
    user_emails = {item.lower() for item in config.get("user_emails", [])}
    reviewer_emails = {item.lower() for item in config.get("reviewer_emails", [])}
    proc = subprocess.run(
        ["git", "-C", str(repo), "log", "--all", "--name-only", "--pretty=format:@@@%ae%x09%an"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[:300])
    text = proc.stdout.decode("utf-8", "replace")
    counts = Counter()
    user_dirs = Counter()
    reviewer_dirs = Counter()
    current = "other"
    for line in text.splitlines():
        if line.startswith("@@@"):
            email, _, name = line[3:].partition("\t")
            mail = email.lower()
            if mail in user_emails:
                current = "user"
            elif mail in reviewer_emails or "lehuuthien2" in mail:
                current = "reviewer"
            else:
                current = "other"
            counts[current] += 1
            counts[f"name:{current}:{name}"] += 1
            continue
        if not line.strip() or current == "other":
            continue
        top = line.replace("\\", "/").split("/", 1)[0]
        if current == "user":
            user_dirs[top] += 1
        else:
            reviewer_dirs[top] += 1
    summary = {
        "user_commits": counts["user"],
        "reviewer_commits": counts["reviewer"],
        "other_commits": counts["other"],
        "user_dirs": user_dirs.most_common(12),
        "reviewer_dirs": reviewer_dirs.most_common(12),
        "user_names": {key: value for key, value in counts.items() if key.startswith("name:user:")},
        "reviewer_names": {key: value for key, value in counts.items() if key.startswith("name:reviewer:")},
    }
    store.set_git("summary", summary)
    _print(
        f"git xong: mình {summary['user_commits']} commit, reviewer {summary['reviewer_commits']} commit"
    )
    return summary
