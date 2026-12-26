"""Ghi nhận sửa thử trong inbox và phân loại candidate đã có. Không đọc lại toàn bộ log."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from personal_harness.paths import harness_home

FALSE_NEEDLES = (
    "viết lại commit",
    "làm lại kịch bản",
    "postman",
    "retained source order",
    "personal_harness",
    "quy tắc cá nhân đã được xác nhận",
)


def _observations_path() -> Path:
    return harness_home() / "data" / "observations.jsonl"


def _accepted_path() -> Path:
    return harness_home() / "data" / "accepted.json"


def observe_inbox() -> int:
    inbox = harness_home() / "data" / "inbox"
    if not inbox.exists():
        return 0
    dest = _observations_path()
    seen = set()
    if dest.exists():
        for line in dest.read_text(encoding="utf-8").splitlines():
            if line.strip():
                seen.add(json.loads(line)["digest"])
    new = []
    for path in sorted(inbox.glob("*.jsonl")):
        for raw in path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            item = json.loads(raw)
            if item.get("role") != "user":
                continue
            content = item.get("content")
            text = content if isinstance(content, str) else ""
            text = text.strip()
            if not text:
                continue
            digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
            if digest in seen:
                continue
            kind = "correction" if text.lower().startswith("sửa lại") else "message"
            new.append(
                {
                    "digest": digest,
                    "kind": kind,
                    "source": str(path),
                    "text": text[:500],
                    "status": "candidate" if kind == "correction" else "ignored",
                }
            )
            seen.add(digest)
    if not new:
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("a", encoding="utf-8") as handle:
        for item in new:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    return len(new)


def accepted_lines() -> list[str]:
    path = _accepted_path()
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [str(line) for line in data.get("lines") or [] if str(line).strip()][:5]


def _load_overrides() -> dict:
    path = harness_home() / "overrides.json"
    if not path.exists():
        return {"promote": [], "reject": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("promote", [])
    data.setdefault("reject", [])
    return data


def decide(text: str) -> str:
    """Chốt hoặc bỏ một câu, hoặc một mã LP-..., bằng tiếng Việt."""
    raw = text.strip()
    low = raw.lower()
    mode = ""
    body = ""
    for prefix, chosen in (
        ("chấp nhận", "accept"),
        ("chốt", "accept"),
        ("từ chối", "reject"),
        ("bỏ", "reject"),
    ):
        if low.startswith(prefix):
            mode = chosen
            body = raw[len(prefix) :].strip(" :")
            break
    if not mode or not body:
        return "Dùng 'chấp nhận <câu hoặc LP-...>' hoặc 'bỏ <câu hoặc LP-...>'."
    if re.fullmatch(r"LP-[A-Z0-9-]+", body):
        data = _load_overrides()
        target = "promote" if mode == "accept" else "reject"
        other = "reject" if target == "promote" else "promote"
        if body not in data[target]:
            data[target].append(body)
        data[other] = [item for item in data[other] if item != body]
        (harness_home() / "overrides.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return f"{'Chấp nhận' if mode == 'accept' else 'Bỏ'} {body}. Sync lần sau mới đưa vào rule đã sinh."
    path = _accepted_path()
    current = []
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8")).get("lines") or []
    if mode == "accept":
        if body not in current:
            current.append(body)
        current = current[:5]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"lines": current}, ensure_ascii=False, indent=2), encoding="utf-8")
        return "Đã chấp nhận một câu. Lần mở CLI sau sẽ thấy trong quy tắc cá nhân."
    current = [item for item in current if item != body]
    path.write_text(json.dumps({"lines": current}, ensure_ascii=False, indent=2), encoding="utf-8")
    return "Đã bỏ câu đó khỏi quy tắc cá nhân."


def _class_pattern(pattern: str, excerpts: list[str]) -> tuple[str, str]:
    if pattern == "LP-PRODUCTION":
        return "insufficient", "cụm mơ hồ, không tách được một quyết định"
    false_hits = 0
    long_hits = 0
    for excerpt in excerpts:
        low = excerpt.lower()
        if any(needle in low for needle in FALSE_NEEDLES):
            false_hits += 1
        if len(excerpt) > 400 and excerpt.count("\n") >= 3:
            long_hits += 1
    if excerpts and false_hits * 2 >= len(excerpts):
        return "false_positive", "trùng yêu cầu task, transcript dán vào, hoặc chữ do harness sinh"
    if excerpts and long_hits * 2 >= len(excerpts):
        return "insufficient", "đoạn dài giống yêu cầu gốc, không phải một lời sửa"
    return "insufficient", "chỉ trùng từ khóa, chưa có lời xác nhận"


def classify_hits(store) -> dict:
    from personal_harness.extract import PATTERNS
    from personal_harness.render import CONFLICT_PAIRS, _overrides, decide_status, pattern_stats

    rows = store.con.execute("SELECT pattern, excerpt FROM hits").fetchall()
    grouped: dict[str, list[str]] = {}
    for row in rows:
        grouped.setdefault(row["pattern"], []).append(row["excerpt"] or "")
    stats = {row["pattern"]: row for row in pattern_stats(store.con)}
    rejected, forced = _overrides()
    by_id = {pattern.id: pattern for pattern in PATTERNS}
    labels = {}
    reasons = {}
    for pattern_id, excerpts in grouped.items():
        excerpt_label, excerpt_reason = _class_pattern(pattern_id, excerpts)
        pattern = by_id.get(pattern_id)
        stat = stats.get(pattern_id)
        if excerpt_label == "false_positive":
            labels[pattern_id] = excerpt_label
            reasons[pattern_id] = excerpt_reason
            continue
        if not pattern or not stat:
            labels[pattern_id] = "insufficient"
            reasons[pattern_id] = "không còn evidence độc lập đủ điều kiện học"
            continue
        status = decide_status(stat, pattern, rejected, forced)
        labels[pattern_id] = status
        if status == "insufficient":
            reasons[pattern_id] = f"sessions={stat['sessions']} < 2"
        elif status == "pending_review":
            reasons[pattern_id] = "đủ session độc lập, chờ review; không tự promote"
        else:
            reasons[pattern_id] = status
    for left, right in CONFLICT_PAIRS:
        if labels.get(left) not in {None, "promoted", "rejected"} and labels.get(right) not in {None, "promoted", "rejected"}:
            left_row = stats.get(left)
            right_row = stats.get(right)
            left_sessions = (left_row["sessions"] if left_row else 0) or 0
            right_sessions = (right_row["sessions"] if right_row else 0) or 0
            if left_sessions >= 2 and right_sessions >= 2:
                labels[left] = "conflicting"
                labels[right] = "conflicting"
                reasons[left] = f"xung đột với {right}"
                reasons[right] = f"xung đột với {left}"
    counts: dict[str, int] = {}
    dest = harness_home() / "memory" / "classification.jsonl"
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for pattern_id in sorted(grouped):
        label = labels[pattern_id]
        counts[label] = counts.get(label, 0) + 1
        lines.append(
            json.dumps(
                {
                    "pattern": pattern_id,
                    "label": label,
                    "reason": reasons[pattern_id],
                    "evidence": len(grouped[pattern_id]),
                },
                ensure_ascii=False,
            )
        )
    dest.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return {"patterns": len(grouped), "counts": counts}
