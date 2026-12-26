"""Thống kê funnel học và discovery nhẹ. Không xuất transcript."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from personal_harness.extract import parse_jsonl, patterns_in, utterance_kind
from personal_harness.learn import _file_date, _iter_lines
from personal_harness.paths import harness_home
from personal_harness.redact import redact
from personal_harness.scan import is_secret

_TOKEN = re.compile(r"[A-Za-zÀ-ỹ0-9_]{3,}")
_STOP = {
    "the", "and", "cho", "cua", "của", "không", "khong", "một", "mot", "này", "nay",
    "với", "voi", "các", "cac", "được", "duoc", "trong", "như", "nhu", "khi", "thì",
}
_BOILERPLATE = (
    "inform user",
    "task result",
    "follow up",
    "follow actions",
    "explicitly say",
    "briefly inform",
    "system reminder",
    "tool result",
)


def funnel_counts(store) -> dict:
    con = store.con
    raw = con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    independent = con.execute("SELECT COUNT(*) FROM messages WHERE independent=1").fetchone()[0]
    eligible = con.execute(
        "SELECT COUNT(*) FROM messages WHERE independent=1 AND IFNULL(evidence_scope,'') IN ('global','project')"
    ).fetchone()[0]
    hits = con.execute("SELECT COUNT(*) FROM hits").fetchone()[0]
    hits_indep = con.execute(
        """
        SELECT COUNT(*) FROM hits
        JOIN messages ON messages.source_path=hits.source_path
         AND messages.session_id=hits.session_id
         AND messages.text_hash=hits.text_hash
        WHERE messages.independent=1
        """
    ).fetchone()[0]
    reasons = {
        row["evidence_reason"] or "": row["n"]
        for row in con.execute("SELECT evidence_reason, COUNT(*) n FROM messages GROUP BY 1")
    }
    scopes = {
        row["evidence_scope"] or "": row["n"]
        for row in con.execute("SELECT evidence_scope, COUNT(*) n FROM messages GROUP BY 1")
    }
    by_agent = [
        dict(row)
        for row in con.execute(
            """
            SELECT agent, COUNT(*) raw,
                   SUM(CASE WHEN independent=1 THEN 1 ELSE 0 END) independent,
                   SUM(CASE WHEN independent=1 AND IFNULL(evidence_scope,'') IN ('global','project') THEN 1 ELSE 0 END) eligible
            FROM messages GROUP BY agent ORDER BY agent
            """
        )
    ]
    today = date.today()
    last7 = (today - timedelta(days=6)).isoformat()
    last30 = (today - timedelta(days=29)).isoformat()
    return {
        "raw": raw,
        "independent": independent,
        "eligible": eligible,
        "hits": hits,
        "hits_independent": hits_indep,
        "excluded_mirror": reasons.get("mirror_or_format_duplicate", 0),
        "excluded_subagent": reasons.get("subagent_instruction", 0),
        "ambiguous": scopes.get("ambiguous", 0),
        "unmapped_independent": reasons.get("independent_unmapped", 0)
        + reasons.get("independent_unmapped_missing_native_id", 0),
        "reasons": reasons,
        "scopes": scopes,
        "by_agent": by_agent,
        "seen_7d": con.execute("SELECT COUNT(*) FROM messages WHERE seen>=?", (last7,)).fetchone()[0],
        "seen_30d": con.execute("SELECT COUNT(*) FROM messages WHERE seen>=?", (last30,)).fetchone()[0],
        "ingested_known": con.execute("SELECT COUNT(*) FROM messages WHERE IFNULL(ingested_at,'')!=''").fetchone()[0],
        "ingested_unknown": con.execute("SELECT COUNT(*) FROM messages WHERE IFNULL(ingested_at,'')=''").fetchone()[0],
    }


def write_learning_report(store) -> Path:
    from personal_harness.observe import classify_hits
    from personal_harness.render import collect

    funnel = funnel_counts(store)
    lessons = collect(store)["lessons"]
    classes = classify_hits(store)
    lines = [
        "# Learning effectiveness",
        "",
        "Không chứa transcript thô hay secret.",
        "",
        "## Funnel",
        "",
        f"- Raw messages: {funnel['raw']}",
        f"- Independent: {funnel['independent']}",
        f"- Eligible evidence: {funnel['eligible']}",
        f"- Regex hits: {funnel['hits']}",
        f"- Independent regex hits: {funnel['hits_independent']}",
        f"- Mirror/format duplicate: {funnel['excluded_mirror']}",
        f"- Subagent excluded: {funnel['excluded_subagent']}",
        f"- Ambiguous mapping: {funnel['ambiguous']}",
        f"- Unmapped independent (vẫn global eligible nếu independent): {funnel['unmapped_independent']}",
        f"- ingested_at đã biết: {funnel['ingested_known']}",
        f"- ingested_at chưa có (lịch sử): {funnel['ingested_unknown']}",
        f"- seen 7 ngày: {funnel['seen_7d']} (đơn vị ngày, không phải giờ ingest)",
        f"- seen 30 ngày: {funnel['seen_30d']}",
        "",
        "## Theo nguồn",
        "",
        "| Source | Raw | Independent | Eligible |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in funnel["by_agent"]:
        lines.append(f"| {row['agent']} | {row['raw']} | {row['independent']} | {row['eligible']} |")
    raw_hits = {
        row["pattern"]: row["n"]
        for row in store.con.execute("SELECT pattern, COUNT(*) n FROM hits GROUP BY pattern")
    }
    lines += [
        "",
        "## Candidate",
        "",
        "| ID | Status | Raw | Sessions | Days | Repos | Independent | Blocking |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    from personal_harness.extract import PATTERNS

    by_id = {item["id"]: item for item in lessons}
    for pattern in PATTERNS:
        item = by_id.get(pattern.id)
        raw_n = raw_hits.get(pattern.id, 0)
        if not item:
            status = "no_eligible" if raw_n else "no_match"
            blocking = "raw hit nhưng không đủ evidence độc lập/scope" if raw_n else "regex 0 hit"
            lines.append(f"| {pattern.id} | {status} | {raw_n} | 0 | 0 | 0 | 0 | {blocking} |")
            continue
        if item["status"] == "insufficient":
            blocking = f"sessions={item['sessions']} < 2"
        elif item["status"] == "conflicting":
            blocking = "xung đột cặp LP-NGAN/LP-KHONG-NGAN"
        elif item["status"] == "pending_review":
            blocking = "đủ session, chờ review; không tự promote"
        else:
            blocking = item["status"]
        lines.append(
            f"| {item['id']} | {item['status']} | {raw_n} | {item['sessions']} | "
            f"{item['days']} | {item['repos']} | {item['independent_evidence_count']} | {blocking} |"
        )
    lines += [
        "",
        f"Classification counts: {json.dumps(classes.get('counts') or {}, ensure_ascii=False)}",
        "",
        "Ngưỡng review: sessions >= 2. Không tự promote. Không hạ threshold.",
        "Hit join: mirror loại theo independent=0; scope loại khi evidence_scope không thuộc global/project.",
        "",
    ]
    path = harness_home() / "reports" / "learning-effectiveness.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def discover_preferences(store, limit_files: int = 300) -> dict:
    """N-gram trên user message đã parse. Không ghi raw phrase nhạy cảm."""
    rows = store.con.execute(
        """
        SELECT DISTINCT source_path FROM messages
        WHERE independent=1 AND IFNULL(evidence_scope,'') IN ('global','project')
        ORDER BY seen DESC
        """
    ).fetchall()
    grams: dict[str, dict] = {}
    files_read = 0
    for row in rows:
        if files_read >= limit_files:
            break
        path = Path(row["source_path"])
        if not path.exists() or is_secret(path) or path.name.lower().endswith(".zst"):
            continue
        files_read += 1
        try:
            messages = parse_jsonl(_iter_lines(path), str(path), _file_date(path.stat().st_mtime))
        except Exception:
            continue
        for message in messages:
            text = redact(message.get("text") or "")
            if utterance_kind(text) in {"copied_prompt", "quoted_text", "example", "code_block", "question"}:
                continue
            folded = text.lower()
            if any(needle in folded for needle in _BOILERPLATE):
                continue
            letters = [ch for ch in text if ch.isalpha()]
            if letters and sum(1 for ch in letters if "a" <= ch.lower() <= "z") / len(letters) > 0.85 and len(text) > 80:
                continue
            if patterns_in(text):
                continue
            tokens = [tok.lower() for tok in _TOKEN.findall(text) if tok.lower() not in _STOP]
            seen_local = set()
            for n in (3, 4):
                for i in range(0, max(0, len(tokens) - n + 1)):
                    gram = " ".join(tokens[i : i + n])
                    if gram in seen_local or "@" in gram or "http" in gram:
                        continue
                    if any(part in gram for part in ("users ", "downloads", "workspace", ":\\", ":/")):
                        continue
                    seen_local.add(gram)
                    item = grams.setdefault(gram, {"sessions": set(), "days": set(), "n": 0})
                    item["sessions"].add(message["session_id"])
                    item["days"].add(message["seen"])
                    item["n"] += 1
    ranked = []
    for gram, item in grams.items():
        if len(item["sessions"]) < 3 or len(item["days"]) < 2:
            continue
        ranked.append(
            {
                "gram": gram,
                "sessions": len(item["sessions"]),
                "days": len(item["days"]),
                "hits": item["n"],
            }
        )
    ranked.sort(key=lambda item: (-item["sessions"], -item["days"], -item["hits"], item["gram"]))
    ranked = ranked[:30]
    path = harness_home() / "reports" / "preference-discovery.md"
    lines = [
        "# Preference discovery",
        "",
        "Chỉ đề xuất review. Không tạo rule. Đã bỏ câu khớp regex hiện có.",
        "N-gram lặp lại thường là chủ đề task, chưa phải preference đã xác nhận.",
        "Discovery không chạy trong tick. Chỉ lệnh discover-prefs.",
        f"Files đọc: {files_read} (mẫu, không phải toàn bộ transcript).",
        "",
        "| N-gram | Sessions | Days | Hits |",
        "| --- | ---: | ---: | ---: |",
    ]
    for item in ranked:
        lines.append(f"| {item['gram']} | {item['sessions']} | {item['days']} | {item['hits']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"files_read": files_read, "candidates": len(ranked), "path": str(path)}
