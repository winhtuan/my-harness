import argparse
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from personal_harness.auto import disable, enable, print_launch, refresh_instructions, tick
from personal_harness.context import l2_text, preflight_findings, project_for, handoff_hint
from personal_harness.learn import learn_git, learn_github, learn_local, save_inventory
from personal_harness.paths import db_path, harness_home
from personal_harness.render import checkpoint, print_report, rollback, sync
from personal_harness.store import Store


def _store() -> Store:
    return Store(db_path())


def _ask_learning(query: str, repo: str | None) -> str:
    low = query.lower()
    store = _store()
    try:
        from personal_harness.evidence import evidence_counts
        from personal_harness.render import collect

        if "hôm nay" in low or "hom nay" in low or "học được gì" in low:
            return _today_text(store)
        if "đủ điều kiện" in low or "eligible" in low:
            counts = evidence_counts(store)
            return (
                f"raw={counts['total']} independent={counts['independent']} "
                f"global={counts['eligible_global']} project={counts['eligible_project']} "
                f"historical={counts['historical']} ambiguous={counts['ambiguous']} excluded={counts['excluded']}"
            )
        if "conflict" in low or "xung đột" in low or "xung dot" in low:
            pairs = collect(store)["conflicts"]
            return "không có conflict" if not pairs else "; ".join(f"{a} vs {b}" for a, b in pairs)
        if "review" in low or "candidate" in low:
            lessons = collect(store)["lessons"]
            top = sorted(lessons, key=lambda item: -(item.get("sessions") or 0))[:5]
            return "\n".join(f"{item['id']} {item['status']} sessions={item['sessions']}" for item in top) or "chưa có candidate"
        if "không được dùng" in low or "khong duoc dung" in low or "vì sao message" in low:
            row = store.con.execute(
                "SELECT id, mapping_status, evidence_scope, evidence_reason, independent FROM messages WHERE IFNULL(evidence_scope,'') NOT IN ('global','project') LIMIT 1"
            ).fetchone()
            if not row:
                return "chưa có tin bị loại, hoặc chưa remap"
            return (
                f"id={row['id']} independent={row['independent']} "
                f"mapping={row['mapping_status']} scope={row['evidence_scope']} reason={row['evidence_reason']}"
            )
        if "rule" in low and ("global" in low or "l1" in low):
            from personal_harness.context import l1_text

            return l1_text()
        if "railwaypatrol" in low.replace(" ", "") or (repo == "RailwayPatrol" and "rule" in low):
            from personal_harness.context import l2_text

            return l2_text("RailwayPatrol") or "chưa có L2"
        if repo and ("repo hiện tại" in low or "rule nào" in low):
            from personal_harness.context import l1_text, l2_text

            return l1_text() + "\n" + (l2_text(repo) or f"{repo} chưa có L2")
        return ""
    finally:
        store.close()


def _today_text(store: Store) -> str:
    from datetime import date

    from personal_harness.evidence import evidence_counts

    today = date.today().isoformat()
    n = store.con.execute(
        "SELECT COUNT(*) FROM messages WHERE seen=? AND independent=1",
        (today,),
    ).fetchone()[0]
    counts = evidence_counts(store)
    return f"ngày {today}: independent_messages={n}; eligible_global={counts['eligible_global']}; eligible_project={counts['eligible_project']}"


