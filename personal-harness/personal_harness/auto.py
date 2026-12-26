import json
import os
import shutil
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from personal_harness.context import (
    l1_text,
    launch_plan,
    splice_block,
    strip_block,
)
from personal_harness.paths import harness_home

PS_BEGIN = "# BEGIN personal-harness"
PS_END = "# END personal-harness"
TASK_NAME = "PersonalHarnessTick"
CLAUDE_HOOK = "claude-session.js"


def _install_state() -> dict:
    path = harness_home() / "data" / "install.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_install(data: dict):
    path = harness_home() / "data" / "install.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _backup(path: Path):
    if not path.exists():
        return
    dest = harness_home() / "data" / "config-backup" / path.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copy2(path, dest)


def _write_managed(path: Path, block: str, begin: str, end: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    _backup(path)
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(splice_block(current, block, begin, end), encoding="utf-8")


def enable() -> list[str]:
    done = []
    binaries = {
        "python": shutil.which("python") or "python",
        "agy": shutil.which("agy") or "",
        "codex": shutil.which("codex") or "",
        "grok": shutil.which("grok") or "",
    }
    target = harness_home() / "data" / "binaries.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(binaries, indent=2), encoding="utf-8")
    done.append(str(target))

    codex_agents = Path.home() / ".codex" / "AGENTS.md"
    _write_managed(codex_agents, l1_text(), "<!-- BEGIN personal-harness -->", "<!-- END personal-harness -->")
    done.append(str(codex_agents))

    gemini = Path.home() / ".gemini" / "GEMINI.md"
    _write_managed(gemini, l1_text(), "<!-- BEGIN personal-harness -->", "<!-- END personal-harness -->")
    done.append(str(gemini))

    rule = Path.home() / ".cursor" / "rules" / "personal-harness.mdc"
    rule.parent.mkdir(parents=True, exist_ok=True)
    rule.write_text("---\nalwaysApply: true\n---\n" + l1_text(), encoding="utf-8")
    done.append(str(rule))
    done.extend(install_claude())

    profile = _active_profile()
    created = not profile.exists()
    dot = f". '{(harness_home() / 'shell' / 'agent-wrap.ps1').as_posix()}'"
    _write_managed(profile, dot, PS_BEGIN, PS_END)
    state = _install_state()
    state["profile"] = str(profile)
    state["profile_created"] = created or state.get("profile_created", False)
    _save_install(state)
    done.append(str(profile))

    task = _schedule()
    done.append(task)
    return done


def disable() -> list[str]:
    done = []
    for path, begin, end in (
        (Path.home() / ".codex" / "AGENTS.md", "<!-- BEGIN personal-harness -->", "<!-- END personal-harness -->"),
        (Path.home() / ".gemini" / "GEMINI.md", "<!-- BEGIN personal-harness -->", "<!-- END personal-harness -->"),
    ):
        if path.exists():
            path.write_text(strip_block(path.read_text(encoding="utf-8"), begin, end), encoding="utf-8")
            done.append(str(path))
    rule = Path.home() / ".cursor" / "rules" / "personal-harness.mdc"
    if rule.exists():
        rule.unlink()
        done.append(str(rule))
    done.extend(remove_claude())
    state = _install_state()
    profile = Path(state.get("profile") or _active_profile())
    if profile.exists():
        text = strip_block(profile.read_text(encoding="utf-8"), PS_BEGIN, PS_END).strip()
        if state.get("profile_created") and not text:
            profile.unlink()
        else:
            profile.write_text(text + ("\n" if text else ""), encoding="utf-8")
        done.append(str(profile))
    proc = subprocess.run(
        ["schtasks", "/delete", "/tn", TASK_NAME, "/f"],
        capture_output=True,
        text=True,
        check=False,
    )
    done.append(proc.stdout.strip() or proc.stderr.strip() or "đã xóa lịch")
    return done


def _active_profile() -> Path:
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "$PROFILE"],
        capture_output=True,
        text=True,
        check=False,
    )
    raw = proc.stdout.strip()
    if raw:
        return Path(raw)
    return Path.home() / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1"


