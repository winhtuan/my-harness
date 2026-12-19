import argparse
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from personal_harness.auto import disable, enable, print_launch, refresh_instructions, tick
from personal_harness.context import l2_text, preflight_findings, project_for, handoff_hint
from personal_harness.learn import learn_git, learn_github, learn_local
from personal_harness.paths import db_path, harness_home
from personal_harness.render import checkpoint, print_report, rollback, sync
from personal_harness.scan import agent_roots, walk_agent
from personal_harness.store import Store


def _store() -> Store:
    return Store(db_path())


def _utf8():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def discover(store: Store) -> dict:
    from collections import Counter

    rows = []
    summary = {}
    for agent, root in agent_roots():
        if not root.exists():
            summary[agent] = {"present": False}
            print(f"{agent}: không có thư mục")
            continue
        kinds = Counter()
        sizes = Counter()
        mtimes = []
        for path, kind, size, mtime in walk_agent(root):
            rows.append((str(path), agent, kind, size, mtime, ""))
            kinds[kind] += 1
            sizes[kind] += size
            if kind == "conversation":
                mtimes.append(mtime)
        summary[agent] = {
            "present": True,
            "root": str(root),
            "kinds": dict(kinds),
            "bytes": {key: int(value) for key, value in sizes.items()},
            "conversation_files": kinds.get("conversation", 0),
        }
        if mtimes:
            summary[agent]["mtime_min"] = min(mtimes)
            summary[agent]["mtime_max"] = max(mtimes)
        print(
            f"{agent}: hội thoại {kinds.get('conversation', 0)}, sqlite {kinds.get('sqlite', 0)}, skill {kinds.get('skill', 0)}"
        )
    store.replace_file_rows(rows)
    store.meta_set("discover", json.dumps(summary, ensure_ascii=False))
    checkpoint(store, "discover", {"agents": len(summary), "files": len(rows)})
    return summary


def _learn(store: Store, source: str, full: bool) -> int:
    failed = 0
    if source in {"local", "all"}:
        try:
            learn_local(store, full=full)
            checkpoint(store, "learn-local", json.loads(store.meta_get("learn_local") or "{}"))
        except Exception as exc:
            failed += 1
            print(f"local lỗi: {exc}")
    if source in {"github", "all"}:
        try:
            learn_github(store)
            checkpoint(store, "learn-github", json.loads(store.meta_get("learn_github") or "{}"))
        except Exception as exc:
            store.con.rollback()
            failed += 1
            print(f"github lỗi: {exc}")
    if source in {"git", "all"}:
        try:
            learn_git(store)
            checkpoint(store, "learn-git", {"ok": True})
        except Exception as exc:
            failed += 1
            print(f"git lỗi: {exc}")
    return failed


def review_candidates(store: Store):
    rows = store.con.execute(
        """
        SELECT pattern, COUNT(*) n
        FROM (
          SELECT pattern, session_id, text_hash FROM hits
          GROUP BY pattern, session_id, text_hash
        )
        GROUP BY pattern ORDER BY n DESC
        """
    ).fetchall()
    if not rows:
        print("chưa có mẫu")
        return
    for row in rows:
        excerpt = store.con.execute(
            "SELECT excerpt FROM hits WHERE pattern=? ORDER BY seen DESC LIMIT 1",
            (row["pattern"],),
        ).fetchone()
        text = excerpt["excerpt"] if excerpt else ""
        print(f"{row['pattern']}\t{row['n']}\t{text}")


def _php_findings(cwd: str, diff: str) -> list[str]:
    import shutil

    files = []
    for line in diff.splitlines():
        if not line.startswith("diff --git "):
            continue
        parts = line.split()
        if len(parts) < 4 or not parts[3].endswith(".php"):
            continue
        rel = parts[3][2:] if parts[3].startswith("b/") else parts[3]
        files.append(rel)
    if not files:
        return []
    php = shutil.which("php")
    if not php:
        return ["php không có trong PATH, bỏ qua kiểm tra cú pháp."]
    findings = []
    for rel in files[:8]:
        proc = subprocess.run([php, "-l", rel], cwd=cwd, capture_output=True, text=True, check=False, timeout=8)
        if proc.returncode != 0:
            findings.append(f"Cú pháp PHP lỗi: {rel}")
    return findings


