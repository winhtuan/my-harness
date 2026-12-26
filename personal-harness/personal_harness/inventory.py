"""Inventory filesystem dùng chung cho discover, learn và report."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from personal_harness.scan import agent_roots, is_secret, walk_agent

MAX_CONVERSATION_BYTES = 80_000_000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def file_hash(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def collect_inventory() -> dict:
    """Quét một lần. Không đọc nội dung hội thoại."""
    agents = {}
    files = []
    for agent, root in agent_roots():
        info = {
            "present": root.exists(),
            "root": str(root),
            "kinds": {},
            "bytes": {},
            "conversation_files": 0,
            "eligible": 0,
            "excluded": 0,
            "unsupported": 0,
        }
        if not root.exists():
            agents[agent] = info
            continue
        kinds: dict[str, int] = {}
        sizes: dict[str, int] = {}
        mtimes = []
        for path, kind, size, mtime, mtime_ns, file_id in walk_agent(root):
            status = "discovered"
            note = ""
            if kind == "secret" or is_secret(path):
                status = "excluded"
                info["excluded"] += 1
            elif kind == "conversation":
                if size > MAX_CONVERSATION_BYTES:
                    status = "unsupported"
                    note = "file quá lớn"
                    info["unsupported"] += 1
                elif path.name.lower().endswith(".jsonl.zst") and path.with_name(path.name[:-4]).exists():
                    status = "excluded"
                    note = "trùng bản jsonl"
                    info["excluded"] += 1
                else:
                    status = "eligible"
                    info["eligible"] += 1
                    mtimes.append(mtime)
            kinds[kind] = kinds.get(kind, 0) + 1
            sizes[kind] = sizes.get(kind, 0) + size
            files.append(
                {
                    "path": str(path),
                    "agent": agent,
                    "kind": kind,
                    "size": size,
                    "mtime": mtime,
                    "mtime_ns": mtime_ns,
                    "file_id": file_id,
                    "status": status,
                    "note": note,
                }
            )
        info["kinds"] = kinds
        info["bytes"] = sizes
        info["conversation_files"] = kinds.get("conversation", 0)
        if mtimes:
            info["mtime_min"] = min(mtimes)
            info["mtime_max"] = max(mtimes)
        agents[agent] = info
    return {
        "at": _now(),
        "home": str(Path.home()),
        "agents": agents,
        "files": files,
        "file_count": len(files),
        "eligible": sum(1 for item in files if item["status"] == "eligible"),
    }


def conversation_files(inventory: dict) -> list[dict]:
    return [item for item in inventory.get("files") or [] if item.get("kind") == "conversation"]
