"""Truy vết marker qua transcript, parser và SQLite. Không in nội dung."""

from __future__ import annotations

from pathlib import Path

from personal_harness.extract import parse_jsonl, text_hash
from personal_harness.inventory import collect_inventory, conversation_files
from personal_harness.learn import _file_date, _iter_lines
from personal_harness.scan import is_secret


def trace_marker(store, marker: str) -> dict:
    marker = (marker or "").strip()
    result = {
        "marker": marker,
        "stage": "SOURCE_TRANSCRIPT_UNAVAILABLE",
        "hits": [],
    }
    if not marker:
        result["stage"] = "FAILED"
        result["reason"] = "thiếu marker"
        return result
    inventory = collect_inventory()
    eligible = {item["path"]: item for item in conversation_files(inventory) if item.get("status") == "eligible"}
    found_source = False
    for path_str, item in eligible.items():
        path = Path(path_str)
        if is_secret(path) or not path.exists():
            continue
        try:
            raw_hit = _file_contains(path, marker)
        except OSError:
            continue
        if not raw_hit:
            continue
        found_source = True
        parsed = []
        try:
            parsed = parse_jsonl(_iter_lines(path), path_str, _file_date(path.stat().st_mtime))
        except Exception as exc:
            result["hits"].append(
                {
                    "source": item.get("agent"),
                    "path": path_str,
                    "stage": "FAILED",
                    "reason": type(exc).__name__,
                }
            )
            continue
        matched = [msg for msg in parsed if marker in (msg.get("text") or "")]
        scan = store.scan_row(path_str)
        db_rows = []
        for msg in matched:
            digest = text_hash(msg["text"])
            rows = store.con.execute(
                """
                SELECT id, agent, project, mapping_status, evidence_scope, independent, seen, chars, ingested_at
                FROM messages
                WHERE source_path=? AND session_id=? AND text_hash=?
                """,
                (path_str, msg["session_id"], digest),
            ).fetchall()
            db_rows.extend(dict(row) for row in rows)
        stage = "SOURCE"
        if matched:
            stage = "PARSER"
        if db_rows:
            stage = "SQLITE"
        elif matched and scan and path.exists() and (
            scan["size"] != path.stat().st_size or abs((scan["mtime"] or 0) - path.stat().st_mtime) > 0.001
        ):
            stage = "PENDING_SOURCE_WRITE" if not scan else "PENDING_INGEST"
        result["hits"].append(
            {
                "source": item.get("agent"),
                "path": path_str,
                "eligible": True,
                "parser_user_messages": len(parsed),
                "parser_marker_hits": len(matched),
                "scan_status": scan["status"] if scan else "",
                "scan_at": scan["scanned_at"] if scan else "",
                "db_rows": [
                    {
                        "id": row["id"],
                        "project": row["project"],
                        "mapping_status": row["mapping_status"],
                        "evidence_scope": row["evidence_scope"],
                        "independent": row["independent"],
                        "seen": row["seen"],
                        "ingested_at": row["ingested_at"] if "ingested_at" in row.keys() else "",
                    }
                    for row in db_rows
                ],
                "stage": stage,
            }
        )
    if not found_source:
        # Có file hội thoại nhưng marker chưa flush.
        result["stage"] = "PENDING_SOURCE_WRITE" if eligible else "SOURCE_TRANSCRIPT_UNAVAILABLE"
        return result
    stages = [hit["stage"] for hit in result["hits"]]
    if any(stage == "SQLITE" for stage in stages):
        result["stage"] = "SQLITE"
    elif any(stage == "PARSER" for stage in stages):
        result["stage"] = "PARSER"
    elif any(stage == "PENDING_INGEST" for stage in stages):
        result["stage"] = "PENDING_INGEST"
    else:
        result["stage"] = stages[0] if stages else "SOURCE"
    return result


def format_trace(payload: dict) -> str:
    lines = [f"marker={payload.get('marker')}", f"stage={payload.get('stage')}"]
    if payload.get("reason"):
        lines.append(f"reason={payload['reason']}")
    for hit in payload.get("hits") or []:
        lines.append(
            f"{hit.get('source')} stage={hit.get('stage')} parser={hit.get('parser_marker_hits')} "
            f"scan={hit.get('scan_status') or '-'} at={hit.get('scan_at') or '-'}"
        )
        for row in hit.get("db_rows") or []:
            lines.append(
                f"  db id={row['id']} project={row['project']} mapping={row['mapping_status']} "
                f"evidence={row['evidence_scope']} independent={row['independent']} "
                f"seen={row['seen']} ingested_at={row.get('ingested_at') or '-'}"
            )
        lines.append(f"  path={hit.get('path')}")
    if not payload.get("hits"):
        lines.append("không thấy marker trong transcript eligible")
    return "\n".join(lines)


def _file_contains(path: Path, marker: str) -> bool:
    needle = marker.encode("utf-8")
    if path.name.lower().endswith(".zst"):
        for line in _iter_lines(path):
            if marker in line:
                return True
        return False
    with path.open("rb") as handle:
        prev = b""
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                return False
            data = prev + chunk
            if needle in data:
                return True
            prev = data[-len(needle) :]
