"""Đối chiếu nhận xét lehuuthien2 với commit sau đó. Resolved hoặc merged không được tính là đã sửa."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from personal_harness.paths import harness_home, load_config
from personal_harness.render import REVIEW_PATTERNS

PULLS = (31, 42, 43)


def _run(args: list[str], cwd: str | None = None) -> str:
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        return ""
    return proc.stdout


def _gh_json(path: str):
    raw = _run(["gh", "api", "--paginate", path])
    if not raw.strip():
        return []
    return json.loads(raw)


def _tag(body: str) -> str:
    for rule_id, regex, _rule in REVIEW_PATTERNS:
        if re.search(regex, body or "", re.I):
            return rule_id
    return "khac"


def _status(local: str, path: str, commit: str) -> tuple[str, str, list[str]]:
    if not commit:
        return "Cannot verify", "không có commit được review", []
    exists = _run(["git", "-C", local, "cat-file", "-t", commit])
    if exists.strip() != "commit":
        return "Cannot verify", "máy local không có commit được review", []
    if not path:
        later_any = _run(["git", "-C", local, "log", "--pretty=format:%h", f"{commit}..HEAD"])
        if not later_any.strip():
            return "Not fixed", "không có commit nào sau commit được review", []
        return "Cannot verify", "nhận xét không gắn file, có commit sau nhưng không biết commit nào xử lý", later_any.splitlines()[:8]
    log = _run(["git", "-C", local, "log", "--pretty=format:%h%x09%s", f"{commit}..HEAD", "--", path])
    later = [line.split("\t", 1)[0] for line in log.splitlines() if line.strip()]
    diff = _run(["git", "-C", local, "diff", "--numstat", commit, "HEAD", "--", path])
    if not diff.strip():
        return "Not fixed", "nội dung file tại HEAD trùng commit được review", later[:8]
    return "Cannot verify", "file đã đổi sau commit được review nhưng chưa chứng minh đúng lời nhận xét", later[:8]


def followup() -> dict:
    config = load_config()
    repo = (config.get("github") or {}).get("repo") or "Halovi-Vietnam/RailwayPatrol"
    local = (config.get("github") or {}).get("local_repo") or "D:/php_workspace/RailwayPatrol"
    reviewer = (config.get("github") or {}).get("reviewer") or "lehuuthien2"
    items = []
    for number in PULLS:
        blobs = []
        for comment in _gh_json(f"repos/{repo}/pulls/{number}/comments"):
            if (comment.get("user") or {}).get("login") != reviewer:
                continue
            blobs.append(
                {
                    "pr": number,
                    "kind": "inline",
                    "path": comment.get("path") or "",
                    "commit": comment.get("original_commit_id") or comment.get("commit_id") or "",
                    "body": (comment.get("body") or "")[:240],
                    "url": comment.get("html_url") or "",
                }
            )
        for comment in _gh_json(f"repos/{repo}/issues/{number}/comments"):
            if (comment.get("user") or {}).get("login") != reviewer:
                continue
            blobs.append(
                {
                    "pr": number,
                    "kind": "issue",
                    "path": "",
                    "commit": "",
                    "body": (comment.get("body") or "")[:240],
                    "url": comment.get("html_url") or "",
                }
            )
        for review in _gh_json(f"repos/{repo}/pulls/{number}/reviews"):
            if (review.get("user") or {}).get("login") != reviewer:
                continue
            body = (review.get("body") or "").strip()
            if not body:
                continue
            blobs.append(
                {
                    "pr": number,
                    "kind": "review",
                    "path": "",
                    "commit": review.get("commit_id") or "",
                    "body": body[:240],
                    "url": review.get("html_url") or "",
                }
            )
        for blob in blobs:
            status, why, later = _status(local, blob["path"], blob["commit"])
            blob["theme"] = _tag(blob["body"])
            if blob["theme"] == "RP-CONG-TY" and status == "Cannot verify" and later:
                subjects = _run(["git", "-C", local, "log", "--pretty=format:%s", f"{blob['commit']}..HEAD", "--", blob["path"]])
                if "DB" in subjects or "công ty" in subjects.lower():
                    status = "Partially fixed"
                    why = "có commit sau chuyển cài đặt theo công ty sang DB; chưa đối chiếu từng dòng"
            items.append({**blob, "status": status, "why": why, "later": later})
    themes = {}
    for item in items:
        themes.setdefault(item["theme"], set()).add(item["pr"])
    payload = {
        "comments": len(items),
        "issues": len({(item["pr"], item["theme"], item["path"]) for item in items}),
        "themes": {key: sorted(value) for key, value in themes.items()},
        "items": items,
    }
    dest = harness_home() / "data" / "review-followup.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload
