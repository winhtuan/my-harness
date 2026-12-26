"""Discovery preference ngoài regex LP/RP. Không gọi LLM, không tự promote."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from personal_harness.extract import normalize_vi, parse_jsonl, patterns_in, text_hash, utterance_kind
from personal_harness.identity import _rewrite_user
from personal_harness.learn import _file_date, _iter_lines
from personal_harness.paths import harness_home
from personal_harness.redact import redact
from personal_harness.scan import is_secret

EXTRACTOR_VERSION = "disc-4"
READY_SESSIONS = 3
READY_DAYS = 2
EMERGING_SESSIONS = 2
JACCARD_MIN = 0.55

_TOKEN = re.compile(r"[A-Za-zÀ-ỹ0-9_]{2,}")
_SENT = re.compile(r"[\n\r]+|(?<=[\.\!\?;:])\s+")
_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|/)[^\s\"']+")
_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_URL = re.compile(r"https?://\S+")
_NUM = re.compile(r"\b\d{3,}\b")
_NEG = re.compile(
    r"\b(không|khong|đừng|dung|chưa|chua|chớ|never|don't|dont|do not|không được|khong duoc)\b",
    re.I,
)
_IMP = re.compile(
    r"(?:^|[^\w])("
    r"hãy|đừng|không|chớ|luôn luôn|từ giờ|từ nay|mặc định|"
    r"tôi muốn|tôi cần|ưu tiên|tránh|"
    r"please|always|never|prefer|don't|do not|avoid"
    r")(?:$|[^\w])",
    re.I,
)
_ONESHOT = re.compile(r"(?:^|[^\w])(lần này|file này|ở đây|this time|this file)(?:$|[^\w])", re.I)
_ACTS = (
    ("read_source", re.compile(r"(đọc|xem|kiểm tra).{0,12}(source|code|implementation)", re.I)),
    ("root_cause", re.compile(r"(nguyên nhân|root cause)", re.I)),
    ("implement", re.compile(r"(?:^|[^\w])(sửa|implement|fix)(?:$|[^\w])", re.I)),
    ("test", re.compile(r"(?:^|[^\w])(test|pytest|unittest|kiểm thử)(?:$|[^\w])", re.I)),
    ("review", re.compile(r"(?:^|[^\w])(review|diff)(?:$|[^\w])", re.I)),
)
_TASKISH = re.compile(
    r"(^|\n)\s*(#\s*)?(task|role|phase|part [a-z]|acceptance|mục tiêu)\b",
    re.I,
)
_PASTE = re.compile(
    r"(đây là (báo cáo|kết quả)|day la (bao cao|ket qua)|grok trả về|chatgpt|"
    r"báo cáo gần nhất|theo báo cáo)",
    re.I,
)
_SELF = re.compile(
    r"(personal-harness|personal_harness|ph_e2e_|quy tắc cá nhân đã được xác nhận|"
    r"discovered-habits|disc-[0-9a-f]{8})",
    re.I,
)
_AGENT_BOILER = re.compile(
    r"(do not edit the plan|do not create them again|available mcp tools|"
    r"browser automation to work around|do not reiterate or summarize|"
    r"if the available mcp|unless the user explicitly asks)",
    re.I,
)
_QUESTION_CLAUSE = re.compile(
    r"\?|^(sao|tại sao|tai sao)\b|(không|hả|à|chưa)$|có thể .{0,40} không$",
    re.I,
)
_STOP = {
    "the", "and", "for", "with", "this", "that", "from", "your", "you", "are",
    "cho", "của", "cua", "một", "mot", "này", "nay", "với", "voi", "các", "cac",
    "được", "duoc", "trong", "như", "nhu", "khi", "thì", "thi", "và", "va",
    "là", "la", "có", "co", "tôi", "toi", "bạn", "ban", "hãy", "hay", "làm", "lam",
    "giúp", "giup", "nhé", "nhe", "ạ", "đi", "di", "rồi", "roi", "vậy", "vay",
    "luôn", "luon",
}
_GENERIC = {
    "làm ơn", "giúp tôi", "cảm ơn", "ok bạn", "được rồi", "tiếp tục",
    "hello", "thanks", "thank you", "please help",
}
_VARIANT = {
    "khong": "không",
    "ko": "không",
    "dung": "đừng",
    "check": "kiểm",
    "repo": "repository",
    "config": "cauhinh",
    "db": "database",
}
_CORRECTION = re.compile(
    r"(không phải|khong phai|sai rồi|sai roi|tôi bảo|toi bao|tôi đã nói|toi da noi|"
    r"sao lại|sao lai|đừng tự|dung tu|không cần hỏi|khong can hoi|làm lại|lam lai)",
    re.I,
)
_CATEGORY = (
    ("testing", re.compile(r"test|pytest|unittest|kiểm thử|kiem thu", re.I)),
    ("git", re.compile(r"commit|push|rebase|force", re.I)),
    ("dependency", re.compile(r"dependency|package|thư viện|thu vien|stdlib", re.I)),
    ("diff", re.compile(r"diff|refactor|đổi tên|doi ten|cấu trúc|cau truc", re.I)),
    ("debug", re.compile(r"nguyên nhân|root cause|debug|log", re.I)),
    ("language", re.compile(r"tiếng việt|tieng viet|english|pathlib", re.I)),
    ("confirm", re.compile(r"hỏi lại|hoi lai|xác nhận|xac nhan|confirm", re.I)),
    ("style", re.compile(r"indent|space|format|composition|inheritance", re.I)),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def normalize_clause(text: str) -> str:
    raw = nfc(text).strip()
    raw = _PATH.sub(" <PATH> ", raw)
    raw = _UUID.sub(" <UUID> ", raw)
    raw = _URL.sub(" <URL> ", raw)
    raw = _NUM.sub(" <NUM> ", raw)
    raw = re.sub(r"[\"'`]+", " ", raw)
    raw = re.sub(r"\s+", " ", raw).strip(" .,;:!-")
    return raw


def tokens_of(text: str) -> list[str]:
    out = []
    for tok in _TOKEN.findall(normalize_clause(text)):
        low = tok.lower()
        out.append(_VARIANT.get(low, low))
    return out


def content_tokens(text: str) -> set[str]:
    return {tok for tok in tokens_of(text) if tok not in _STOP and tok not in {"path", "uuid", "url", "num"}}


def char_ngrams(text: str, n: int = 3) -> set[str]:
    raw = "".join(ch for ch in normalize_clause(text).lower() if ch.isalnum() or ch.isspace())
    raw = " ".join(raw.split())
    if len(raw) < n:
        return {raw} if raw else set()
    return {raw[i : i + n] for i in range(len(raw) - n + 1)}


def polarity_of(text: str) -> str:
    return "neg" if _NEG.search(nfc(text)) else "pos"


def habit_class(phrase: str, rows: list[dict] | None = None) -> str:
    folded = phrase.lower()
    repos = {row.get("project") for row in (rows or []) if row.get("project")}
    if preference_like(phrase) and _CORRECTION.search(phrase):
        return "behavioral_preference"
    if any(word in folded for word in ("ngắn", "tiếng việt", "commit", "hỏi lại", "xác nhận")):
        return "communication_preference"
    if any(word in folded for word in ("đọc source", "đọc code", "test", "commit", "dependency")):
        return "workflow_preference"
    if any(word in folded for word in ("sql server", "volta", "port", "env")):
        return "environment_constraint"
    if any(word in folded for word in ("logout", "gradient", "giao diện", "ui", "nút")):
        return "repeated_task"
    if len(repos) == 1 and not preference_like(phrase):
        return "project_convention"
    if preference_like(phrase):
        return "behavioral_preference"
    if _ONESHOT.search(phrase) or "luôn" in folded:
        return "repeated_task"
    return "ambiguous"


def preference_like(phrase: str) -> bool:
    folded = phrase.lower()
    if _QUESTION_CLAUSE.search(phrase):
        return False
    if _ONESHOT.search(phrase) and "luôn luôn" not in folded and "every time" not in folded:
        return False
    standing = re.search(
        r"(?:^|[^\w])(hãy|đừng|always|never|every time|luôn luôn|từ giờ|từ nay|mặc định|don't|do not)(?:$|[^\w])",
        phrase,
        re.I,
    )
    return bool(standing or _CORRECTION.search(phrase))


def distinctive_token(tok: str) -> bool:
    # Token định danh hoặc từ rất dài mới được coi là hiếm; tránh gộp vì động từ tiếng Việt phổ biến.
    if "_" in tok:
        return True
    if tok.isascii() and len(tok) >= 6:
        return True
    return len(tok) >= 10


def jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def category_of(text: str) -> str:
    for name, rx in _CATEGORY:
        if rx.search(text):
            return name
    return "other"


def extract_user_span(text: str) -> str:
    """Tách yêu cầu user ở đầu/cuối nếu giữa là báo cáo dán."""
    raw = nfc(text).strip()
    if not _PASTE.search(raw) or len(raw) < 400:
        return raw
    parts = [part.strip() for part in re.split(r"\n{2,}", raw) if part.strip()]
    if len(parts) < 2:
        return raw
    kept = []
    if len(parts[0]) <= 280 and not _TASKISH.search(parts[0]):
        kept.append(parts[0])
    if len(parts[-1]) <= 280 and parts[-1] not in kept and not _TASKISH.search(parts[-1]):
        kept.append(parts[-1])
    return "\n".join(kept) if kept else raw


def contaminated(text: str) -> str:
    raw = nfc(text).strip()
    kind = utterance_kind(raw)
    if kind in {"copied_prompt", "quoted_text", "example", "code_block", "one_time_instruction"}:
        return kind
    if _SELF.search(raw):
        return "self_generated"
    if _TASKISH.search(raw) and (len(raw) > 500 or raw.count("\n") >= 8):
        return "task_template"
    if raw.count("\n- ") >= 8 or raw.count("\n* ") >= 8:
        return "checklist"
    if len(raw) > 1200 and raw.count("\n") >= 12:
        return "pasted_document"
    return ""


def clauses_of(text: str) -> list[str]:
    span = extract_user_span(text)
    reason = contaminated(span)
    if reason:
        return []
    out = []
    for part in _SENT.split(span):
        clause = normalize_clause(part)
        if len(clause) < 12 or len(clause) > 180:
            continue
        folded = clause.lower()
        if folded in _GENERIC or any(folded.startswith(item) for item in _GENERIC):
            continue
        starts = folded.split(" ", 1)[0]
        verbish = starts in {
            "dùng", "dung", "viết", "viet", "chạy", "chay", "đọc", "doc", "giữ", "giu",
            "tránh", "tranh", "ưu", "uu", "hỏi", "hoi", "xóa", "xoa", "đổi", "doi",
            "use", "keep", "prefer", "avoid", "never", "always", "write", "run",
        }
        if (
            not _IMP.search(clause)
            and not _CORRECTION.search(clause)
            and not verbish
            and utterance_kind(clause)
            not in {
                "explicit_long_term_preference",
                "correction",
                "technical_requirement",
                "negation",
            }
        ):
            continue
        if len(content_tokens(clause)) < 2:
            continue
        if _QUESTION_CLAUSE.search(clause) or _AGENT_BOILER.search(clause):
            continue
        if folded in {"đọc và làm theo nhé", "làm hết luôn đi", "sao lại vậy dc", "có thay đổi 1 chút"}:
            continue
        if folded.startswith("doc ") or folded.startswith("đây là code"):
            continue
        out.append(clause)
    # Một message nhiều mệnh đề vẫn giữ từng mệnh đề riêng.
    uniq = []
    seen = set()
    for clause in out:
        key = clause.lower()
        if key in seen:
            continue
        seen.add(key)
        uniq.append(clause)
    return uniq[:8]


def clause_key(clause: str) -> str:
    toks = sorted(content_tokens(clause))
    return polarity_of(clause) + "|" + " ".join(toks)


def candidate_id(key: str) -> str:
    return "DISC-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def _message_rows(store, only_ids: set[str] | None = None):
    sql = """
        SELECT id, source_path, session_id, agent, project, seen, text_hash,
               independent, evidence_scope, mapping_status, ingested_at, is_correction,
               IFNULL(record_index, 0) AS record_index
        FROM messages
        WHERE independent=1 AND IFNULL(evidence_scope,'') IN ('global','project')
    """
    rows = store.con.execute(sql).fetchall()
    if only_ids is None:
        return rows
    return [row for row in rows if row["id"] in only_ids]


def _load_texts(rows) -> dict[str, str]:
    by_source: dict[str, list] = defaultdict(list)
    for row in rows:
        by_source[row["source_path"]].append(row)
    found = {}
    for source, items in by_source.items():
        path = Path(source)
        if not path.exists():
            rewritten = Path(_rewrite_user(source))
            if rewritten.exists():
                path = rewritten
        if not path.exists() or is_secret(path):
            continue
        try:
            parsed = parse_jsonl(_iter_lines(path), source, _file_date(path.stat().st_mtime))
        except Exception:
            continue
        wanted: dict[tuple[str, str], list[str]] = defaultdict(list)
        for item in items:
            wanted[(item["session_id"], item["text_hash"])].append(item["id"])
        for message in parsed:
            key = (message["session_id"], text_hash(message["text"]))
            for mid in wanted.get(key, []):
                found[mid] = message["text"]
    return found


def _existing_texts(store) -> list[tuple[str, str]]:
    from personal_harness.extract import PATTERNS
    from personal_harness.render import REVIEW_PATTERNS

    items = [(pattern.id, pattern.rule + " " + pattern.regex) for pattern in PATTERNS]
    items += [(rule_id, regex + " " + rule) for rule_id, regex, rule in REVIEW_PATTERNS]
    prefs = harness_home() / "memory" / "preferences.jsonl"
    if prefs.exists():
        for line in prefs.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            items.append((row.get("id") or "", row.get("rule") or ""))
    return items


def novelty_of(phrase: str, existing: list[tuple[str, str]], rejected: set[str]) -> tuple[str, str]:
    hits = patterns_in(phrase)
    if hits:
        return "supporting_existing", hits[0].id
    folded = phrase.lower()
    if "commit" in folded and ("việt" in folded or "viet" in folded):
        return "supporting_existing", "UR-COMMIT-VI"
    toks = content_tokens(phrase)
    best = ("novel", "")
    best_score = 0.0
    for ident, text in existing:
        score = jaccard(toks, content_tokens(text))
        if score > best_score:
            best_score = score
            if ident in rejected or ident.startswith("LP-") or ident.startswith("RP-") or ident.startswith("UR-"):
                label = "rejected_similar" if ident in rejected else "similar_existing"
            else:
                label = "similar_existing"
            best = (label, ident)
    if best_score >= 0.72:
        return best
    if best_score >= 0.5:
        return "supporting_existing", best[1]
    return "novel", ""


def _cluster(obs_rows: list[dict]) -> list[dict]:
    buckets: dict[str, list[dict]] = defaultdict(list)
    for row in obs_rows:
        buckets[row["clause_key"]].append(row)
    keys = list(buckets)
    parent = {key: key for key in keys}

    def find(key: str) -> str:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    index: dict[str, list[str]] = defaultdict(list)
    token_map = {key: content_tokens(key.split("|", 1)[-1]) for key in keys}
    freq: dict[str, int] = defaultdict(int)
    for key in keys:
        for tok in token_map[key]:
            freq[tok] += 1
        rare = sorted(token_map[key], key=len, reverse=True)[:4]
        for tok in rare:
            index[tok].append(key)
    seen_pair = set()
    for key in keys:
        candidates = set()
        for tok in token_map[key]:
            if len(index[tok]) > 40:
                continue
            candidates.update(index[tok])
        for other in candidates:
            if other <= key:
                continue
            pair = (key, other)
            if pair in seen_pair:
                continue
            seen_pair.add(pair)
            if key.split("|", 1)[0] != other.split("|", 1)[0]:
                continue
            score = jaccard(token_map[key], token_map[other])
            shared_rare = {
                tok
                for tok in (token_map[key] & token_map[other])
                if distinctive_token(tok) and freq[tok] <= 8
            }
            gram = jaccard(char_ngrams(key), char_ngrams(other))
            if score >= JACCARD_MIN or (shared_rare and score >= 0.15) or (gram >= 0.72 and score >= 0.25):
                a, b = find(key), find(other)
                if a != b:
                    parent[b] = a
    groups: dict[str, list[str]] = defaultdict(list)
    for key in keys:
        groups[find(key)].append(key)
    clusters = []
    for root, members in groups.items():
        rows = []
        for member in members:
            rows.extend(buckets[member])
        clusters.append({"key": root, "members": members, "rows": rows})
    return clusters


def _score(sessions: int, days: int, repos: int, corrections: int, opposing: int, novelty: str) -> float:
    score = sessions * 2.0 + days * 1.0 + repos * 0.5 + corrections * 1.5
    score -= opposing * 2.0
    if novelty in {"similar_existing", "potential_duplicate"}:
        score -= 1.5
    if novelty == "rejected_similar":
        score -= 4.0
    return round(score, 2)


def _status(sessions: int, days: int, score: float, decision: str, novelty: str) -> str:
    if decision in {"approved", "rejected", "deferred"}:
        return decision
    if sessions < EMERGING_SESSIONS:
        return "insufficient"
    if sessions >= READY_SESSIONS and days >= READY_DAYS and score >= 8 and novelty != "supporting_existing":
        return "ready_for_review"
    return "emerging"


def _scope(rows: list[dict]) -> tuple[str, str]:
    repos = {row["project"] for row in rows if row.get("project")}
    verified = [row for row in rows if row.get("project")]
    if len(repos) == 1 and len(verified) >= max(2, len(rows) // 2):
        return "project", next(iter(repos))
    if len(repos) >= 2:
        return "global", ""
    return "uncertain", next(iter(repos), "")


def _representative(rows: list[dict]) -> str:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row["excerpt"]] += 1
    return sorted(counts, key=lambda item: (-counts[item], len(item), item))[0]


def _proposed_rule(phrase: str) -> str:
    text = phrase.strip()
    if not text.endswith("."):
        text += "."
    if polarity_of(text) == "neg":
        return "Khi làm việc, " + text[0].lower() + text[1:]
    return "Khi làm việc, hãy làm theo yêu cầu lặp lại: " + text


def write_reports(store) -> None:
    rows = [dict(row) for row in store.con.execute("SELECT * FROM discovery_candidates ORDER BY score DESC, id")]
    habits = [
        "# Discovered habits",
        "",
        "Không chứa transcript thô hay secret. Score không phải xác suất.",
        "",
        "| ID | Phrase | Sessions | Days | Repos | Score | Status | Novelty |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    proposals = ["# Rule proposals", "", "Không tự approve.", ""]
    conflicts = ["# Preference conflicts", ""]
    ready = 0
    for row in rows:
        habits.append(
            f"| {row['id']} | {row['phrase']} | {row['sessions']} | {row['days']} | {row['repos']} | "
            f"{row['score']} | {row['status']} | {row['novelty']} |"
        )
        if row["status"] == "ready_for_review":
            ready += 1
            proposals += [
                f"## {row['id']}",
                f"- Category: {row['category']}",
                f"- Scope: {row['scope']}" + (f" / {row['repository_id']}" if row["repository_id"] else ""),
                f"- Status: {row['status']}",
                f"- Rule: {row['rule']}",
                f"- Sessions: {row['sessions']}; days: {row['days']}; repos: {row['repos']}; corrections: {row['corrections']}",
                f"- Score: {row['score']} (sessions/days/repos/corrections, không phải xác suất)",
                f"- Novelty: {row['novelty']} {row['similarity']}",
                f"- Approve: `python -m personal_harness decide {row['id']} approve`",
                f"- Reject: `python -m personal_harness decide {row['id']} reject`",
                f"- Defer: `python -m personal_harness decide {row['id']} defer`",
                "",
            ]
        if row["novelty"] in {"potential_conflict", "rejected_similar"} or row["opposing"]:
            conflicts.append(f"- {row['id']}: {row['phrase']} novelty={row['novelty']} opposing={row['opposing']}")
    if ready == 0:
        proposals.append("Chưa có proposal đủ evidence.")
    sequences = json.loads(store.meta_get("discovery_sequences") or "[]")
    drift = json.loads(store.meta_get("discovery_drift") or "[]")
    habits += ["", "## Sequence quan sát được", ""]
    if not sequences:
        habits.append("Chưa đủ thứ tự message để kết luận sequence, hoặc chưa có chuỗi lặp.")
    for item in sequences[:12]:
        habits.append(f"- {item['seq']}: sessions={item['sessions']} days={item['days']}")
    habits += ["", "## Giới hạn", "", "- Lexical similarity, không hiểu paraphrase không chồng token.", "- Không gọi LLM.", ""]
    conflicts += ["", "## Preference drift", ""]
    if not drift:
        conflicts.append("Không thấy drift đủ evidence theo `seen`.")
    for item in drift[:12]:
        conflicts.append(
            f"- {item['id']}: {item['phrase']} last30={item['recent']} older={item['older']} ({item['kind']})"
        )
    if len(conflicts) == 2:
        conflicts.append("Không có conflict discovery.")
    reports = harness_home() / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "discovered-habits.md").write_text("\n".join(habits) + "\n", encoding="utf-8")
    (reports / "rule-proposals.md").write_text("\n".join(proposals) + "\n", encoding="utf-8")
    (reports / "preference-conflicts.md").write_text("\n".join(conflicts) + "\n", encoding="utf-8")


def mine_sequences(store) -> list[dict]:
    rows = [
        dict(row)
        for row in store.con.execute(
            "SELECT session_id, seen, record_index, excerpt FROM discovery_obs ORDER BY session_id, record_index, message_id"
        )
    ]
    if not rows:
        return []
    if all(int(row.get("record_index") or 0) == 0 for row in rows):
        return []
    by_session: dict[str, set[str]] = defaultdict(set)
    days_of: dict[str, set[str]] = defaultdict(set)
    current = None
    acts: list[str] = []
    seen_day = ""
    for row in rows:
        sid = row["session_id"]
        if current is None:
            current = sid
        if sid != current:
            _take_seq(current, acts, seen_day, by_session, days_of)
            current = sid
            acts = []
        seen_day = row["seen"] or seen_day
        for name, rx in _ACTS:
            if rx.search(row["excerpt"] or "") and (not acts or acts[-1] != name):
                acts.append(name)
    if current is not None:
        _take_seq(current, acts, seen_day, by_session, days_of)
    out = []
    for seq, sessions in by_session.items():
        if len(sessions) < 3:
            continue
        out.append({"seq": seq, "sessions": len(sessions), "days": len(days_of[seq])})
    out.sort(key=lambda item: (-item["sessions"], item["seq"]))
    return out[:20]


def _take_seq(session_id: str, acts: list[str], day: str, by_session: dict, days_of: dict) -> None:
    if len(acts) < 2:
        return
    seq = " → ".join(acts[:4])
    by_session[seq].add(session_id)
    if day:
        days_of[seq].add(day)


def detect_drift(store) -> list[dict]:
    from datetime import date, timedelta

    today = date.today()
    cut = (today - timedelta(days=30)).isoformat()
    found = []
    for row in store.con.execute("SELECT id, phrase FROM discovery_candidates WHERE sessions>=2"):
        obs = store.con.execute(
            "SELECT seen, session_id FROM discovery_obs WHERE candidate_id=?",
            (row["id"],),
        ).fetchall()
        recent = {item["session_id"] for item in obs if (item["seen"] or "") >= cut}
        older = {item["session_id"] for item in obs if (item["seen"] or "") and item["seen"] < cut}
        if len(older) >= 3 and len(recent) == 0:
            found.append({"id": row["id"], "phrase": row["phrase"], "recent": 0, "older": len(older), "kind": "im_lang_gan_day"})
        elif len(recent) >= 3 and len(older) == 0:
            found.append({"id": row["id"], "phrase": row["phrase"], "recent": len(recent), "older": 0, "kind": "moi_xuat_hien"})
        elif len(older) >= 3 and len(recent) >= 3 and abs(len(recent) - len(older)) >= 3:
            found.append(
                {
                    "id": row["id"],
                    "phrase": row["phrase"],
                    "recent": len(recent),
                    "older": len(older),
                    "kind": "tan_suat_doi",
                }
            )
    return found[:30]


def rebuild_candidates(store) -> dict:
    obs = [dict(row) for row in store.con.execute("SELECT * FROM discovery_obs")]
    decisions = {
        row["candidate_id"]: dict(row)
        for row in store.con.execute("SELECT * FROM discovery_decisions")
    }
    rejected = {cid for cid, item in decisions.items() if item["decision"] == "rejected"}
    existing = _existing_texts(store)
    clusters = _cluster(obs)
    reps = [_representative(cluster["rows"]) for cluster in clusters]
    now = _now()
    store.con.execute("DELETE FROM discovery_candidates")
    store.con.execute("UPDATE discovery_obs SET candidate_id=''")
    kept = 0
    for index, cluster in enumerate(clusters):
        rows = cluster["rows"]
        sessions = {row["session_id"] for row in rows}
        days = {row["seen"] for row in rows if row["seen"]}
        repos = {row["project"] for row in rows if row["project"]}
        sources = {row["agent"] for row in rows}
        messages = {row["message_id"] for row in rows}
        corrections = sum(1 for row in rows if row["kind"] == "correction")
        phrase = reps[index]
        novelty, similar = novelty_of(phrase, existing, rejected)
        opposing = 0
        phrase_toks = content_tokens(phrase)
        phrase_pol = polarity_of(phrase)
        for other_index, other_phrase in enumerate(reps):
            if other_index == index:
                continue
            if polarity_of(other_phrase) != phrase_pol and jaccard(phrase_toks, content_tokens(other_phrase)) >= 0.45:
                opposing += 1
        if opposing and novelty == "novel":
            novelty = "potential_conflict"
        score = _score(len(sessions), len(days), len(repos), corrections, opposing, novelty)
        cid = candidate_id(cluster["key"])
        decision = (decisions.get(cid) or {}).get("decision") or ""
        status = _status(len(sessions), len(days), score, decision, novelty)
        scope, repo = _scope(rows)
        if status == "ready_for_review" and not preference_like(phrase):
            status = "emerging"
        if status == "ready_for_review" and scope == "uncertain":
            status = "emerging"
        if status == "ready_for_review" and (opposing or novelty == "rejected_similar"):
            status = "emerging"
        klass = habit_class(phrase, rows)
        if status == "ready_for_review" and klass in {
            "repeated_task",
            "business_requirement",
            "temporary_workaround",
            "environment_constraint",
            "project_convention",
        }:
            status = "emerging"
        rule = (decisions.get(cid) or {}).get("rule") or _proposed_rule(phrase)
        if decision == "approved":
            rule = decisions[cid]["rule"] or rule
            scope = decisions[cid]["scope"] or scope
            repo = decisions[cid]["repository_id"] or repo
        store.con.execute(
            """
            INSERT INTO discovery_candidates(
              id, category, phrase, rule, scope, repository_id, first_seen, last_seen,
              sessions, days, repos, sources, independent, corrections, opposing, score,
              status, novelty, similarity, extractor_version, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                cid,
                category_of(phrase),
                phrase[:180],
                rule[:400],
                scope,
                repo,
                min(days) if days else "",
                max(days) if days else "",
                len(sessions),
                len(days),
                len(repos),
                len(sources),
                len(messages),
                corrections,
                opposing,
                score,
                status,
                novelty,
                similar,
                EXTRACTOR_VERSION,
                now,
            ),
        )
        for row in rows:
            store.con.execute(
                "UPDATE discovery_obs SET candidate_id=? WHERE message_id=? AND clause_key=?",
                (cid, row["message_id"], row["clause_key"]),
            )
        store.con.execute("UPDATE discovery_candidates SET habit_class=? WHERE id=?", (klass, cid))
        kept += 1
    store.meta_set("discovery_version", EXTRACTOR_VERSION)
    store.meta_set("discovery_at", now)
    store.meta_set("discovery_sequences", json.dumps(mine_sequences(store), ensure_ascii=False))
    store.meta_set("discovery_drift", json.dumps(detect_drift(store), ensure_ascii=False))
    store.commit()
    write_reports(store)
    return {"candidates": kept, "obs": len(obs)}


