"""Phân loại evidence đủ điều kiện học. Không xoá message gốc."""

from __future__ import annotations

from pathlib import Path

from personal_harness.identity import resolve_mapping
from personal_harness.paths import load_config


def is_subagent(source_path: str) -> bool:
    return "subagents" in [part.lower() for part in Path(source_path or "").parts]


def classify_evidence(row: dict, config: dict | None = None) -> tuple[str, str]:
    """Trả (scope, reason). scope: global, project, historical, ambiguous, excluded."""
    source = row.get("source_path") or ""
    if is_subagent(source):
        return "excluded", "subagent_instruction"
    if int(row.get("independent") or 0) == 0:
        return "excluded", "mirror_or_format_duplicate"
    status = row.get("mapping_status") or ""
    project = row.get("project") or ""
    names = set(((config or load_config()).get("projects") or {}).keys())
    if status == "ambiguous":
        return "ambiguous", "mapping_ambiguous"
    if status == "not_applicable":
        return "global", "general_conversation"
    if status == "verified" and project in names:
        return "project", "verified_repo"
    if status in {"", "unmapped"} or project not in names:
        # Thiếu native_id không loại evidence nếu tin vẫn independent.
        reason = "independent_unmapped"
        if not (row.get("native_id") or ""):
            reason = "independent_unmapped_missing_native_id"
        return "global", reason
    return "ambiguous", "unmapped_or_unknown"


def _snapshot_path(store) -> "Path":
    from pathlib import Path

    return Path(store.path).with_name("mapping-snapshot.json")


def save_mapping_snapshot(store) -> None:
    """Lưu mapping hiện tại để rollback. Không chứa nội dung tin."""
    import json

    rows = [
        dict(row)
        for row in store.con.execute(
            """
            SELECT id, project, original_project, mapping_method, mapping_status,
                   mapping_confidence, mapping_version, evidence_scope, evidence_reason
            FROM messages
            """
        )
    ]
    _snapshot_path(store).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def rollback_mapping(store) -> int:
    import json

    path = _snapshot_path(store)
    if not path.exists():
        return 0
    rows = json.loads(path.read_text(encoding="utf-8"))
    store.con.executemany(
        """
        UPDATE messages
        SET project=?, original_project=?, mapping_method=?, mapping_status=?,
            mapping_confidence=?, mapping_version=?, evidence_scope=?, evidence_reason=?
        WHERE id=?
        """,
        [
            (
                row.get("project") or "",
                row.get("original_project") or "",
                row.get("mapping_method") or "",
                row.get("mapping_status") or "",
                row.get("mapping_confidence") or "",
                row.get("mapping_version") or "",
                row.get("evidence_scope") or "",
                row.get("evidence_reason") or "",
                row["id"],
            )
            for row in rows
        ],
    )
    store.commit()
    return len(rows)


