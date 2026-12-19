import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from personal_harness.extract import CONFLICT_PAIRS, PATTERNS
from personal_harness.paths import harness_home

EXPLICIT = (
    {
        "id": "UR-NGAN",
        "rule": "Trả lời ngắn, đi thẳng việc, không mở đầu xã giao.",
        "when": "Mọi câu trả lời cho người dùng.",
    },
    {
        "id": "UR-DIFF",
        "rule": "Diff tối thiểu. Không refactor hoặc đổi hành vi ngoài yêu cầu.",
        "when": "Mọi sửa code.",
    },
    {
        "id": "UR-DEP",
        "rule": "Không thêm dependency nếu thư viện chuẩn hoặc code sẵn có làm được.",
        "when": "Khi định thêm package.",
    },
    {
        "id": "UR-COMMENT-VI",
        "rule": "Chú thích trong code viết bằng tiếng Việt, chỉ chỗ người đọc không tự thấy.",
        "when": "Khi cần chú thích.",
    },
    {
        "id": "UR-COMMIT-VI",
        "rule": "Chỉ commit khi được yêu cầu. Message tiếng Việt, một ý, có prefix loại thay đổi.",
        "when": "Khi người dùng yêu cầu commit.",
    },
    {
        "id": "UR-UI",
        "rule": "Sửa giao diện web thì phải kiểm tra luồng trên trình duyệt trước khi báo xong.",
        "when": "Thay đổi UI, route, state hoặc dữ liệu render.",
    },
    {
        "id": "UR-SCOPE-READ",
        "rule": "Đã chỉ file thì đọc file đó trước, không đào cả repo.",
        "when": "Yêu cầu gắn với một file.",
    },
)

# Cụm từ lấy từ nhận xét thật, không phải danh sách suy đoán.
REVIEW_PATTERNS = (
    (
        "RP-CONG-TY",
        r"theo công ty|từng công ty",
        "Cài đặt nghiệp vụ theo từng công ty, lưu trong DB. File config chỉ là giá trị khởi tạo, không phải giá trị cứng dùng chung.",
    ),
    (
        "RP-CONVENTION",
        r"convension|snake_case|convention",
        "Nhìn code ngay quanh chỗ sửa và theo convention đang có, gồm kiểu đặt tên.",
    ),
    (
        "RP-DOC-ISSUE",
        r"thông tin ghi trong issue",
        "Đọc phần đã ghi trong issue trước khi tự chọn cách làm.",
    ),
    (
        "RP-GPS-FULL",
        r"tốn tài nguyên|quét tất cả|vẽ full|tính lại",
        "Không quét, tính hoặc vẽ lại toàn bộ GPS trên mỗi lần gọi nếu chỉ phần thay đổi là đủ. Nếu chưa làm được, nói rõ điểm khó.",
    ),
)

PATTERN_BY_ID = {item.id: item for item in PATTERNS}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rows(con, sql: str, args=()):
    return con.execute(sql, args).fetchall()


def pattern_stats(con):
    # Gộp câu giống hệt (bản sao Cursor/Grok) thành một lần.
    return _rows(
        con,
        """
        SELECT pattern, COUNT(*) occurrences, SUM(later) corrections,
               COUNT(DISTINCT session_id) sessions,
               MIN(first_seen) first_seen, MAX(last_seen) last_seen
        FROM (
          SELECT pattern, text_hash, MAX(is_correction) later,
                 MIN(session_id) session_id,
                 MIN(NULLIF(seen, '')) first_seen, MAX(NULLIF(seen, '')) last_seen
          FROM hits
          GROUP BY pattern, text_hash
        )
        GROUP BY pattern
        ORDER BY corrections DESC, occurrences DESC
        """,
    )


def decide_status(stat, pattern, rejected: set[str], forced: set[str]) -> str:
    if pattern.id in rejected:
        return "rejected"
    if pattern.id in forced:
        return "promoted"
    # Cụm từ trong log chưa đủ để thành quy tắc: nó nằm cả trong đề bài lẫn lời sửa.
    # Chỉ promote khi có tên trong overrides.json.
    if pattern.ambiguous:
        return "candidate"
    return "candidate"


def confidence_of(stat, pattern, status: str) -> str:
    if pattern.ambiguous or status == "candidate":
        return "low" if (stat["sessions"] or 0) < 2 else "medium"
    corrections = stat["corrections"] or 0
    if corrections >= 3 and stat["sessions"] >= 3:
        return "high"
    if status == "promoted":
        return "medium"
    return "low"


