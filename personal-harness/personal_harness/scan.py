import os
from pathlib import Path

SKIP_DIRS = {
    "node_modules",
    "venv",
    "site-packages",
    ".git",
    "cache",
    "cacheddata",
    "code cache",
    "gpucache",
    "blob_storage",
    "extensions",
    "antigravity-browser-profile",
    "browser",
    "sandbox",
    ".sandbox",
    ".sandbox-bin",
    ".sandbox-secrets",
    "generated_images",
    "node-compile-cache",
    "__pycache__",
    "crashpad",
    "dawngraphitecache",
    "cachedextensionvsixs",
    "browser-screenshots",
    "downloads",
    "bin",
    "packages",
    "plugins",
    "backups",
    "shell-snapshots",
    "file-history",
    "paste-cache",
    "session-env",
    "runtime",
    "tmp",
    ".tmp",
    "process_manager",
    "app-server-daemon",
    "log",
    "browser_sandbox",
    "chunks",
}
SECRET_NAME = (
    "credential",
    "secret",
    "token",
    "cookie",
    "password",
    "oauth",
    ".pem",
    "id_rsa",
)
AGENT_DIRS = (
    ".grok",
    ".grokbot",
    ".hf-cli",
    ".agents",
    ".antigravity_cockpit",
    ".antigravity-ide",
    ".brandhub",
    ".claude",
    ".claude-mem",
    ".codeium",
    ".codex",
    ".copilot",
    ".cursor",
    ".cursor-agents",
    ".gemini",
)


def agent_home() -> Path:
    override = os.environ.get("PERSONAL_HARNESS_AGENT_HOME")
    if override:
        return Path(override)
    return Path.home()


def agent_roots() -> list[tuple[str, Path]]:
    home = agent_home()
    return [(name.lstrip("."), home / name) for name in AGENT_DIRS]


def is_secret(path: Path) -> bool:
    name = path.name.lower()
    return any(part in name for part in SECRET_NAME) or name.endswith(".key")


def is_conversation(path: Path) -> bool:
    name = path.name.lower()
    if name.endswith(".jsonl.zst"):
        zst = True
    elif name.endswith(".jsonl"):
        zst = False
    else:
        return False
    if "transcript_full" in name:
        return False
    parts = [part.lower() for part in path.parts]
    if name == "history.jsonl" and not zst:
        return True
    if "agent-transcripts" in parts:
        return True
    if name == "transcript.jsonl" and "logs" in parts:
        return True
    if name == "events.jsonl":
        # node_repl/events.jsonl là log tiến trình, không phải hội thoại.
        return "node_repl" not in parts and "log" not in parts
    if "sessions" in parts and any("codex" in part or "claude" in part or "copilot" in part for part in parts):
        return True
    if "projects" in parts and name.endswith(".jsonl"):
        return True
    return False


def kind_of(path: Path) -> str:
    if is_secret(path):
        return "secret"
    if is_conversation(path):
        return "conversation"
    name = path.name.lower()
    if name == "skill.md":
        return "skill"
    if name in {"agents.md", "claude.md", ".cursorrules"}:
        return "rule"
    if path.suffix.lower() in {".sqlite", ".db"}:
        return "sqlite"
    return ""


def walk_agent(root: Path):
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name.lower() not in SKIP_DIRS]
        for filename in filenames:
            path = Path(dirpath) / filename
            kind = kind_of(path)
            if not kind:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            yield path, kind, stat.st_size, stat.st_mtime, getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000)), str(getattr(stat, "st_ino", "") or "")