def apply_mapping_and_evidence(store, dry_run: bool = False) -> dict:
    """Gắn mapping/evidence. Không sửa text. dry-run không ghi DB."""
    config = load_config()
    rows = store.con.execute(
        "SELECT id, source_path, session_id, agent, project, independent, native_id, mapping_method, mapping_status, evidence_scope FROM messages"
    ).fetchall()
    parent_project: dict[str, str] = {}
    pending = []
    cwd_cache: dict[str, str] = {}
    stats = {
        "verified": 0,
        "inferred": 0,
        "ambiguous": 0,
        "unmapped": 0,
        "not_applicable": 0,
        "changed": 0,
        "evidence": {},
        "reasons": {},
        "causes": {},
        "dry_run": dry_run,
    }
    for row in rows:
        source = row["source_path"]
        if source not in cwd_cache:
            # Path Cursor/Grok đã map được từ slug; không đọc lại transcript mỗi tick.
            from personal_harness.identity import canonical_project

            cwd_cache[source] = "" if canonical_project(source) else _live_cwd(source)
        cwd = cwd_cache[source]
        mapped = resolve_mapping(source, cwd=cwd, config=config)
        pending.append((row, mapped))
        if mapped["mapping_status"] == "verified" and not is_subagent(row["source_path"]):
            parent_project[row["session_id"]] = mapped["project"]
    updates = []
    for row, mapped in pending:
        if is_subagent(row["source_path"]):
            mapped = resolve_mapping(
                row["source_path"],
                config=config,
                parent_project=parent_project.get(_parent_session(row["source_path"]), ""),
            )
        if (row["mapping_method"] or "") == "user":
            mapped = {
                "project": row["project"],
                "original_project": row["project"],
                "mapping_method": "user",
                "mapping_status": "verified",
                "mapping_confidence": "high",
                "mapping_version": mapped["mapping_version"],
                "reason": "user_confirmed",
            }
        project = mapped["project"] if mapped["mapping_status"] == "verified" else (row["project"] or mapped["project"])
        if mapped["mapping_status"] in {"unmapped", "ambiguous", "not_applicable"}:
            project = mapped["project"] if mapped["mapping_status"] != "not_applicable" else ""
        evidence_row = {
            "source_path": row["source_path"],
            "independent": row["independent"],
            "native_id": row["native_id"],
            "mapping_status": mapped["mapping_status"],
            "project": project if mapped["mapping_status"] == "verified" else "",
        }
        scope, reason = classify_evidence(evidence_row, config)
        stats[mapped["mapping_status"]] = stats.get(mapped["mapping_status"], 0) + 1
        stats["evidence"][scope] = stats["evidence"].get(scope, 0) + 1
        stats["reasons"][mapped["reason"]] = stats["reasons"].get(mapped["reason"], 0) + 1
        cause = mapped["mapping_method"] + ":" + mapped["mapping_status"]
        stats["causes"][cause] = stats["causes"].get(cause, 0) + 1
        changed = (
            (row["project"] or "") != (project or "")
            or (row["mapping_method"] or "") != mapped["mapping_method"]
            or (row["mapping_status"] or "") != mapped["mapping_status"]
            or (row["evidence_scope"] or "") != scope
        )
        if changed:
            stats["changed"] += 1
        updates.append(
            (
                project or "",
                mapped["original_project"],
                mapped["mapping_method"],
                mapped["mapping_status"],
                mapped["mapping_confidence"],
                mapped["mapping_version"],
                scope,
                reason,
                row["id"],
            )
        )
    if dry_run:
        return stats
    if stats["changed"]:
        save_mapping_snapshot(store)
        store.con.executemany(
            """
            UPDATE messages
            SET project=?, original_project=?, mapping_method=?, mapping_status=?,
                mapping_confidence=?, mapping_version=?, evidence_scope=?, evidence_reason=?
            WHERE id=?
            """,
            updates,
        )
        store.con.execute(
            """
            UPDATE hits
            SET project=(
              SELECT messages.project FROM messages
              WHERE messages.source_path=hits.source_path
                AND messages.session_id=hits.session_id
                AND messages.text_hash=hits.text_hash
              LIMIT 1
            )
            """
        )
    store.commit()
    store.meta_set("mapping_version", "map-2")
    return stats


def _live_cwd(source_path: str) -> str:
    path = Path(source_path)
    if not path.exists() or path.suffix.lower() not in {".jsonl", ".zst"}:
        return ""
    try:
        from personal_harness.learn import _session_cwd

        return _session_cwd(path)
    except Exception:
        return ""


def _parent_session(source_path: str) -> str:
    parts = Path(source_path).parts
    lower = [part.lower() for part in parts]
    if "subagents" in lower:
        index = lower.index("subagents")
        if index >= 1:
            return parts[index - 1]
    return ""


def evidence_counts(store) -> dict:
    rows = store.con.execute(
        "SELECT evidence_scope, mapping_status, independent, COUNT(*) n FROM messages GROUP BY 1,2,3"
    ).fetchall()
    out = {
        "total": store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "independent": store.con.execute("SELECT COUNT(*) FROM messages WHERE independent=1").fetchone()[0],
        "eligible_global": 0,
        "eligible_project": 0,
        "historical": 0,
        "ambiguous": 0,
        "excluded": 0,
        "missing_native_independent": store.con.execute(
            "SELECT COUNT(*) FROM messages WHERE independent=1 AND IFNULL(native_id,'')=''"
        ).fetchone()[0],
        "verified": 0,
        "unmapped": 0,
        "not_applicable": 0,
        "mapping_ambiguous": 0,
    }
    for row in rows:
        scope = row["evidence_scope"] or ""
        status = row["mapping_status"] or ""
        n = row["n"]
        if scope == "global":
            out["eligible_global"] += n
        elif scope == "project":
            out["eligible_project"] += n
            out["eligible_global"] += n
        elif scope == "historical":
            out["historical"] += n
        elif scope == "ambiguous":
            out["ambiguous"] += n
        elif scope == "excluded":
            out["excluded"] += n
        if status == "verified":
            out["verified"] += n
        elif status == "unmapped":
            out["unmapped"] += n
        elif status == "not_applicable":
            out["not_applicable"] += n
        elif status == "ambiguous":
            out["mapping_ambiguous"] += n
    # historical chồng với eligible: tin independent thiếu native_id vẫn học được nếu provenance đủ.
    out["historical"] = out["missing_native_independent"]
    return out