def ingest_rows(store, rows, texts: dict[str, str]) -> int:
    added = 0
    now = _now()
    for row in rows:
        text = texts.get(row["id"] if isinstance(row, dict) else row["id"])
        if not text:
            continue
        safe = redact(text)
        if "[REDACTED]" in safe and len(safe) < 8:
            _mark_processed(store, row["id"], 0, "unsafe")
            continue
        produced = 0
        for clause in clauses_of(safe):
            key = clause_key(clause)
            kind = "correction" if row["is_correction"] or _CORRECTION.search(clause) else utterance_kind(clause)
            fingerprint = hashlib.sha1(f"{row['session_id']}|{key}".encode("utf-8")).hexdigest()[:16]
            obs_id = hashlib.sha1(f"{row['id']}|{key}".encode("utf-8")).hexdigest()[:20]
            store.con.execute(
                """
                INSERT OR REPLACE INTO discovery_obs(
                  message_id, clause_key, polarity, session_id, seen, project, agent, excerpt, kind, source_path,
                  record_index, observation_id, sanitized_clause, normalized_clause, fingerprint, extractor_version,
                  eligibility_reason, redaction_status, scope, content_type, provenance, created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    row["id"],
                    key,
                    polarity_of(clause),
                    row["session_id"],
                    row["seen"] or "",
                    row["project"] or "",
                    row["agent"] or "",
                    clause[:180],
                    kind,
                    row["source_path"],
                    int(row["record_index"] or 0),
                    obs_id,
                    clause[:180],
                    key,
                    fingerprint,
                    EXTRACTOR_VERSION,
                    row["evidence_scope"] or "",
                    "redacted" if safe != text else "clean",
                    row["evidence_scope"] or "",
                    kind,
                    row["source_path"],
                    now,
                ),
            )
            added += 1
            produced += 1
        _mark_processed(store, row["id"], produced, "extracted" if produced else "no_clause")
    store.commit()
    return added


def _mark_processed(store, message_id: str, obs_count: int, reason: str) -> None:
    store.con.execute(
        """
        INSERT INTO discovery_processed(message_id, extractor_version, obs_count, reason, processed_at)
        VALUES(?,?,?,?,?)
        ON CONFLICT(message_id) DO UPDATE SET
          extractor_version=excluded.extractor_version,
          obs_count=excluded.obs_count,
          reason=excluded.reason,
          processed_at=excluded.processed_at
        """,
        (message_id, EXTRACTOR_VERSION, obs_count, reason, _now()),
    )


def _seed_processed(store) -> None:
    now = _now()
    store.con.execute(
        """
        INSERT OR IGNORE INTO discovery_processed(message_id, extractor_version, obs_count, reason, processed_at)
        SELECT message_id, ?, COUNT(*), 'obs', ?
        FROM discovery_obs
        GROUP BY message_id
        """,
        (EXTRACTOR_VERSION, now),
    )
    store.commit()


def backfill_observations(store, dry_run: bool = False, retry_missing: bool = False) -> dict:
    _seed_processed(store)
    known = {row[0] for row in store.con.execute("SELECT DISTINCT message_id FROM discovery_obs")}
    processed = {
        row["message_id"]: row["reason"]
        for row in store.con.execute(
            "SELECT message_id, reason FROM discovery_processed WHERE extractor_version=?",
            (EXTRACTOR_VERSION,),
        )
    }
    rows = []
    for row in _message_rows(store):
        reason = processed.get(row["id"])
        if reason is None:
            rows.append(row)
        elif retry_missing and reason == "unrecoverable":
            rows.append(row)
    texts = _load_texts(rows)
    clauses = 0
    for text in texts.values():
        clauses += len(clauses_of(text))
    summary = {
        "pending_messages": len(rows),
        "recovered_texts": len(texts),
        "clauses": clauses,
        "already_stored": len(known),
        "processed": len(processed),
    }
    if dry_run:
        summary["dry_run"] = True
        return summary
    summary["added_obs"] = ingest_rows(store, rows, texts)
    for row in rows:
        if row["id"] not in texts:
            _mark_processed(store, row["id"], 0, "unrecoverable")
    store.commit()
    return summary


def coverage_report(store) -> dict:
    _seed_processed(store)
    eligible = store.con.execute(
        """
        SELECT COUNT(*) FROM messages
        WHERE independent=1 AND IFNULL(evidence_scope,'') IN ('global','project')
        """
    ).fetchone()[0]
    reasons = {
        row["reason"]: row["n"]
        for row in store.con.execute(
            "SELECT reason, COUNT(*) n FROM discovery_processed GROUP BY reason"
        )
    }
    obs = store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
    obs_msgs = store.con.execute("SELECT COUNT(DISTINCT message_id) FROM discovery_obs").fetchone()[0]
    return {
        "eligible": eligible,
        "durable_observations": obs,
        "messages_with_observations": obs_msgs,
        "extracted": reasons.get("extracted", 0) + reasons.get("obs", 0),
        "no_clause": reasons.get("no_clause", 0),
        "unrecoverable": reasons.get("unrecoverable", 0),
        "unsafe": reasons.get("unsafe", 0),
        "processed": sum(reasons.values()),
    }


def run_discovery(store, full: bool = False, dry_run: bool = False) -> dict:
    version = store.meta_get("discovery_version")
    last = store.meta_get("discovery_at")
    if dry_run:
        return backfill_observations(store, dry_run=True)
    if not full and version == EXTRACTOR_VERSION and last:
        filled = backfill_observations(store)
        obs_n = store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
        last_n = int(store.meta_get("discovery_obs_count") or 0)
        if not filled.get("added_obs") and obs_n == last_n:
            return {
                "skipped": True,
                "reason": "no_new_messages",
                "candidates": store.con.execute("SELECT COUNT(*) FROM discovery_candidates").fetchone()[0],
            }
        summary = rebuild_candidates(store)
        summary.update(filled)
        summary["full"] = False
        store.meta_set("discovery_obs_count", str(obs_n))
        store.meta_set("discovery_last", json.dumps(summary, ensure_ascii=False))
        return summary
    # Full rebuild giữ observation đã lưu; chỉ đọc lại transcript cho message chưa xử lý hoặc mất nguồn cũ.
    filled = backfill_observations(store, retry_missing=True)
    if version != EXTRACTOR_VERSION:
        # Extractor mới: đọc lại message còn nguồn, giữ obs cũ nếu nguồn đã mất.
        rows = _message_rows(store)
        texts = _load_texts(rows)
        refresh = [row for row in rows if row["id"] in texts]
        filled["added_obs"] = ingest_rows(store, refresh, texts)
        filled["kept_without_source"] = len(rows) - len(refresh)
    summary = rebuild_candidates(store)
    summary.update(filled)
    summary["full"] = True
    store.meta_set("discovery_obs_count", str(store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]))
    store.meta_set("discovery_last", json.dumps(summary, ensure_ascii=False))
    return summary


def maybe_discover(store, inserted: int = 0) -> dict:
    if inserted <= 0 and store.meta_get("discovery_version") == EXTRACTOR_VERSION:
        return {"skipped": True, "reason": "no_change"}
    if store.meta_get("discovery_version") != EXTRACTOR_VERSION:
        return run_discovery(store, full=True)
    return run_discovery(store, full=False)


def list_candidates(store, status: str = "", repo: str = "") -> list[dict]:
    sql = "SELECT * FROM discovery_candidates WHERE 1=1"
    args: list = []
    if status:
        sql += " AND status=?"
        args.append(status)
    if repo:
        sql += " AND repository_id=?"
        args.append(repo)
    sql += " ORDER BY score DESC, id"
    return [dict(row) for row in store.con.execute(sql, args)]


def show_candidate(store, cid: str) -> dict | None:
    row = store.con.execute("SELECT * FROM discovery_candidates WHERE id=?", (cid,)).fetchone()
    if not row:
        return None
    evidence = [
        dict(item)
        for item in store.con.execute(
            "SELECT message_id, session_id, seen, project, agent, excerpt FROM discovery_obs WHERE candidate_id=? LIMIT 12",
            (cid,),
        )
    ]
    data = dict(row)
    data["evidence"] = evidence
    data["decision"] = store.con.execute(
        "SELECT * FROM discovery_decisions WHERE candidate_id=?", (cid,)
    ).fetchone()
    data["score_explain"] = (
        f"sessions={row['sessions']}*2 + days={row['days']} + repos={row['repos']}*0.5 "
        f"+ corrections={row['corrections']}*1.5 - opposing={row['opposing']}*2; "
        "score không phải xác suất"
    )
    return data


def decide_discovery(store, cid: str, action: str, rule: str = "", scope: str = "", repo: str = "", reason: str = "") -> str:
    row = store.con.execute("SELECT * FROM discovery_candidates WHERE id=?", (cid,)).fetchone()
    if not row:
        return f"không thấy {cid}"
    action = action.lower()
    if action == "scope":
        final_scope = (rule or scope or "").strip() or row["scope"]
        final_repo = repo
        if final_scope.startswith("project"):
            parts = final_scope.split()
            final_scope = "project"
            final_repo = repo or (parts[1] if len(parts) > 1 else row["repository_id"] or "")
        store.con.execute(
            "UPDATE discovery_candidates SET scope=?, repository_id=? WHERE id=?",
            (final_scope, final_repo, cid),
        )
        store.commit()
        write_reports(store)
        return f"{cid} scope={final_scope} repo={final_repo}"
    if action == "merge":
        other = (rule or "").strip()
        if not other:
            return "Cần ID candidate đích: decide DISC-aaa merge DISC-bbb"
        store.con.execute(
            """
            INSERT INTO discovery_decisions(candidate_id, decision, decided_at, rule, scope, repository_id, original_rule, reason)
            VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(candidate_id) DO UPDATE SET
              decision=excluded.decision, decided_at=excluded.decided_at, reason=excluded.reason
            """,
            (cid, "rejected", _now(), row["rule"], row["scope"], row["repository_id"], row["rule"], f"merged_into:{other}"),
        )
        store.con.execute("UPDATE discovery_candidates SET status='rejected' WHERE id=?", (cid,))
        store.commit()
        write_reports(store)
        return f"{cid} merged into {other}"
    if action not in {"approve", "reject", "defer", "edit"}:
        return "Dùng approve|reject|defer|edit|scope|merge"
    final_rule = rule.strip() or row["rule"]
    final_scope = scope or row["scope"] or "uncertain"
    final_repo = repo or row["repository_id"] or ""
    store.con.execute(
        """
        INSERT INTO discovery_decisions(candidate_id, decision, decided_at, rule, scope, repository_id, original_rule, reason)
        VALUES (?,?,?,?,?,?,?,?)
        ON CONFLICT(candidate_id) DO UPDATE SET
          decision=excluded.decision, decided_at=excluded.decided_at, rule=excluded.rule,
          scope=excluded.scope, repository_id=excluded.repository_id, reason=excluded.reason
        """,
        (cid, "approved" if action in {"approve", "edit"} else ("rejected" if action == "reject" else "deferred"), _now(), final_rule, final_scope, final_repo, row["rule"], reason),
    )
    status = "approved" if action in {"approve", "edit"} else ("rejected" if action == "reject" else "deferred")
    store.con.execute(
        "UPDATE discovery_candidates SET status=?, rule=?, scope=?, repository_id=? WHERE id=?",
        (status, final_rule, final_scope, final_repo, cid),
    )
    store.commit()
    if status == "approved":
        _write_pref(cid, final_rule, final_scope, final_repo)
    write_reports(store)
    return f"{cid} -> {status}"


def _write_pref(cid: str, rule: str, scope: str, repo: str) -> None:
    path = harness_home() / "memory" / "preferences.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    rows = [item for item in rows if item.get("id") != cid]
    rows.append(
        {
            "id": cid,
            "status": "promoted",
            "scope": "personal" if scope != "project" else "project",
            "repository_id": repo if scope == "project" else "",
            "rule": rule,
            "source_type": "discovery",
        }
    )
    path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in rows), encoding="utf-8")


def approved_project_rules(project: str) -> list[str]:
    path = harness_home() / "memory" / "preferences.jsonl"
    if not path.exists() or not project:
        return []
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        item = json.loads(raw)
        if item.get("status") == "promoted" and item.get("scope") == "project" and item.get("repository_id") == project:
            lines.append(f"- {item['rule']}")
    return lines


def inspect_observations(store, candidate_id: str = "", limit: int = 20) -> list[dict]:
    sql = """
        SELECT observation_id, message_id, session_id, project, excerpt, polarity, kind, seen, candidate_id
        FROM discovery_obs
    """
    args: list = []
    if candidate_id:
        sql += " WHERE candidate_id=?"
        args.append(candidate_id)
    sql += " ORDER BY seen DESC LIMIT ?"
    args.append(limit)
    return [dict(row) for row in store.con.execute(sql, args)]


def purge_observations(store, confirm: bool = False) -> str:
    if not confirm:
        return "Cần --yes để xóa observation. Không tự purge."
    store.con.execute("DELETE FROM discovery_obs")
    store.con.execute("DELETE FROM discovery_candidates")
    store.con.execute("DELETE FROM discovery_processed")
    store.commit()
    return "đã purge observation và candidate; decision vẫn giữ"


def _similar_candidates(store, row: dict, limit: int = 3) -> list[dict]:
    toks = content_tokens(row.get("phrase") or "")
    found = []
    for other in store.con.execute("SELECT id, phrase, status FROM discovery_candidates WHERE id!=?", (row["id"],)):
        score = jaccard(toks, content_tokens(other["phrase"] or ""))
        if score >= 0.4:
            found.append({"id": other["id"], "phrase": other["phrase"], "status": other["status"], "jaccard": round(score, 3)})
    found.sort(key=lambda item: (-item["jaccard"], item["id"]))
    return found[:limit]


def write_review_pack(store, status: str = "", repo: str = "", fragmented: bool = False, limit: int = 50) -> Path:
    rows = list_candidates(store, status=status, repo=repo)
    if fragmented:
        counts = {
            row["candidate_id"]: row["n"]
            for row in store.con.execute(
                "SELECT candidate_id, COUNT(*) n FROM discovery_obs GROUP BY candidate_id"
            )
        }
        rows = [row for row in rows if counts.get(row["id"], 0) <= 1]
    rows = rows[:limit]
    prefs = []
    pref_path = harness_home() / "memory" / "preferences.jsonl"
    if pref_path.exists():
        for line in pref_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                prefs.append({"id": item.get("id"), "rule": item.get("rule"), "scope": item.get("scope")})
    pack = {
        "generated_at": _now(),
        "note": "Excerpt đã làm sạch. Không phải transcript thô. Không tự approve.",
        "approved_rules": prefs,
        "candidates": [],
    }
    for row in rows:
        evidence = inspect_observations(store, row["id"], limit=6)
        pack["candidates"].append(
            {
                "id": row["id"],
                "phrase": row["phrase"],
                "rule": row["rule"],
                "status": row["status"],
                "habit_class": row["habit_class"] if "habit_class" in row.keys() else "",
                "scope": row["scope"],
                "repository_id": row["repository_id"],
                "sessions": row["sessions"],
                "days": row["days"],
                "repos": row["repos"],
                "corrections": row["corrections"],
                "opposing": row["opposing"],
                "novelty": row["novelty"],
                "similarity": row["similarity"],
                "score": row["score"],
                "similar_candidates": _similar_candidates(store, row),
                "classification_uncertainty": row["habit_class"] if "habit_class" in row.keys() else "",
                "evidence": [
                    {
                        "observation_id": item.get("observation_id"),
                        "session_id": item.get("session_id"),
                        "seen": item.get("seen"),
                        "project": item.get("project"),
                        "excerpt": item.get("excerpt"),
                    }
                    for item in evidence
                ],
            }
        )
    folder = harness_home() / "data" / "review-packs"
    folder.mkdir(parents=True, exist_ok=True)
    tag = status or ("fragmented" if fragmented else "all")
    path = folder / f"review-pack-{tag}-{_now().replace(':', '')}.json"
    path.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def import_proposals(store, path: Path, dry_run: bool = False) -> dict:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("proposals") or []
    if not isinstance(items, list):
        raise ValueError("file proposal phải là list hoặc {proposals: [...]}")
    known_c = {row[0] for row in store.con.execute("SELECT id FROM discovery_candidates")}
    known_e = {row[0] for row in store.con.execute("SELECT observation_id FROM discovery_obs WHERE IFNULL(observation_id,'')!=''")}
    known_e |= {row[0] for row in store.con.execute("SELECT message_id FROM discovery_obs")}
    accepted = []
    rejected = []
    for item in items:
        if not isinstance(item, dict):
            rejected.append({"error": "không phải object"})
            continue
        if str(item.get("status") or "").lower() in {"approved", "promoted"}:
            rejected.append({"error": "không nhận status approved", "item": item.get("proposal_id")})
            continue
        cids = item.get("source_candidate_ids") or []
        eids = item.get("evidence_ids") or []
        if any(cid not in known_c for cid in cids):
            rejected.append({"error": "candidate không tồn tại", "ids": cids})
            continue
        if eids and any(eid not in known_e for eid in eids):
            rejected.append({"error": "evidence không tồn tại", "ids": eids})
            continue
        scope = item.get("scope") or "uncertain"
        if scope not in {"global", "project", "personal", "uncertain"}:
            rejected.append({"error": "scope không hợp lệ", "scope": scope})
            continue
        rule = str(item.get("proposed_rule") or "").strip()
        if not rule or len(rule) > 400:
            rejected.append({"error": "rule trống hoặc quá dài"})
            continue
        pid = item.get("proposal_id") or ("SEM-" + hashlib.sha1(rule.encode("utf-8")).hexdigest()[:10])
        accepted.append(
            {
                "proposal_id": pid,
                "source_candidate_ids": cids,
                "evidence_ids": eids,
                "category": item.get("category") or "",
                "scope": scope,
                "repository_id": item.get("repository_id") or "",
                "proposed_rule": rule,
                "reason": item.get("reason") or "",
            }
        )
    if dry_run:
        return {"dry_run": True, "accepted": len(accepted), "rejected": rejected}
    now = _now()
    for item in accepted:
        store.con.execute(
            """
            INSERT INTO semantic_proposals(
              proposal_id, source_candidate_ids, evidence_ids, category, scope, repository_id,
              proposed_rule, reason, status, provenance, imported_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(proposal_id) DO UPDATE SET
              proposed_rule=excluded.proposed_rule, reason=excluded.reason, imported_at=excluded.imported_at
            """,
            (
                item["proposal_id"],
                json.dumps(item["source_candidate_ids"], ensure_ascii=False),
                json.dumps(item["evidence_ids"], ensure_ascii=False),
                item["category"],
                item["scope"],
                item["repository_id"],
                item["proposed_rule"],
                item["reason"],
                "pending_review",
                "semantic_review",
                now,
            ),
        )
    store.commit()
    return {"accepted": len(accepted), "rejected": rejected, "status": "pending_review"}