def _version(store, lesson_id: str, rule: str) -> int:
    prev = store.meta_get(f"rule:{lesson_id}")
    current = int(store.meta_get(f"ver:{lesson_id}") or "0")
    if not prev:
        version = 1
    elif prev != rule:
        version = current + 1
    else:
        version = current or 1
    if prev != rule or not current:
        store.meta_set(f"rule:{lesson_id}", rule)
        store.meta_set(f"ver:{lesson_id}", str(version))
    return version


def _overrides() -> tuple[set[str], set[str]]:
    path = harness_home() / "overrides.json"
    if not path.exists():
        return set(), set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return set(data.get("reject", [])), set(data.get("promote", []))


def _message_facts(con) -> dict:
    unique = con.execute(
        "SELECT COUNT(*) c FROM (SELECT DISTINCT session_id, text_hash FROM messages)"
    ).fetchone()["c"]
    distinct_texts = con.execute("SELECT COUNT(DISTINCT text_hash) c FROM messages").fetchone()["c"]
    corrections = con.execute(
        """
        SELECT COUNT(*) c FROM (
          SELECT session_id, text_hash, MAX(is_correction) flag
          FROM messages GROUP BY session_id, text_hash
        ) WHERE flag=1
        """
    ).fetchone()["c"]
    span = con.execute(
        "SELECT MIN(NULLIF(seen,'')) a, MAX(NULLIF(seen,'')) b FROM messages"
    ).fetchone()
    chars = [
        row[0]
        for row in con.execute(
            "SELECT MIN(chars) FROM messages GROUP BY session_id, text_hash"
        )
    ]
    chars.sort()

    def pct(percent: int) -> int:
        if not chars:
            return 0
        index = min(len(chars) - 1, int(percent / 100 * (len(chars) - 1)))
        return chars[index]

    agents = _rows(
        con,
        """
        SELECT agent, COUNT(DISTINCT session_id) sessions, COUNT(DISTINCT text_hash) texts,
               MIN(NULLIF(seen,'')) first_seen, MAX(NULLIF(seen,'')) last_seen
        FROM messages GROUP BY agent ORDER BY texts DESC
        """,
    )
    return {
        "unique": unique,
        "texts": distinct_texts,
        "corrections": corrections,
        "first": span["a"] or "",
        "last": span["b"] or "",
        "p50": pct(50),
        "p90": pct(90),
        "agents": agents,
    }


def _stale(last_seen: str) -> bool:
    if not last_seen:
        return False
    try:
        seen = date.fromisoformat(last_seen[:10])
    except ValueError:
        return False
    return (date.today() - seen).days > 180


def _lesson(store, pattern, stat, status: str) -> dict:
    rule = pattern.rule
    return {
        "id": pattern.id,
        "category": pattern.category,
        "scope": "personal",
        "source_type": "local-session",
        "source_author": "winhtuan",
        "status": status,
        "confidence": confidence_of(stat, pattern, status),
        "occurrences": stat["occurrences"],
        "corrections": stat["corrections"],
        "sessions": stat["sessions"],
        "first_seen": stat["first_seen"] or "",
        "last_seen": stat["last_seen"] or "",
        "version": _version(store, pattern.id, rule),
        "problem": pattern.problem,
        "root_cause": pattern.problem,
        "rule": rule,
        "rationale": "Đếm từ tin nhắn của người dùng. Bỏ tin liệt kê từ 5 mẫu trở lên vì đó là đề bài rà soát.",
        "when_to_apply": pattern.when,
        "exceptions": pattern.exceptions,
        "verification": "python -m personal_harness learn --source local && python -m personal_harness report",
        "stale": _stale(stat["last_seen"] or ""),
        "ambiguous": pattern.ambiguous,
    }