def _schedule() -> str:
    script = harness_home() / "shell" / "tick.ps1"
    command = f'powershell.exe -NoProfile -WindowStyle Hidden -File "{script}" -Scheduled'
    proc = subprocess.run(
        ["schtasks", "/create", "/tn", TASK_NAME, "/sc", "minute", "/mo", "30", "/f", "/rl", "LIMITED", "/tr", command],
        capture_output=True,
        text=True,
        check=False,
    )
    return (proc.stdout or proc.stderr or "").strip()


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _lock():
    path = harness_home() / "data" / "tick.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raw = ""
        try:
            raw = path.read_text(encoding="utf-8").strip()
        except OSError:
            raw = ""
        pid = int(raw) if raw.isdigit() else 0
        age = time.time() - path.stat().st_mtime
        if _pid_alive(pid) and age < 45 * 60:
            return None
        path.unlink(missing_ok=True)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return path


def _rotate_tick_log(path: Path, limit: int = 1_000_000):
    if path.exists() and path.stat().st_size > limit:
        bak = path.with_name(path.name + ".1")
        if bak.exists():
            bak.unlink()
        path.replace(bak)


def append_tick_log(summary: dict, err: str = "", trace: str = ""):
    folder = harness_home() / "data"
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "tick.log"
    err_log = folder / "tick.log.err"
    _rotate_tick_log(log)
    _rotate_tick_log(err_log)
    line = json.dumps(summary, ensure_ascii=False)
    with log.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    if err:
        with err_log.open("a", encoding="utf-8") as handle:
            handle.write(f"{summary.get('run_id')} {summary.get('finished_at')} {err}\n")
            if trace:
                handle.write(trace.rstrip() + "\n")


def resolve_python() -> str:
    configured = os.environ.get("PERSONAL_HARNESS_PYTHON")
    if configured:
        return configured
    venv = harness_home() / ".venv" / "Scripts" / "python.exe"
    if venv.exists():
        return str(venv)
    launcher = shutil.which("py")
    if launcher:
        return launcher
    return shutil.which("python") or "python"