def selfcheck() -> int:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    suite = unittest.defaultTestLoader.discover(str(root / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def main(argv=None) -> int:
    _utf8()
    parser = argparse.ArgumentParser(prog="personal_harness")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("discover")
    learn = sub.add_parser("learn")
    learn.add_argument("--source", choices=["local", "github", "git", "all"], default="all")
    learn.add_argument("--incremental", action="store_true")
    learn.add_argument("--full", action="store_true")
    sub.add_parser("report")
    syncing = sub.add_parser("sync")
    syncing.add_argument("--dry-run", action="store_true")
    sub.add_parser("review-candidates")
    sub.add_parser("rollback")
    sub.add_parser("selfcheck")
    launch = sub.add_parser("launch")
    launch.add_argument("--agent", required=True)
    launch.add_argument("--cwd", required=True)
    sub.add_parser("enable")
    sub.add_parser("disable")
    sub.add_parser("tick")
    pre = sub.add_parser("preflight")
    pre.add_argument("--cwd", default="")
    asking = sub.add_parser("ask")
    asking.add_argument("query", nargs="+")
    asking.add_argument("--cwd", default="")
    showing = sub.add_parser("context-show")
    showing.add_argument("--cwd", default="")
    decision = sub.add_parser("decide")
    decision.add_argument("text", nargs="+")
    noted = sub.add_parser("note")
    noted.add_argument("text", nargs="+")
    noted.add_argument("--cwd", default="")
    sub.add_parser("classify")
    sub.add_parser("review-followup")
    args = parser.parse_args(argv)
    if args.cmd == "selfcheck":
        return selfcheck()
    if args.cmd == "rollback":
        return rollback()
    if args.cmd == "launch":
        print_launch(args.agent, args.cwd, [])
        return 0
    if args.cmd == "enable":
        for line in enable():
            print(line)
        return 0
    if args.cmd == "disable":
        for line in disable():
            print(line)
        return 0
    if args.cmd == "tick":
        print(tick())
        return 0
    if args.cmd == "preflight":
        cwd = args.cwd or os.getcwd()
        proc = subprocess.run(
            ["git", "-C", cwd, "diff", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        findings = preflight_findings(proc.stdout or "")
        findings.extend(_php_findings(cwd, proc.stdout or ""))
        if not findings:
            print("preflight: không thấy mục checklist trong diff")
            return 0
        for line in findings:
            print(line)
        return 1
    if args.cmd == "ask":
        from personal_harness.knowledge import ask

        cwd = args.cwd or os.getcwd()
        repo = project_for(cwd)
        if not repo:
            print("Repo này không có bộ tài liệu riêng.")
            return 0
        rows = ask(" ".join(args.query), repo=repo)
        if not rows:
            print("không thấy mục nào trong tài liệu của repo này")
            return 0
        for row in rows:
            print(f"{row['status']}\t{row['domain']}\t{row['heading']}\t{row['why']}\t{row['path']}")
        return 0
    if args.cmd == "context-show":
        cwd = args.cwd or os.getcwd()
        project = project_for(cwd)
        print(l2_text(project) or "Repo này chỉ dùng quy tắc chung.")
        hint = handoff_hint(project, cwd)
        if hint:
            print(hint)
        return 0
    if args.cmd == "decide":
        from personal_harness.observe import decide

        print(decide(" ".join(args.text)))
        for line in refresh_instructions():
            print(line)
        return 0
    if args.cmd == "note":
        cwd = args.cwd or os.getcwd()
        project = project_for(cwd) or "global"
        folder = harness_home() / "data" / "handoff"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{project}.note").write_text(" ".join(args.text).strip()[:500], encoding="utf-8")
        print(project)
        return 0
    if args.cmd == "classify":
        store = _store()
        try:
            from personal_harness.observe import classify_hits

            print(json.dumps(classify_hits(store), ensure_ascii=False))
        finally:
            store.close()
        return 0
    if args.cmd == "review-followup":
        from personal_harness.reviewdiff import followup

        payload = followup()
        print(f"comments={payload['comments']} issues={payload['issues']}")
        return 0
    store = _store()
    try:
        if args.cmd == "discover":
            discover(store)
        elif args.cmd == "learn":
            failed = _learn(store, args.source, full=args.full)
            if failed:
                return 1
        elif args.cmd == "report":
            print_report(store)
            checkpoint(store, "report", {"home": str(harness_home())})
        elif args.cmd == "sync":
            written = sync(store, dry_run=args.dry_run)
            print(f"{'dry-run' if args.dry_run else 'ghi'} {len(written)} file")
        elif args.cmd == "review-candidates":
            review_candidates(store)
        return 0
    finally:
        store.close()