def _review_rules(con) -> list[dict]:
    import re

    comments = _rows(con, "SELECT * FROM review_comments")
    rules = []
    for rule_id, regex, rule in REVIEW_PATTERNS:
        items = [item for item in comments if re.search(regex, item["body"] or "", re.I)]
        if not items:
            continue
        prs = sorted({item["pr"] for item in items})
        # Hai PR khác nhau mới thành quy tắc. Nhiều câu trong một PR vẫn là candidate.
        status = "promoted" if len(prs) >= 2 else "candidate"
        rules.append(
            {
                "id": rule_id,
                "category": "code-review",
                "scope": "RailwayPatrol",
                "source_type": "github-review",
                "source_author": "lehuuthien2",
                "status": status,
                "confidence": "medium" if len(items) >= 3 else "low",
                "occurrences": len(items),
                "sessions": len(prs),
                "first_seen": min((item["created"] or "9999") for item in items),
                "last_seen": max((item["created"] or "") for item in items),
                "problem": f"{len(items)} nhận xét trên {len(prs)} PR.",
                "root_cause": "Lấy từ câu reviewer viết, không suy từ tên file.",
                "rule": rule,
                "rationale": "Một PR chưa đủ để thành quy tắc mọi việc. Vẫn đưa vào checklist nếu được nhắc từ hai lần.",
                "when_to_apply": "Trước khi mở PR RailwayPatrol đụng cùng vùng.",
                "exceptions": "Nhận xét outdated không chứng minh là đã sửa xong.",
                "verification": "Đối chiếu URL nhận xét.",
                "evidence": [
                    {
                        "pr": item["pr"],
                        "comment_url": item["url"],
                        "file": item["path"],
                        "commit": item["commit_id"],
                        "resolved": item["resolved"],
                        "outdated": item["outdated"],
                    }
                    for item in items[:8]
                ],
            }
        )
    return rules


def _decisions(con) -> list[dict]:
    rows = _rows(con, "SELECT * FROM prs ORDER BY number")
    out = []
    for row in rows:
        if not row["merged_at"]:
            continue
        out.append(
            {
                "id": f"TD-PR-{row['number']}",
                "category": "technical-decision",
                "scope": "RailwayPatrol",
                "source_type": "github-pr",
                "source_author": "winhtuan",
                "status": "candidate",
                "confidence": "medium",
                "occurrences": 1,
                "first_seen": (row["merged_at"] or "")[:10],
                "last_seen": (row["merged_at"] or "")[:10],
                "problem": row["title"],
                "root_cause": "Một PR đã merge là quyết định của việc đó, chưa phải quy tắc cho mọi việc.",
                "rule": f"PR #{row['number']} đã merge: {row['title']}",
                "rationale": "Giữ ở mức candidate để không biến quyết định cục bộ thành rule toàn cục.",
                "when_to_apply": f"Khi đụng cùng vùng việc với PR #{row['number']}.",
                "exceptions": "PR khác có thể chọn cách khác nếu reviewer chấp nhận.",
                "verification": row["url"],
                "evidence": [{"pr": row["number"], "comment_url": row["url"], "file": "", "commit": ""}],
            }
        )
    return out


