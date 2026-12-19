import json
import os
import shutil
import subprocess
import time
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
    script.write_text(
        f"Set-Location '{harness_home()}'\n& '{shutil.which('python') or 'python'}' -m personal_harness tick\n",
        encoding="utf-8",
    )
    command = f'powershell.exe -NoProfile -WindowStyle Hidden -File "{script}"'
    proc = subprocess.run(
        ["schtasks", "/create", "/tn", TASK_NAME, "/sc", "minute", "/mo", "30", "/f", "/rl", "LIMITED", "/tr", command],
        capture_output=True,
        text=True,
        check=False,
    )
    return (proc.stdout or proc.stderr or "").strip()


def _lock():
    path = harness_home() / "data" / "tick.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        age = time.time() - path.stat().st_mtime
        if age < 45 * 60:
            return None
        path.unlink()
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return path


def tick() -> str:
    lock = _lock()
    if lock is None:
        return "bỏ qua vì đang có tick khác"
    try:
        from personal_harness.learn import learn_github, learn_local
        from personal_harness.paths import db_path
        from personal_harness.render import sync
        from personal_harness.store import Store

        store = Store(db_path())
        try:
            local = learn_local(store, full=False)
            github = {"skipped": True}
            stamp_path = harness_home() / "data" / "stamps.json"
            stamps = {}
            if stamp_path.exists():
                stamps = json.loads(stamp_path.read_text(encoding="utf-8"))
            if time.time() - float(stamps.get("github") or 0) > 20 * 3600:
                github = learn_github(store)
                stamps["github"] = time.time()
            from personal_harness.knowledge import index_knowledge
            from personal_harness.observe import classify_hits, observe_inbox

            docs = index_knowledge()
            from personal_harness.context import write_context
            from personal_harness.paths import load_config

            for name, spec in (load_config().get("projects") or {}).items():
                roots = spec.get("roots") or []
                if roots:
                    write_context(name, roots[0])
            inbox = observe_inbox()
            classes = classify_hits(store)
            changed = local.get("parsed", 0) or not github.get("skipped")
            if changed:
                sync(store, dry_run=False)
            stamp_path.write_text(json.dumps(stamps), encoding="utf-8")
            return (
                f"local={local.get('parsed', 0)} github={github.get('reviewer_comments', 'bỏ')} "
                f"docs={docs.get('sections', 0)} inbox={inbox} class={classes.get('counts', {})}"
            )
        finally:
            store.close()
    finally:
        lock.unlink(missing_ok=True)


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