def _utf8():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def discover(store: Store) -> dict:
    from personal_harness.inventory import collect_inventory

    inventory = collect_inventory()
    save_inventory(store, inventory)
    summary = inventory.get("agents") or {}
    for agent, info in summary.items():
        if not info.get("present"):
            print(f"{agent}: không có thư mục")
            continue
        kinds = info.get("kinds") or {}
        print(
            f"{agent}: hội thoại {kinds.get('conversation', 0)}, sqlite {kinds.get('sqlite', 0)}, skill {kinds.get('skill', 0)}"
        )
    checkpoint(store, "discover", {"agents": len(summary), "files": inventory.get("file_count", 0)})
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
    from personal_harness.render import collect

    lessons = collect(store)["lessons"]
    if not lessons:
        print("chưa có mẫu")
        return
    lessons = sorted(lessons, key=lambda item: (-(item.get("sessions") or 0), item["id"]))
    for item in lessons:
        print(
            f"{item['id']}\t{item['status']}\tscope={item.get('scope')}\t"
            f"independent={item.get('independent_evidence_count')}\t"
            f"sessions={item.get('sessions')}\tdays={item.get('days')}\trepos={item.get('repos')}\t"
            f"sources={item.get('sources')}\tlast={item.get('last_seen')}"
        )
        print(f"  {item.get('rule')}")
        print(f"  lý do: {item.get('rationale')}")
        print(f"  review: python -m personal_harness decide \"chấp nhận {item['id']}\" | decide \"bỏ {item['id']}\"")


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
    remap = sub.add_parser("remap")
    remap.add_argument("--dry-run", action="store_true")
    remap.add_argument("--rollback", action="store_true")
    sub.add_parser("conflicts")
    sub.add_parser("today")
    sub.add_parser("rollback")
    sub.add_parser("selfcheck")
    launch = sub.add_parser("launch")
    launch.add_argument("--agent", required=True)
    launch.add_argument("--cwd", required=True)
    sub.add_parser("enable")
    sub.add_parser("disable")
    tick_cmd = sub.add_parser("tick")
    tick_cmd.add_argument("--verbose", action="store_true")
    tick_cmd.add_argument("--quiet", action="store_true")
    status_cmd = sub.add_parser("status")
    status_cmd.add_argument("--watch", action="store_true")
    trace_cmd = sub.add_parser("trace")
    trace_cmd.add_argument("--marker", required=True)
    sub.add_parser("doctor")
    sub.add_parser("discover-prefs")
    disc = sub.add_parser("discover-habits")
    disc.add_argument("--full", action="store_true")
    disc.add_argument("--dry-run", action="store_true")
    habits = sub.add_parser("habits")
    habits.add_argument("--new", action="store_true")
    habits.add_argument("--emerging", action="store_true")
    habits.add_argument("--conflicts", action="store_true")
    habits.add_argument("--repo", default="")
    props = sub.add_parser("proposals")
    props.add_argument("--top", type=int, default=15)
    props.add_argument("--show", default="")
    obs_cmd = sub.add_parser("observations")
    obs_cmd.add_argument("--inspect", default="")
    obs_cmd.add_argument("--backfill", action="store_true")
    obs_cmd.add_argument("--dry-run", action="store_true")
    obs_cmd.add_argument("--purge", action="store_true")
    obs_cmd.add_argument("--yes", action="store_true")
    obs_cmd.add_argument("--coverage", action="store_true")
    pack = sub.add_parser("review-pack")
    pack.add_argument("--pending", action="store_true")
    pack.add_argument("--emerging", action="store_true")
    pack.add_argument("--fragmented", action="store_true")
    pack.add_argument("--repo", default="")
    pack.add_argument("--limit", type=int, default=50)
    importing = sub.add_parser("import-proposals")
    importing.add_argument("path")
    importing.add_argument("--dry-run", action="store_true")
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
        mode = "quiet" if args.quiet else ("verbose" if args.verbose else "interactive")
        return tick(mode=mode)
    if args.cmd == "status":
        from personal_harness.health import status_text

        if args.watch:
            import time

            try:
                while True:
                    print(status_text(), flush=True)
                    print("---", flush=True)
                    time.sleep(5)
            except KeyboardInterrupt:
                return 0
        print(status_text())
        return 0
    if args.cmd == "trace":
        from personal_harness.trace import format_trace, trace_marker

        store = _store()
        try:
            print(format_trace(trace_marker(store, args.marker)))
        finally:
            store.close()
        return 0
    if args.cmd == "discover-habits":
        from personal_harness.discovery import run_discovery

        store = _store()
        try:
            print(json.dumps(run_discovery(store, full=args.full, dry_run=args.dry_run), ensure_ascii=False))
        finally:
            store.close()
        return 0
    if args.cmd == "observations":
        from personal_harness.discovery import (
            backfill_observations,
            coverage_report,
            inspect_observations,
            purge_observations,
        )

        store = _store()
        try:
            if args.purge:
                print(purge_observations(store, confirm=args.yes))
            elif args.coverage:
                print(json.dumps(coverage_report(store), ensure_ascii=False))
            elif args.backfill:
                print(json.dumps(backfill_observations(store, dry_run=args.dry_run), ensure_ascii=False))
            else:
                rows = inspect_observations(store, candidate_id=args.inspect)
                print(json.dumps(rows, ensure_ascii=False, indent=2))
        finally:
            store.close()
        return 0
    if args.cmd == "review-pack":
        from personal_harness.discovery import write_review_pack

        store = _store()
        try:
            status = "ready_for_review" if args.pending else ("emerging" if args.emerging else "")
            path = write_review_pack(
                store,
                status=status,
                repo=args.repo,
                fragmented=args.fragmented,
                limit=args.limit,
            )
            print(path)
        finally:
            store.close()
        return 0
    if args.cmd == "import-proposals":
        from personal_harness.discovery import import_proposals

        store = _store()
        try:
            print(json.dumps(import_proposals(store, Path(args.path), dry_run=args.dry_run), ensure_ascii=False))
        finally:
            store.close()
        return 0
    if args.cmd == "habits":
        from personal_harness.discovery import list_candidates

        store = _store()
        try:
            status = "ready_for_review" if args.new else ("emerging" if args.emerging else "")
            rows = list_candidates(store, status=status, repo=args.repo)
            if args.conflicts:
                rows = [row for row in rows if row["novelty"] in {"potential_conflict", "rejected_similar"} or row["opposing"]]
            if not rows:
                print("không có habit khớp bộ lọc")
            for row in rows:
                print(f"{row['id']}\t{row['status']}\t{row['sessions']}\t{row['score']}\t{row['phrase']}")
        finally:
            store.close()
        return 0
    if args.cmd == "proposals":
        from personal_harness.discovery import list_candidates, show_candidate

        store = _store()
        try:
            if args.show:
                item = show_candidate(store, args.show)
                print(json.dumps(item, ensure_ascii=False, indent=2, default=str) if item else f"không thấy {args.show}")
            else:
                rows = [row for row in list_candidates(store, status="ready_for_review")][: args.top]
                if not rows:
                    print("không có proposal ready_for_review")
                for row in rows:
                    print(f"{row['id']}\t{row['scope']}\t{row['score']}\t{row['rule']}")
        finally:
            store.close()
        return 0
    if args.cmd == "discover-prefs":
        from personal_harness.effectiveness import discover_preferences

        store = _store()
        try:
            result = discover_preferences(store)
            print(f"files_read={result['files_read']} candidates={result['candidates']} path={result['path']}")
        finally:
            store.close()
        return 0
    if args.cmd == "doctor":
        from personal_harness.health import doctor_text

        print(doctor_text())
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
        query = " ".join(args.query)
        learned = _ask_learning(query, repo)
        if learned:
            print(learned)
            return 0
        if not repo:
            print("Repo này không có bộ tài liệu riêng.")
            return 0
        rows = ask(query, repo=repo)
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
        text = " ".join(args.text).strip()
        parts = text.split()
        if parts and parts[0].startswith("DISC-") and len(parts) >= 2:
            from personal_harness.discovery import decide_discovery

            store = _store()
            try:
                action = parts[1]
                extra = " ".join(parts[2:])
                print(
                    decide_discovery(
                        store,
                        parts[0],
                        action,
                        rule=extra if action in {"edit", "merge", "scope"} else "",
                    )
                )
            finally:
                store.close()
            for line in refresh_instructions():
                print(line)
            return 0
        from personal_harness.observe import decide

        print(decide(text))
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
        elif args.cmd == "remap":
            if args.rollback:
                from personal_harness.evidence import rollback_mapping

                n = rollback_mapping(store)
                print(f"rollback mapping {n} dòng")
            else:
                from personal_harness.learn import remap_projects

                stats = remap_projects(store, dry_run=args.dry_run)
                print(json.dumps(stats, ensure_ascii=False, indent=2))
        elif args.cmd == "conflicts":
            from personal_harness.render import collect

            data = collect(store)
            by_id = {item["id"]: item for item in data["lessons"]}
            if not data["conflicts"]:
                print("không có conflict đủ evidence")
            for left, right in data["conflicts"]:
                a, b = by_id.get(left, {}), by_id.get(right, {})
                print(f"{left} vs {right}: cần review, không tự chọn bên.")
                print(
                    f"  {left}: status={a.get('status')} sessions={a.get('sessions')} "
                    f"independent={a.get('independent_evidence_count')} last={a.get('last_seen')}"
                )
                print(
                    f"  {right}: status={b.get('status')} sessions={b.get('sessions')} "
                    f"independent={b.get('independent_evidence_count')} last={b.get('last_seen')}"
                )
                print("  approved hiện tại: xem memory/preferences.jsonl; không last-write-wins.")
        elif args.cmd == "today":
            print(_today_text(store))
        return 0
    finally:
        store.close()
