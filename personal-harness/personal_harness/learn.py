import hashlib
import json
import shutil
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from personal_harness.extract import excerpt_for, parse_jsonl, pattern_hash, patterns_in, text_hash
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


def _project(path: str) -> str:
    parts = Path(path).parts
    lower = [part.lower() for part in parts]
    if "projects" in lower:
        index = lower.index("projects")
        if index + 1 < len(parts):
            return parts[index + 1]
    return ""


def _iter_lines(path: Path):
    if path.name.lower().endswith(".zst"):
        binary = shutil.which("zstd")
        if not binary:
            raise RuntimeError("không có zstd")
        proc = subprocess.Popen(
            [binary, "-dc", "-q", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        assert proc.stdout is not None
        try:
            for raw in proc.stdout:
                yield raw.decode("utf-8", "replace")
        finally:
            proc.stdout.close()
            code = proc.wait(timeout=180)
        if code != 0:
            raise RuntimeError(f"zstd thoát {code}")
        return
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        yield from handle


def learn_local(store, full: bool = False) -> dict:
    current_hash = pattern_hash()
    if full:
        store.reset_local()
    parsed = skipped = errors = 0
    pending = 0
    for agent, root in agent_roots():
        if not root.exists():
            continue
        for path, kind, size, mtime in walk_agent(root):
            if kind != "conversation" or is_secret(path):
                continue
            if size > 80_000_000:
                errors += 1
                continue
            source = str(path)
            if not full and store.scanned(source, size, mtime, current_hash):
                skipped += 1
                continue
            try:
                messages = parse_jsonl(_iter_lines(path), source, _file_date(mtime))
            except Exception as exc:
                errors += 1
                if errors <= 3:
                    _print(f"lỗi đọc {path.name}: {type(exc).__name__}")
                continue
            store.clear_source(source)
            project = _project(source)
            for index, message in enumerate(messages):
                digest = text_hash(message["text"])
                message_id = hashlib.sha1(
                    f"{source}|{message['session_id']}|{digest}|{index}".encode("utf-8")
                ).hexdigest()[:24]
                store.con.execute(
                    """
                    INSERT OR REPLACE INTO messages
                    (id, source_path, session_id, agent, project, seen, chars, is_correction, text_hash)
                    VALUES (?,?,?,?,?,?,?,?,?)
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
                        digest,
                    ),
                )
                for pattern in patterns_in(message["text"]):
                    hit_id = hashlib.sha1(
                        f"{pattern.id}|{message['session_id']}|{digest}|{source}".encode("utf-8")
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
                            digest,
                            message["session_id"],
                            agent,
                            project,
                            message["seen"],
                            message["is_correction"],
                            excerpt_for(message["text"], pattern),
                            source,
                        ),
                    )
            store.mark_scanned(source, size, mtime, current_hash)
            parsed += 1
            pending += 1
            if pending >= 25:
                store.commit()
                pending = 0
                _print(f"local đã đọc {parsed} file, bỏ qua {skipped}, lỗi {errors}")
    store.commit()
    summary = {"parsed": parsed, "skipped": skipped, "errors": errors, "pattern_hash": current_hash}
    store.meta_set("learn_local", json.dumps(summary, ensure_ascii=False))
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