def _dump(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row, ensure_ascii=False) for row in rows]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _coverage_md(store, facts: dict) -> str:
    discover = json.loads(store.meta_get("discover") or "{}")
    local = json.loads(store.meta_get("learn_local") or "{}")
    github = json.loads(store.meta_get("learn_github") or "{}")
    lines = [
        "# Độ phủ dữ liệu",
        "",
        "Số liệu lấy từ lần chạy gần nhất. File cache, venv, extension và profile trình duyệt không được tính.",
        "",
        "| Agent | Có thư mục | Hội thoại | SQLite | Skill | Dung lượng hội thoại | Phiên | Tin người dùng | Từ | Đến |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    agent_map = {row["agent"]: row for row in facts["agents"]}
    for agent, info in discover.items():
        if not info.get("present"):
            lines.append(f"| {agent} | không | 0 | 0 | 0 | 0 | 0 | 0 |  |  |")
            continue
        kinds = info.get("kinds", {})
        conv = kinds.get("conversation", 0)
        size = info.get("bytes", {}).get("conversation", 0)
        seen = agent_map.get(agent)
        sessions = seen["sessions"] if seen else 0
        texts = seen["texts"] if seen else 0
        first = seen["first_seen"] if seen else ""
        last = seen["last_seen"] if seen else ""
        lines.append(
            f"| {agent} | có | {conv} | {kinds.get('sqlite', 0)} | {kinds.get('skill', 0)} | {size} byte | {sessions} | {texts} | {first or ''} | {last or ''} |"
        )
    lines += [
        "",
        f"- Bản ghi tin (session + nội dung): {facts['unique']}. Câu khác nhau: {facts.get('texts', facts['unique'])}.",
        f"- Lượt đứng sau tin đầu tiên trong phiên: {facts['corrections']}. Đây không phải số lần chê agent.",
        f"- Khoảng ngày theo timestamp tin nhắn: {facts['first'] or 'không có'} → {facts['last'] or 'không có'}.",
        f"- Độ dài tin (p50/p90 ký tự): {facts['p50']} / {facts['p90']}.",
        f"- File hội thoại đọc ở lần local gần nhất: {local.get('parsed', 0)}, bỏ qua vì không đổi: {local.get('skipped', 0)}, lỗi đọc: {local.get('errors', 0)}.",
        f"- PR đã lấy: {github.get('prs', 'chưa chạy')}. Nhận xét reviewer đã lưu: {github.get('reviewer_comments', 'chưa chạy')}.",
        "",
        "## Không đọc được hoặc cố ý bỏ",
        "",
        "- File tên chứa credential, token, cookie, oauth, pem, key: không mở.",
        "- SQLite hội thoại Antigravity (`conversations/*.db`) là blob nhị phân. Không thêm thư viện giải mã.",
        "- `transcript_full` và thư mục `chunks` bị bỏ vì trùng `transcript.jsonl`.",
        "- Cache, venv, extension, trình duyệt, model weights không thuộc phạm vi.",
        "- Skill và AGENTS.md có sẵn được đếm, không biến thành sở thích của người dùng.",
        "- Bản sao transcript giữa Cursor và Grok được gộp bằng session id và hash nội dung khi tính tổng duy nhất. Cột từng agent vẫn đếm riêng.",
        "- Cùng một câu trong một phiên chỉ tính một lần.",
        "",
    ]
    return "\n".join(lines)


def _behavior_md(facts: dict, lessons: list[dict]) -> str:
    lines = [
        "# Phân tích hành vi",
        "",
        "Mỗi dòng là số câu người dùng có cụm từ đó, sau khi gộp câu giống hệt. Chưa tự nâng thành quy tắc vì cụm từ còn nằm trong đề bài, không chỉ trong lời chê. Muốn chốt thì thêm id vào `overrides.json` khóa `promote`.",
        "",
        f"Tin người dùng duy nhất: {facts['unique']}. Trong đó {facts['corrections']} là lượt sau của phiên.",
        f"Độ dài p50 {facts['p50']} ký tự, p90 {facts['p90']} ký tự.",
        "",
        "| Mã | Trạng thái | Lần | Phiên | Lượt sau | Tin cậy | Từ | Đến | Quy tắc |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for lesson in lessons:
        lines.append(
            f"| {lesson['id']} | {lesson['status']} | {lesson['occurrences']} | {lesson['sessions']} | {lesson['corrections']} | {lesson['confidence']} | {lesson['first_seen']} | {lesson['last_seen']} | {lesson['rule']} |"
        )
    if not lessons:
        lines.append("|  |  | 0 |  |  |  |  |  | Chưa có mẫu nào khớp. |")
    lines.append("")
    return "\n".join(lines)


def _github_md(con) -> str:
    prs = _rows(con, "SELECT * FROM prs ORDER BY number")
    comments = _rows(con, "SELECT * FROM review_comments ORDER BY pr, created")
    lines = [
        "# Review GitHub",
        "",
        "Tác giả PR: winhtuan. Người review được lọc: lehuuthien2. Resolved không có nghĩa là mọi đề xuất đã được làm.",
        "",
        "| PR | Trạng thái | Merge | Quyết định review | Tiêu đề |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in prs:
        lines.append(
            f"| [#{row['number']}]({row['url']}) | {row['state']} | {row['merged_at'] or ''} | {row['review_decision'] or ''} | {row['title']} |"
        )
    lines += ["", f"Số nhận xét đã lưu: {len(comments)}.", ""]
    for row in comments:
        lines += [
            f"## PR #{row['pr']} · {row['kind']} · {row['path'] or 'không gắn file'}",
            "",
            f"- URL: {row['url']}",
            f"- Ngày: {row['created']} · resolved={row['resolved']} · outdated={row['outdated']} · commit={row['commit_id'] or 'không có'}",
            f"- Nhóm từ khóa: {row['tags']}",
            "",
            row["body"],
            "",
        ]
    if not comments:
        lines.append("Không có nhận xét nào của lehuuthien2 trong các PR đã lấy.")
    return "\n".join(lines)


def _mistakes_md(lessons: list[dict], review_rules: list[dict]) -> str:
    ranked = sorted(lessons, key=lambda item: (item["corrections"], item["occurrences"]), reverse=True)
    lines = [
        "# Lỗi lặp",
        "",
        "Xếp theo số lượt nhắc sau khi đã có tin đầu tiên, rồi đến tổng số lần.",
        "",
        "| Hạng | Mã | Lượt sau | Lần | Tác động đã thấy | Cách tránh |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    rank = 0
    for lesson in ranked:
        if lesson["ambiguous"]:
            continue
        if lesson["corrections"] < 1 and lesson["status"] != "promoted":
            continue
        rank += 1
        lines.append(
            f"| {rank} | {lesson['id']} | {lesson['corrections']} | {lesson['occurrences']} | {lesson['problem']} | {lesson['rule']} |"
        )
    lines += ["", "## Nhóm review lặp theo PR", ""]
    repeated = [item for item in review_rules if item["status"] == "promoted"]
    if not repeated:
        lines.append("Chưa có nhóm từ khóa nào của reviewer xuất hiện ở hai PR khác nhau.")
    for item in repeated:
        lines.append(f"- {item['id']}: {item['occurrences']} nhận xét, {item['sessions']} PR. {item['rule']}")
    lines.append("")
    return "\n".join(lines)


def _profile_md(facts: dict, lessons: list[dict]) -> str:
    promoted = [item for item in lessons if item["status"] == "promoted"]
    lines = [
        "# Hồ sơ người phát triển",
        "",
        "Hồ sơ này chỉ gồm quy tắc đã đủ ngưỡng hoặc đã được cấu hình. Phần còn lại nằm ở candidate.",
        "",
        f"Độ dài tin nhắn p50/p90: {facts['p50']}/{facts['p90']} ký tự.",
        "",
        "## Quy tắc đã cấu hình",
        "",
    ]
    for item in EXPLICIT:
        lines.append(f"- {item['id']}: {item['rule']}")
    lines += ["", "## Suy ra từ log và đã đủ ngưỡng", ""]
    if not promoted:
        lines.append("Chưa có mẫu nào đủ ngưỡng promote.")
    for item in promoted:
        lines.append(
            f"- {item['id']} ({item['confidence']}, {item['occurrences']} lần / {item['sessions']} phiên, {item['corrections']} lượt sau): {item['rule']}"
        )
    lines += [
        "",
        "Chưa gắn nhãn điểm mạnh tính cách. Tiêu chuẩn ở trên là những điều được nhắc hoặc được cấu hình.",
        "",
    ]
    return "\n".join(lines)


def _split_rules_md(title: str, lessons: list[dict], categories: set[str]) -> str:
    picked = [item for item in lessons if item["category"] in categories]
    lines = [f"# {title}", ""]
    if not picked:
        lines.append("Chưa có bằng chứng trong nhóm này.")
    for item in picked:
        lines += [
            f"## {item['id']} · {item['status']} · {item['confidence']}",
            "",
            item["rule"],
            "",
            f"- Lần: {item['occurrences']}. Phiên: {item['sessions']}. Lượt sau: {item['corrections']}.",
            f"- Khi áp dụng: {item['when_to_apply']}",
            f"- Ngoại lệ: {item['exceptions'] or 'không ghi'}",
            f"- Thấy từ {item['first_seen']} đến {item['last_seen']}.",
            "",
        ]
    return "\n".join(lines)


def _project_docs(con, lessons: list[dict], review_rules: list[dict], decisions: list[dict]) -> dict[str, str]:
    git = {}
    row = con.execute("SELECT value FROM git_stats WHERE key='summary'").fetchone()
    if row:
        git = json.loads(row["value"])
    prs = _rows(con, "SELECT * FROM prs ORDER BY number")
    pr_lines = [f"- #{row['number']} {row['state']} {row['title']}" for row in prs] or ["- Chưa lấy PR."]
    dir_lines = [
        f"- `{name}`: {count} lần xuất hiện trong commit"
        for name, count in git.get("user_dirs", [])
    ] or ["- Chưa chạy learn --source git."]
    checklist = ["# Checklist trước khi gửi anh Thiên", ""]
    checklist.append("## Quy tắc của tôi")
    for item in EXPLICIT:
        checklist.append(f"- [ ] {item['rule']}")
    checklist.append("")
    checklist.append("## Reviewer đã nhắc từ hai lần")
    repeated = [item for item in review_rules if item["occurrences"] >= 2]
    if not repeated:
        checklist.append("- Chưa có câu nào lặp. Đọc `reviewer-lehuuthien2.md`.")
    for item in repeated:
        checklist.append(
            f"- [ ] {item['rule']} ({item['id']}, {item['occurrences']} nhận xét, {item['sessions']} PR, {item['status']})"
        )
    checklist.append("")
    checklist.append("## Đối chiếu commit sau nhận xét")
    follow_path = harness_home() / "data" / "review-followup.json"
    if follow_path.exists():
        payload = json.loads(follow_path.read_text(encoding="utf-8"))
        checklist.append(f"- {payload.get('comments', 0)} nhận xét, {payload.get('issues', 0)} mục theo file và chủ đề.")
        for item in payload.get("items") or []:
            where = item.get("path") or item.get("kind")
            checklist.append(f"- [ ] PR #{item['pr']} {item['status']}: {where}. {item['why']}")
    else:
        checklist.append("- Chưa có file đối chiếu.")
    checklist.append("")
    reviewer = ["# Tiêu chuẩn review của lehuuthien2", "", "Chỉ từ nhận xét trong RailwayPatrol. Không suy diễn tính cách.", ""]
    if not review_rules:
        reviewer.append("Chưa có nhận xét sau khi lọc login lehuuthien2.")
    for item in review_rules:
        reviewer += [
            f"## {item['id']} · {item['status']}",
            "",
            item["rule"],
            "",
            f"{item['occurrences']} nhận xét, {item['sessions']} PR, tin cậy {item['confidence']}.",
            "",
        ]
        for evidence in item["evidence"]:
            reviewer.append(
                f"- PR #{evidence['pr']} {evidence['file'] or ''} resolved={evidence['resolved']} outdated={evidence['outdated']} {evidence['comment_url']}"
            )
        reviewer.append("")
    agents = [
        "# RailwayPatrol",
        "",
        "Đọc file này cùng `pre-review-checklist.md` và `reviewer-lehuuthien2.md` trong thư mục này.",
        "Không áp các quy tắc dự án này sang repo khác.",
        "",
        "## Việc đã merge",
        "",
        *pr_lines,
        "",
        "## Thư mục mình chạm nhiều trong git local",
        "",
        *dir_lines,
        "",
        "Danh sách thư mục là số lần file xuất hiện trong commit, không phải mức độ quan trọng nghiệp vụ.",
        "",
    ]
    business = [
        "# Việc đã làm trong RailwayPatrol",
        "",
        "Danh sách dưới đây là tiêu đề PR, không phải đặc tả nghiệp vụ đầy đủ.",
        "",
        *pr_lines,
        "",
    ]
    decisions_md = ["# Quyết định kỹ thuật đã merge", "", "Mỗi dòng là một PR. Không dùng một PR làm quy tắc chung.", ""]
    for item in decisions:
        decisions_md.append(f"- {item['rule']} ({item['verification']})")
    if len(decisions_md) == 3:
        decisions_md.append("- Chưa có PR merge trong dữ liệu đã lấy.")
    decisions_md.append("")
    architecture = [
        "# Kiến trúc",
        "",
        "Chưa đọc toàn bộ source để kết luận kiến trúc. Phần dưới chỉ là thư mục xuất hiện nhiều trong commit của winhtuan@gmail.com.",
        "",
        *dir_lines,
        "",
        f"Commit local của mình: {git.get('user_commits', 'chưa chạy')}. Commit của reviewer, nhận bằng email: {git.get('reviewer_commits', 'chưa chạy')}.",
        "",
        "Email dùng để nhận danh tính, vì tên git không trùng login GitHub.",
        "",
    ]
    conventions = [
        "# Convention dự án",
        "",
        "Chỉ ghi mục reviewer đã lặp ở ít nhất hai PR, hoặc quy tắc cá nhân đã cấu hình khi làm repo này.",
        "",
    ]
    promoted_reviews = [item for item in review_rules if item["status"] == "promoted"]
    for item in promoted_reviews:
        conventions.append(f"- {item['rule']}")
    if not promoted_reviews:
        conventions.append("- Chưa có nhận xét lặp trên hai PR. Checklist vẫn giữ các câu nhắc từ hai lần trong cùng một PR.")
    conventions.append("")
    root = "projects/RailwayPatrol"
    return {
        f"{root}/AGENTS.md": "\n".join(agents),
        f"{root}/conventions.md": "\n".join(conventions),
        f"{root}/architecture.md": "\n".join(architecture),
        f"{root}/business-knowledge.md": "\n".join(business),
        f"{root}/technical-decisions.md": "\n".join(decisions_md),
        f"{root}/common-mistakes.md": _mistakes_md(lessons, review_rules),
        f"{root}/reviewer-lehuuthien2.md": "\n".join(reviewer),
        f"{root}/pre-review-checklist.md": "\n".join(checklist),
    }


def _guide(lessons: list[dict], review_rules: list[dict]) -> str:
    lines = [
        "# Hướng dẫn dùng chung cho Grok, Codex, Antigravity",
        "",
        "Đọc trước khi sửa RailwayPatrol hoặc khi trả lời winhtuan:",
        "",
        "1. `profile/developer-profile.md`",
        "2. `rules/personal.md`",
        "3. `projects/RailwayPatrol/AGENTS.md`",
        "4. `projects/RailwayPatrol/pre-review-checklist.md`",
        "",
        "Quy tắc cá nhân đã đủ ngưỡng hoặc đã được cấu hình:",
        "",
    ]
    for item in EXPLICIT:
        lines.append(f"- {item['rule']}")
    for item in lessons:
        if item["status"] == "promoted":
            lines.append(f"- {item['rule']}")
    lines += ["", "Việc reviewer lặp lại:", ""]
    found = False
    for item in review_rules:
        if item["status"] == "promoted":
            found = True
            lines.append(f"- {item['rule']}")
    if not found:
        lines.append("- Chưa có. Đọc nhận xét từng PR trong `projects/RailwayPatrol/reviewer-lehuuthien2.md`.")
    lines += [
        "",
        "Candidate và bằng chứng nằm trong `memory/` (gitignore) và `reports/`.",
        "",
        "Cập nhật sau phiên mới hoặc PR mới:",
        "",
        "```",
        "python -m personal_harness learn --incremental",
        "python -m personal_harness sync",
        "```",
        "",
        "Xem trước file sẽ ghi: `python -m personal_harness sync --dry-run`.",
        "Quay lại bản sync trước: `python -m personal_harness rollback`.",
        "",
    ]
    return "\n".join(lines)


def collect(store) -> dict:
    rejected, forced = _overrides()
    stats = {row["pattern"]: row for row in pattern_stats(store.con)}
    lessons = []
    for pattern in PATTERNS:
        if pattern.id not in stats:
            continue
        stat = stats[pattern.id]
        status = decide_status(stat, pattern, rejected, forced)
        lessons.append(_lesson(store, pattern, stat, status))
    review_rules = _review_rules(store.con)
    decisions = _decisions(store.con)
    facts = _message_facts(store.con)
    conflicts = []
    by_id = {item["id"]: item for item in lessons}
    for left, right in CONFLICT_PAIRS:
        if left in by_id and right in by_id:
            if by_id[left]["occurrences"] >= 2 and by_id[right]["occurrences"] >= 2:
                conflicts.append((left, right))
    return {
        "lessons": lessons,
        "review_rules": review_rules,
        "decisions": decisions,
        "facts": facts,
        "conflicts": conflicts,
    }


def documents(store) -> dict[str, str]:
    data = collect(store)
    lessons = data["lessons"]
    facts = data["facts"]
    review_rules = data["review_rules"]
    roadmap = [
        "# Việc nên làm tiếp",
        "",
        "## Giữ",
        "",
    ]
    for item in EXPLICIT:
        roadmap.append(f"- {item['rule']}")
    roadmap += ["", "## Agent phải tự kiểm trước khi báo xong", ""]
    promoted = [item for item in lessons if item["status"] == "promoted"]
    if not promoted:
        roadmap.append("- Chưa có quy tắc log nào đủ ngưỡng. Vẫn tuân các quy tắc đã cấu hình.")
    for item in promoted:
        roadmap.append(f"- {item['rule']}")
    for item in review_rules:
        if item["occurrences"] >= 2:
            roadmap.append(f"- {item['rule']} ({item['id']}, {item['sessions']} PR)")
    roadmap += [
        "",
        "## Chưa kết luận",
        "",
        "- Chưa đọc diff toàn bộ để kết luận naming, kích thước hàm, hay pattern thiết kế.",
        "- Database hội thoại Antigravity chưa giải mã được.",
        "- Một PR đã merge không được nâng thành quy tắc chung.",
        "",
    ]
    if data["conflicts"]:
        roadmap.append("Xung đột cần người đọc: " + ", ".join(f"{a} và {b}" for a, b in data["conflicts"]))
        roadmap.append("")
    docs = {
        "AGENT_GUIDE.md": _guide(lessons, review_rules),
        "profile/developer-profile.md": _profile_md(facts, lessons),
        "profile/communication-style.md": _split_rules_md(
            "Cách giao tiếp", lessons, {"communication"}
        ),
        "profile/coding-style.md": _split_rules_md("Cách viết code", lessons, {"coding"}),
        "profile/workflow.md": _split_rules_md("Quy trình", lessons, {"workflow", "testing"}),
        "profile/anti-patterns.md": _mistakes_md(lessons, review_rules),
        "rules/personal.md": _profile_md(facts, lessons),
        "rules/coding.md": _split_rules_md("Quy tắc code", lessons, {"coding"}),
        "rules/review.md": "\n".join(
            ["# Quy tắc review", ""]
            + [f"- {item['id']} ({item['status']}): {item['rule']}" for item in review_rules]
            or ["- Chưa có nhận xét."]
        )
        + "\n",
        "rules/testing.md": _split_rules_md("Kiểm tra", lessons, {"testing"}),
        "reports/data-coverage.md": _coverage_md(store, facts),
        "reports/behavior-analysis.md": _behavior_md(facts, lessons),
        "reports/github-review-analysis.md": _github_md(store.con),
        "reports/recurring-mistakes.md": _mistakes_md(lessons, review_rules),
        "reports/improvement-roadmap.md": "\n".join(roadmap),
    }
    docs.update(_project_docs(store.con, lessons, review_rules, data["decisions"]))
    return docs


def _memory_rows(data: dict) -> dict[str, list[dict]]:
    lessons = data["lessons"] + data["review_rules"]
    explicit = [
        {
            "id": item["id"],
            "category": "preference",
            "scope": "personal",
            "source_type": "user-rule",
            "source_author": "winhtuan",
            "status": "promoted",
            "confidence": "high",
            "occurrences": None,
            "first_seen": "",
            "last_seen": "",
            "problem": "Quy tắc đã cấu hình cho agent.",
            "root_cause": "Người dùng đặt rule, không phải agent đề xuất.",
            "rule": item["rule"],
            "rationale": "Có trong cấu hình agent của phiên làm việc.",
            "when_to_apply": item["when"],
            "exceptions": "",
            "verification": "Đối chiếu user rules đang gắn với Cursor.",
            "evidence": [],
        }
        for item in EXPLICIT
    ]
    return {
        "lessons.jsonl": lessons,
        "preferences.jsonl": explicit + [item for item in data["lessons"] if item["status"] == "promoted"],
        "decisions.jsonl": data["decisions"],
        "candidates.jsonl": [item for item in lessons if item["status"] == "candidate"],
    }


def sync(store, dry_run: bool = False) -> list[str]:
    docs = documents(store)
    home = harness_home()
    if dry_run:
        for rel, text in docs.items():
            print(f"{rel} {len(text)} ký tự")
        return list(docs)
    previous = home / "data" / "previous"
    if previous.exists():
        shutil.rmtree(previous)
    for rel, text in docs.items():
        target = home / rel
        if target.exists():
            dest = previous / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dest)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    data = collect(store)
    for name, rows in _memory_rows(data).items():
        _dump(home / "memory" / name, rows)
    checkpoint(store, "sync", {"files": len(docs)})
    return list(docs)


def rollback() -> int:
    home = harness_home()
    previous = home / "data" / "previous"
    if not previous.exists():
        print("không có bản sync trước")
        return 1
    restored = 0
    for path in previous.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(previous)
        target = home / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        restored += 1
    print(f"đã khôi phục {restored} file")
    return 0


def checkpoint(store, phase: str, payload: dict):
    path = harness_home() / "data" / "checkpoint.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    current = {}
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8"))
    current[phase] = {"at": _now(), **payload}
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    store.meta_set("checkpoint_phase", phase)


def print_report(store):
    facts = _message_facts(store.con)
    lessons = collect(store)["lessons"]
    promoted = [item["id"] for item in lessons if item["status"] == "promoted"]
    print(f"tin={facts['unique']} luot_sau={facts['corrections']} p50={facts['p50']} promote={','.join(promoted) or 'khong'}")
    home = harness_home()
    report = home / "reports" / "data-coverage.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(_coverage_md(store, facts), encoding="utf-8")
    (home / "reports" / "behavior-analysis.md").write_text(_behavior_md(facts, lessons), encoding="utf-8")
    (home / "reports" / "github-review-analysis.md").write_text(_github_md(store.con), encoding="utf-8")
    (home / "reports" / "recurring-mistakes.md").write_text(
        _mistakes_md(lessons, _review_rules(store.con)), encoding="utf-8"
    )