def tick(mode: str = "interactive") -> int:
    from personal_harness.progress import Progress, clear_state

    if os.environ.get("PERSONAL_HARNESS_SCHEDULED") == "1" and mode == "interactive":
        mode = "quiet"
    progress = Progress(mode)
    started = time.time()
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run_id = uuid.uuid4().hex[:12]
    progress.stage("Personal Harness started")
    lock = _lock()
    if lock is None:
        summary = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duration_ms": int((time.time() - started) * 1000),
            "status": "skipped_locked",
            "exit_code": 0,
        }
        append_tick_log(summary)
        progress.stage("LOCKED")
        if mode != "quiet":
            print(json.dumps(summary, ensure_ascii=False), flush=True)
        return 0
    status = "success"
    exit_code = 0
    err = ""
    trace = ""
    summary = {"run_id": run_id, "started_at": started_at, "status": status}
    try:
        from personal_harness.learn import learn_github, learn_local, save_inventory
        from personal_harness.paths import db_path
        from personal_harness.render import checkpoint, print_report, sync
        from personal_harness.store import Store
        from personal_harness.inventory import collect_inventory

        progress.stage("Loading configuration")
        progress.stage("Checking database")
        store = Store(db_path())
        try:
            progress.stage("Discovering agent transcripts")
            inventory = collect_inventory()
            save_inventory(store, inventory)
            checkpoint(store, "discover", {"agents": len(inventory.get("agents") or {}), "files": inventory.get("file_count", 0)})
            agents = inventory.get("agents") or {}
            for name in ("cursor", "grok", "codex", "claude", "gemini", "copilot", "antigravity"):
                if name == "antigravity":
                    from personal_harness.scan import agent_home

                    root = agent_home() / ".gemini" / "antigravity"
                    eligible = sum(
                        1
                        for item in inventory.get("files") or []
                        if item.get("kind") == "conversation"
                        and item.get("status") == "eligible"
                        and "antigravity" in str(item.get("path") or "").lower()
                    )
                    if not root.exists():
                        progress.line("[antigravity] source không tồn tại")
                    elif not eligible:
                        progress.line("[antigravity] không có transcript hỗ trợ")
                    else:
                        progress.line(f"[antigravity] {eligible} files eligible")
                    continue
                info = agents.get(name) or {}
                if not info.get("present"):
                    progress.line(f"[{name}] source không tồn tại")
                elif not (info.get("eligible") or 0):
                    progress.line(f"[{name}] không có transcript hỗ trợ")
                else:
                    progress.line(f"[{name}] {info.get('eligible', 0)} files eligible")
            progress.stage("Parsing and learning")
            local = learn_local(store, full=False, inventory=inventory, progress=progress)
            checkpoint(store, "learn-local", {k: local.get(k) for k in ("parsed", "skipped", "errors", "new", "modified", "unchanged")})
            progress.stage("Deduplicating messages")
            progress.stage("Extracting evidence")
            github = {"skipped": True}
            stamp_path = harness_home() / "data" / "stamps.json"
            stamps = {}
            if stamp_path.exists():
                stamps = json.loads(stamp_path.read_text(encoding="utf-8"))
            if time.time() - float(stamps.get("github") or 0) > 20 * 3600:
                try:
                    github = learn_github(store)
                    stamps["github"] = time.time()
                    checkpoint(store, "learn-github", github)
                except Exception as exc:
                    store.con.rollback()
                    github = {"error": type(exc).__name__}
                    status = "partial_failure"
                    err = f"github:{type(exc).__name__}"
            from personal_harness.knowledge import index_knowledge
            from personal_harness.observe import classify_hits, observe_inbox

            docs = index_knowledge()
            from personal_harness.context import write_context
            from personal_harness.paths import load_config

            inbox = observe_inbox()
            classes = classify_hits(store)
            from personal_harness.discovery import maybe_discover

            maybe_discover(store, inserted=int(local.get("messages_inserted") or 0))
            progress.stage("Updating reports")
            print_report(store, quiet=(mode == "quiet"))
            checkpoint(store, "report", {"home": str(harness_home())})
            changed = local.get("parsed", 0) or not github.get("skipped")
            if changed:
                sync(store, dry_run=False)
            progress.stage("Syncing contexts")
            # Render sau sync để rule đã duyệt không làm tick sau ghi lại context.
            render_started = time.time()
            contexts_changed = 0
            contexts_unchanged = 0
            contexts_failed = 0
            contexts_considered = 0
            try:
                global_result = write_context(None, "", include_hint=False)
                contexts_considered += 1
                if global_result.get("cached"):
                    contexts_unchanged += 1
                else:
                    contexts_changed += 1
            except Exception:
                contexts_failed += 1
            for name, spec in (load_config().get("projects") or {}).items():
                roots = spec.get("roots") or []
                if not roots:
                    continue
                contexts_considered += 1
                try:
                    result = write_context(name, roots[0], include_hint=False)
                    if result.get("cached"):
                        contexts_unchanged += 1
                    else:
                        contexts_changed += 1
                except Exception:
                    contexts_failed += 1
            render_duration_ms = int((time.time() - render_started) * 1000)
            stamp_path.write_text(json.dumps(stamps), encoding="utf-8")
            if local.get("errors"):
                status = "partial_failure" if status == "success" else status
            elif not local.get("parsed"):
                status = "no_new_data" if status == "success" else status
            if status not in {"success", "no_new_data"}:
                exit_code = 1
            finished_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            summary = {
                "run_id": run_id,
                "started_at": started_at,
                "finished_at": finished_at,
                "duration_ms": int((time.time() - started) * 1000),
                "sources": {
                    name: {
                        "eligible": (info or {}).get("eligible", 0),
                        "present": (info or {}).get("present", False),
                    }
                    for name, info in (inventory.get("agents") or {}).items()
                },
                "files_discovered": inventory.get("file_count", 0),
                "files_new": local.get("new", 0),
                "files_modified": local.get("modified", 0),
                "files_unchanged": local.get("unchanged", 0),
                "files_failed": local.get("failed", local.get("errors", 0)),
                "files_hashed": local.get("files_hashed", 0),
                "bytes_read": local.get("bytes_read", 0),
                "messages_parsed": local.get("messages_parsed", 0),
                "messages_inserted": local.get("messages_inserted", 0),
                "messages_duplicate": (local.get("dedup") or {}).get("cross_source_duplicate", 0),
                "evidence_created": local.get("messages_inserted", 0),
                "candidates_updated": classes.get("patterns", 0),
                "contexts_considered": contexts_considered,
                "contexts_rendered": contexts_changed + contexts_unchanged,
                "contexts_changed": contexts_changed,
                "contexts_unchanged": contexts_unchanged,
                "contexts_failed": contexts_failed,
                "render_duration_ms": render_duration_ms,
                "docs": docs.get("sections", 0),
                "inbox": inbox,
                "class": classes.get("counts", {}),
                "github": github.get("reviewer_comments", "bỏ") if "error" not in github else github,
                "status": status,
                "exit_code": exit_code,
            }
            store.con.execute(
                """
                INSERT OR REPLACE INTO tick_runs(run_id, started_at, finished_at, duration_ms, status, exit_code, summary_json)
                VALUES(?,?,?,?,?,?,?)
                """,
                (
                    run_id,
                    started_at,
                    finished_at,
                    summary["duration_ms"],
                    status,
                    exit_code,
                    json.dumps(summary, ensure_ascii=False),
                ),
            )
            store.commit()
            store.meta_set("last_tick_at", finished_at)
            duration_ms = summary["duration_ms"]
            if duration_ms > 180000:
                progress.line("Cảnh báo: tick vượt 180 giây.")
            progress.summary(
                [
                    ("Files discovered", summary["files_discovered"]),
                    ("Files unchanged", summary["files_unchanged"]),
                    ("Files new", summary["files_new"]),
                    ("Files modified", summary["files_modified"]),
                    ("Messages parsed", summary.get("messages_parsed", 0)),
                    ("Messages inserted", summary["messages_inserted"]),
                    ("Messages duplicate", summary["messages_duplicate"]),
                    ("Evidence created", summary.get("evidence_created", 0)),
                    ("Candidates updated", summary.get("candidates_updated", 0)),
                    ("Contexts changed", summary["contexts_changed"]),
                    ("Errors", summary["files_failed"]),
                    ("Duration", f"{duration_ms} ms"),
                    ("Status", status.upper()),
                ]
            )
            clear_state()
        finally:
            store.close()
    except Exception as exc:
        import traceback

        status = "failed"
        exit_code = 1
        err = type(exc).__name__
        trace = traceback.format_exc()
        summary = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duration_ms": int((time.time() - started) * 1000),
            "status": status,
            "exit_code": exit_code,
            "error": err,
        }
        try:
            from personal_harness.paths import db_path
            from personal_harness.store import Store

            store = Store(db_path())
            store.con.execute(
                """
                INSERT OR REPLACE INTO tick_runs(run_id, started_at, finished_at, duration_ms, status, exit_code, summary_json)
                VALUES(?,?,?,?,?,?,?)
                """,
                (
                    run_id,
                    started_at,
                    summary["finished_at"],
                    summary["duration_ms"],
                    status,
                    exit_code,
                    json.dumps(summary, ensure_ascii=False),
                ),
            )
            store.commit()
            store.close()
        except Exception:
            pass
        progress.line(f"FAILED {err}")
    finally:
        lock.unlink(missing_ok=True)
        append_tick_log(summary, err, trace if err else "")
    if mode != "quiet":
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    elif err:
        progress.line(f"FAILED {err}")
    return exit_code


