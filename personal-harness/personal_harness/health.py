"""Báo cáo sức khỏe pipeline. doctor chỉ đọc."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from personal_harness.identity import unmapped_project
from personal_harness.paths import db_path, harness_home, load_config
from personal_harness.scan import agent_home, agent_roots
from personal_harness.store import Store

STALE_SCAN_HOURS = 6
SOURCE_FOCUS = ("cursor", "grok", "grokbot", "codex", "claude", "gemini", "codeium", "agents", "copilot", "antigravity")


def _parse_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _age_hours(value: str) -> float | None:
    stamp = _parse_time(value)
    if not stamp:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - stamp).total_seconds() / 3600


def source_status(agent: str, info: dict, last_scan: str, last_message: str, errors: int) -> str:
    name = "gemini" if agent == "antigravity" else agent
    if agent == "antigravity":
        gemini_root = agent_home() / ".gemini" / "antigravity"
        if not gemini_root.exists():
            return "source_missing"
    elif not info.get("present"):
        return "source_missing"
    if errors:
        return "parse_error"
    if info.get("unsupported"):
        return "unsupported"
    eligible = info.get("eligible") or info.get("conversation_files") or 0
    if eligible == 0:
        return "no_new_data"
    age = _age_hours(last_scan)
    if age is None:
        return "unknown"
    if age > STALE_SCAN_HOURS:
        return "stale_scan"
    if last_message:
        return "healthy"
    return "no_new_data"


def coverage_rows(store: Store) -> list[dict]:
    discover = json.loads(store.meta_get("discover") or "{}")
    agents = discover.get("agents") or discover
    last_scan = store.meta_get("last_scan_at") or store.meta_get("last_successful_scan_at")
    local = json.loads(store.meta_get("learn_local") or "{}")
    rows = []
    names = []
    for agent, _root in agent_roots():
        names.append(agent)
    if "gemini" in names and "antigravity" not in names:
        names.append("antigravity")
    for agent in names:
        key = "gemini" if agent == "antigravity" else agent
        info = agents.get(key) or {}
        if agent == "antigravity":
            stats = store.con.execute(
                """
                SELECT COUNT(*) messages, COUNT(DISTINCT session_id) sessions, MAX(NULLIF(seen,'')) latest
                FROM messages WHERE source_path LIKE '%antigravity%'
                """
            ).fetchone()
            parsed = store.con.execute(
                "SELECT COUNT(*) FROM scans WHERE path LIKE '%antigravity%' AND status IN ('parsed','unchanged','partial')"
            ).fetchone()[0]
            discovered = store.con.execute(
                "SELECT COUNT(*) FROM files WHERE kind='conversation' AND path LIKE '%antigravity%'"
            ).fetchone()[0]
            eligible = store.con.execute(
                "SELECT COUNT(*) FROM files WHERE kind='conversation' AND path LIKE '%antigravity%' AND IFNULL(status,'') IN ('eligible','')"
            ).fetchone()[0]
        else:
            stats = store.con.execute(
                """
                SELECT COUNT(*) messages, COUNT(DISTINCT session_id) sessions, MAX(NULLIF(seen,'')) latest
                FROM messages WHERE agent=?
                """,
                (agent,),
            ).fetchone()
            parsed = store.con.execute(
                "SELECT COUNT(*) FROM scans WHERE path LIKE ? AND IFNULL(status,'') != 'missing'",
                (f"%{Path(info.get('root') or agent).name}%",),
            ).fetchone()[0]
        errors = 0
        if agent != "antigravity":
            errors = store.con.execute(
                "SELECT COUNT(*) FROM scans WHERE status='failed' AND path LIKE ?",
                (f"%{(info.get('root') or '')}%",),
            ).fetchone()[0]
        latest = stats["latest"] or ""
        ag_info = {
            "present": (agent_home() / ".gemini" / "antigravity").exists(),
            "eligible": 1 if (agent_home() / ".gemini" / "antigravity" / "brain").exists() else 0,
        }
        status = source_status(agent, info if agent != "antigravity" else ag_info, last_scan, latest, errors)
        if agent == "copilot" and not info.get("present"):
            status = "source_missing"
        rows.append(
            {
                "source": agent,
                "discovered": (info.get("kinds") or {}).get("conversation", info.get("conversation_files", 0))
                if agent != "antigravity"
                else discovered,
                "eligible": info.get("eligible", info.get("conversation_files", 0)) if agent != "antigravity" else eligible,
                "parsed": parsed,
                "sessions": stats["sessions"] or 0,
                "messages": stats["messages"] or 0,
                "latest_message": latest,
                "last_scan": last_scan,
                "errors": errors,
                "status": status,
            }
        )
    return rows


def inventory_warning(store: Store) -> str:
    discovered = store.meta_get("last_discovered_at")
    scanned = store.meta_get("last_scan_at")
    if not discovered:
        return "Inventory chưa có lần discover mới. Không dùng snapshot cũ làm coverage."
    if scanned and discovered < scanned:
        return ""
    age = _age_hours(discovered)
    if age is not None and age > 24:
        return f"Inventory đã {int(age)} giờ. Chạy discover hoặc tick để làm mới."
    return ""


def duplicate_summary(store: Store) -> dict:
    raw = store.meta_get("dedup")
    if raw:
        return json.loads(raw)
    return {
        "exact_duplicate": 0,
        "cross_source_duplicate": 0,
        "suspected_duplicate_sessions": 0,
        "unique_message": store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "unique_session": store.con.execute("SELECT COUNT(DISTINCT session_id) FROM messages").fetchone()[0],
    }


def unmapped_count(store: Store) -> int:
    cols = {row[1] for row in store.con.execute("PRAGMA table_info(messages)")}
    if "mapping_status" in cols:
        filled = store.con.execute(
            "SELECT COUNT(*) FROM messages WHERE IFNULL(mapping_status,'')!=''"
        ).fetchone()[0]
        if filled:
            return store.con.execute(
                "SELECT COUNT(*) FROM messages WHERE mapping_status IN ('unmapped','ambiguous')"
            ).fetchone()[0]
    config = load_config()
    names = set((config.get("projects") or {}).keys())
    rows = store.con.execute("SELECT DISTINCT project FROM messages").fetchall()
    count = 0
    for row in rows:
        project = row["project"] or ""
        if not project or project not in names:
            n = store.con.execute(
                "SELECT COUNT(*) FROM messages WHERE IFNULL(project,'')=?",
                (project,),
            ).fetchone()[0]
            count += n
    return count


def scheduled_task_status() -> str:
    try:
        proc = subprocess.run(
            ["schtasks", "/query", "/tn", "PersonalHarnessTick", "/fo", "LIST"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "không truy cập được"
    if proc.returncode != 0:
        return "không thấy task"
    text = proc.stdout or ""
    for line in text.splitlines():
        if line.lower().startswith("status:") or line.lower().startswith("trạng thái:"):
            return line.split(":", 1)[-1].strip()
    return "có task"


def status_text(store: Store | None = None) -> str:
    own = store is None
    store = store or Store(db_path())
    try:
        from personal_harness.progress import read_state

        last = store.con.execute(
            "SELECT finished_at, duration_ms, status, exit_code, summary_json FROM tick_runs ORDER BY finished_at DESC LIMIT 1"
        ).fetchone()
        state = read_state()
        lock = harness_home() / "data" / "tick.lock"
        running = lock.exists()
        stage = state.get("stage") or ("LOCKED" if running else "SUCCESS")
        if running:
            health = "SCANNING" if "Discover" in str(stage) else "LEARNING"
        elif last and last["status"] in {"failed"}:
            health = "FAILED"
        elif last and last["status"] in {"partial_failure"}:
            health = "PARTIAL_FAILURE"
        elif last and last["status"] in {"no_new_data"}:
            health = "NO_NEW_DATA"
        elif last and last["status"] in {"skipped_locked"}:
            health = "LOCKED"
        else:
            health = "SUCCESS" if last else "NO_NEW_DATA"
        today = datetime.now().date().isoformat()
        inserted_today = 0
        inserted_24h = 0
        cols = {row[1] for row in store.con.execute("PRAGMA table_info(messages)")}
        if "ingested_at" in cols:
            inserted_today = store.con.execute(
                "SELECT COUNT(*) FROM messages WHERE ingested_at != '' AND date(ingested_at, 'localtime') = ?",
                (today,),
            ).fetchone()[0]
            cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
            inserted_24h = store.con.execute(
                "SELECT COUNT(*) FROM messages WHERE ingested_at != '' AND ingested_at >= ?",
                (cutoff,),
            ).fetchone()[0]
        summary = {}
        if last and last["summary_json"]:
            try:
                summary = json.loads(last["summary_json"])
            except json.JSONDecodeError:
                summary = {}
        unknown_ingest = 0
        if "ingested_at" in cols:
            unknown_ingest = store.con.execute(
                "SELECT COUNT(*) FROM messages WHERE IFNULL(ingested_at,'')=''"
            ).fetchone()[0]
        from personal_harness.effectiveness import funnel_counts
        from personal_harness.render import collect

        funnel = funnel_counts(store)
        lessons = collect(store)["lessons"]
        pending = sum(1 for item in lessons if item["status"] == "pending_review")
        conflicts = sum(1 for item in lessons if item["status"] == "conflicting")
        insufficient = [item for item in lessons if item["status"] == "insufficient"]
        approved = 0
        prefs = harness_home() / "memory" / "preferences.jsonl"
        if prefs.exists():
            approved = sum(1 for line in prefs.read_text(encoding="utf-8").splitlines() if line.strip())
        ctx = harness_home() / "data" / "generated" / "harness2" / "context.md"
        lines = [
            "PERSONAL HARNESS STATUS",
            f"Health: {health}",
            f"Stage: {stage}",
            "",
            "Pipeline",
            f"  Last tick: {(last['finished_at'] if last else 'N/A')} status={(last['status'] if last else 'N/A')}",
            f"  Duration: {(str(last['duration_ms']) + ' ms') if last else 'N/A'}",
            f"  Files changed: {summary.get('files_modified', 'N/A')}",
            f"  Files fully hashed: {summary.get('files_hashed', 'N/A')}",
            f"  Messages inserted: {summary.get('messages_inserted', 'N/A')}",
            "  Next scheduled run: xem dòng Next scheduled run bên dưới",
            "",
            "Learning",
            f"  Total messages: {funnel['raw']}",
            f"  Independent messages: {funnel['independent']}",
            f"  Eligible evidence: {funnel['eligible']}",
            f"  Messages ingested today: {inserted_today if 'ingested_at' in cols else 'N/A'}",
            f"  Messages ingested 24h: {inserted_24h if 'ingested_at' in cols else 'N/A'}",
            f"  Historical missing ingested_at: {unknown_ingest if 'ingested_at' in cols else 'N/A'}",
            f"  Pending review: {pending}",
            f"  Conflicts: {conflicts}",
            f"  Insufficient: {', '.join(item['id'] + ' sessions=' + str(item['sessions']) for item in insufficient) or 'none'}",
            f"  Approved rules: {approved}",
            "",
            "Context",
            "  Repository: harness2",
            f"  Global rules: {approved}",
            f"  Overview available: {'yes' if (harness_home() / 'projects' / 'harness2' / 'overview.md').exists() else 'no'}",
            f"  Last content change: {datetime.fromtimestamp(ctx.stat().st_mtime).isoformat(timespec='seconds') if ctx.exists() else 'N/A'}",
            f"  Integration status: {'GENERATED' if ctx.exists() else 'N/A'}",
            "",
            "Sources",
        ]
        lines.append("Lưu ý: seen chỉ có ngày; ingested_at trống nghĩa là dữ liệu lịch sử chưa đo, không phải 0.")
        err_log = harness_home() / "data" / "tick.log.err"
        if err_log.exists() and err_log.stat().st_size:
            lines.append("Last error: xem data/tick.log.err")
        else:
            lines.append("Last error: không có")
        try:
            proc = subprocess.run(
                ["schtasks", "/query", "/tn", "PersonalHarnessTick", "/fo", "LIST"],
                capture_output=True,
                text=True,
                check=False,
            )
            for raw in (proc.stdout or "").splitlines():
                if raw.lower().startswith("next run time:") or raw.lower().startswith("lần chạy tiếp theo:"):
                    lines.append("Next scheduled run: " + raw.split(":", 1)[-1].strip())
        except OSError:
            lines.append("Next scheduled run: không đọc được")
        lines.append("")
        lines.append("Source health:")
        ingested_by_agent = {}
        if "ingested_at" in cols:
            for row in store.con.execute(
                "SELECT agent, MAX(NULLIF(ingested_at,'')) AS last_ingested, MAX(NULLIF(seen,'')) AS last_seen FROM messages GROUP BY agent"
            ):
                ingested_by_agent[row["agent"]] = row
        for row in coverage_rows(store):
            extra = ingested_by_agent.get(row["source"])
            last_ingested = extra["last_ingested"] if extra else ""
            lines.append(
                f"- {row['source']}: {row['status']} latest_message={row['latest_message'] or '-'} "
                f"last_ingested={last_ingested or 'chưa có'} parsed={row['parsed']}"
            )
        return "\n".join(lines)
    finally:
        if own:
            store.close()


def doctor_text(store: Store | None = None) -> str:
    own = store is None
    store = store or Store(db_path())
    try:
        lines = ["# Doctor", ""]
        try:
            store.con.execute("SELECT 1 FROM messages LIMIT 1").fetchone()
            lines.append("- Database: mở được")
        except Exception as exc:
            lines.append(f"- Database: lỗi {type(exc).__name__}")
        lines.append(f"- Schema: {store.meta_get('schema_version') or 'cũ'}")
        lines.append(f"- Last discovered: {store.meta_get('last_discovered_at') or 'chưa có'}")
        lines.append(f"- Last scan: {store.meta_get('last_scan_at') or 'chưa có'}")
        lines.append(f"- Last successful scan: {store.meta_get('last_successful_scan_at') or 'chưa có'}")
        lines.append(f"- Last ingested: {store.meta_get('last_ingested_at') or 'chưa có'}")
        lines.append(f"- Latest message: {store.meta_get('latest_message_at') or 'chưa có'}")
        lines.append(f"- Last report: {store.meta_get('last_report_at') or 'chưa có'}")
        lines.append(f"- Last sync: {store.meta_get('last_sync_at') or 'chưa có'}")
        last_tick = store.con.execute(
            "SELECT run_id, finished_at, status, exit_code FROM tick_runs ORDER BY finished_at DESC LIMIT 1"
        ).fetchone()
        if last_tick:
            lines.append(
                f"- Last tick: {last_tick['finished_at']} {last_tick['status']} exit={last_tick['exit_code']} id={last_tick['run_id']}"
            )
        else:
            lines.append("- Last tick: chưa có bản ghi tick_runs")
        warn = inventory_warning(store)
        if warn:
            lines.append(f"- Cảnh báo inventory: {warn}")
        lines.append(f"- Unmapped messages: {unmapped_count(store)}")
        dup = duplicate_summary(store)
        lines.append(
            "- Dedup: exact={exact_duplicate} cross={cross_source_duplicate} suspected_sessions={suspected_duplicate_sessions} unique_msg={unique_message} unique_session={unique_session}".format(
                **dup
            )
        )
        lines.append(f"- Scheduled Task: {scheduled_task_status()}")
        from personal_harness.progress import read_state

        state = read_state()
        if state:
            lines.append(f"- Current stage: {state.get('stage')} at {state.get('at')}")
        lines.append("- Tick success không đồng nghĩa đã học tin mới. Dùng status để xem NO_NEW_DATA.")
        try:
            from personal_harness.auto import resolve_python
            from personal_harness.evidence import evidence_counts

            lines.append(f"- Python: {resolve_python()}")
            counts = evidence_counts(store)
            lines.append(
                f"- Mapping verified={counts['verified']} unmapped={counts['unmapped']} ambiguous={counts['mapping_ambiguous']} n/a={counts['not_applicable']}"
            )
            lines.append(
                f"- Evidence global={counts['eligible_global']} project={counts['eligible_project']} historical={counts['historical']} ambiguous={counts['ambiguous']} excluded={counts['excluded']}"
            )
        except Exception as exc:
            lines.append(f"- Evidence: chưa tính được ({type(exc).__name__})")
        lines += ["", "## Source", ""]
        for row in coverage_rows(store):
            lines.append(
                f"- {row['source']}: {row['status']} discovered={row['discovered']} eligible={row['eligible']} parsed={row['parsed']} sessions={row['sessions']} messages={row['messages']} latest={row['latest_message'] or '-'} errors={row['errors']}"
            )
        missing = [name for name, root in agent_roots() if not root.exists()]
        if missing:
            lines.append("")
            lines.append("Nguồn không có thư mục: " + ", ".join(missing) + ". Đây không phải lỗi parser.")
        ag_root = agent_home() / ".gemini" / "antigravity"
        antigravity_db = list((ag_root / "conversations").glob("*.db")) if ag_root.exists() else []
        if antigravity_db:
            lines.append("Antigravity SQLite hội thoại chưa đọc. Chỉ ingest transcript.jsonl nếu parser nhận USER_INPUT.")
        lines += [
            "",
            "Gợi ý: python -m personal_harness discover && python -m personal_harness learn --source local && python -m personal_harness report",
            "",
        ]
        return "\n".join(lines)
    finally:
        if own:
            store.close()


def coverage_markdown(store: Store, facts: dict) -> str:
    warn = inventory_warning(store)
    lines = [
        "# Độ phủ dữ liệu",
        "",
        "Coverage lấy từ inventory lần discover/learn gần nhất, không dùng snapshot máy cũ.",
        "",
    ]
    if warn:
        lines += [f"**Cảnh báo:** {warn}", ""]
    lines += [
        "| Source | Discovered | Eligible | Parsed | Sessions | Messages | Latest message | Last scan | Errors | Status |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in coverage_rows(store):
        lines.append(
            f"| {row['source']} | {row['discovered']} | {row['eligible']} | {row['parsed']} | {row['sessions']} | {row['messages']} | {row['latest_message'] or ''} | {row['last_scan'] or ''} | {row['errors']} | {row['status']} |"
        )
    local = json.loads(store.meta_get("learn_local") or "{}")
    github = json.loads(store.meta_get("learn_github") or "{}")
    dup = duplicate_summary(store)
    lines += [
        "",
        f"- Bản ghi tin độc lập (independent=1): {dup.get('unique_message', facts.get('unique'))}.",
        f"- Phiên độc lập: {dup.get('unique_session', '')}.",
        f"- Mirror Cursor/Grok (independent=0): {dup.get('cross_source_duplicate', 0)}.",
        f"- Session nghi trùng: {dup.get('suspected_duplicate_sessions', 0)}.",
        f"- Exact duplicate cùng file: {dup.get('exact_duplicate', 0)}.",
        f"- Tin chưa map repo: {unmapped_count(store)}.",
        f"- File đọc lần local gần nhất: {local.get('parsed', 0)}, không đổi: {local.get('unchanged', local.get('skipped', 0))}, lỗi: {local.get('errors', 0)}.",
        f"- File mới: {local.get('new', 0)}, sửa: {local.get('modified', 0)}, partial: {local.get('partial', 0)}, missing: {local.get('missing', 0)}.",
        f"- PR đã lấy: {github.get('prs', 'chưa chạy')}. Nhận xét reviewer đã lưu: {github.get('reviewer_comments', 'chưa chạy')}.",
        f"- Khoảng ngày tin nhắn: {facts.get('first') or 'không có'} → {facts.get('last') or 'không có'}.",
        "",
        "## Không đọc được hoặc cố ý bỏ",
        "",
        "- File tên chứa credential, token, cookie, oauth, pem, key: không mở.",
        "- SQLite hội thoại Antigravity (`conversations/*.db`) không giải mã. Chỉ đọc `transcript.jsonl` nếu có.",
        "- `transcript_full` và thư mục `chunks` bị bỏ vì trùng `transcript.jsonl`.",
        "- Cache, venv, extension, trình duyệt, model weights không thuộc phạm vi.",
        "- Bản sao Cursor/Grok giữ provenance cả hai nguồn; evidence độc lập chỉ tính một lần.",
        "- Cùng một câu ở hai session khác nhau vẫn là hai sự kiện.",
        "",
    ]
    return "\n".join(lines)