def refresh_instructions() -> list[str]:
    """Chèn lại khối quy tắc cá nhân. Không đụng dòng người dùng viết bên ngoài khối."""
    text = l1_text()
    written = []
    for path in (Path.home() / ".codex" / "AGENTS.md", Path.home() / ".gemini" / "GEMINI.md"):
        if not path.exists():
            continue
        path.write_text(splice_block(path.read_text(encoding="utf-8"), text), encoding="utf-8")
        written.append(str(path))
    rule = Path.home() / ".cursor" / "rules" / "personal-harness.mdc"
    if rule.exists():
        rule.write_text("---\nalwaysApply: true\n---\n" + text, encoding="utf-8")
        written.append(str(rule))
    claude_md = Path.home() / ".claude" / "CLAUDE.md"
    if claude_md.exists():
        claude_md.write_text(splice_block(claude_md.read_text(encoding="utf-8"), text), encoding="utf-8")
        written.append(str(claude_md))
    return written


def claude_hook_command() -> str:
    node = (shutil.which("node") or "node").replace("\\", "/")
    script = (harness_home() / "shell" / "claude-session.js").as_posix()
    return f'"{node}" "{script}"'


def _our_claude_hook(entry: dict) -> bool:
    return any(CLAUDE_HOOK in str(item.get("command") or "") for item in entry.get("hooks") or [])


def merge_claude_hooks(settings: dict, command: str) -> dict:
    hooks = settings.setdefault("hooks", {})
    kept = [item for item in hooks.get("SessionStart") or [] if not _our_claude_hook(item)]
    kept.append({"hooks": [{"type": "command", "command": command, "timeout": 10}]})
    hooks["SessionStart"] = kept
    return settings


def drop_claude_hooks(settings: dict) -> dict:
    hooks = settings.get("hooks") or {}
    if "SessionStart" in hooks:
        kept = [item for item in hooks["SessionStart"] if not _our_claude_hook(item)]
        if kept:
            hooks["SessionStart"] = kept
        else:
            hooks.pop("SessionStart", None)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    return settings


def install_claude() -> list[str]:
    """Chèn L1 vào CLAUDE.md và hook SessionStart. Giữ nguyên phần cài đặt khác."""
    done = []
    claude_md = Path.home() / ".claude" / "CLAUDE.md"
    _write_managed(claude_md, l1_text(), "<!-- BEGIN personal-harness -->", "<!-- END personal-harness -->")
    done.append(str(claude_md))
    settings_path = Path.home() / ".claude" / "settings.json"
    _backup(settings_path)
    current = {}
    if settings_path.exists():
        current = json.loads(settings_path.read_text(encoding="utf-8"))
    merge_claude_hooks(current, claude_hook_command())
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    done.append(str(settings_path))
    return done


def remove_claude() -> list[str]:
    done = []
    claude_md = Path.home() / ".claude" / "CLAUDE.md"
    if claude_md.exists():
        text = strip_block(claude_md.read_text(encoding="utf-8")).strip()
        if text:
            claude_md.write_text(text + "\n", encoding="utf-8")
        else:
            claude_md.unlink()
        done.append(str(claude_md))
    settings_path = Path.home() / ".claude" / "settings.json"
    if settings_path.exists():
        current = json.loads(settings_path.read_text(encoding="utf-8"))
        drop_claude_hooks(current)
        settings_path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        done.append(str(settings_path))
    return done


def print_launch(agent: str, cwd: str, user_args: list[str]):
    print(json.dumps(launch_plan(agent, cwd, user_args), ensure_ascii=False))
