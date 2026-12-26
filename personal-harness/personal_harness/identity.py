"""Nhận diện repo từ path hiện tại, alias lịch sử và tên thư mục workspace."""

from __future__ import annotations

import os
import re
from pathlib import Path

from personal_harness.paths import load_config

_SLUG = re.compile(r"[^a-z0-9]+")


def slug_key(text: str) -> str:
    return _SLUG.sub("-", (text or "").lower()).strip("-")


def encode_workspace(path: str) -> str:
    raw = (path or "").replace("/", "\\").strip()
    if len(raw) >= 2 and raw[1] == ":":
        raw = raw[0] + raw[2:]
    return slug_key(raw.replace("\\", "-").replace("_", "-"))


def _norm(path: str) -> str:
    text = os.path.normpath(path or "")
    if os.name == "nt":
        return text.casefold()
    return text


def _aliases_of(spec: dict) -> list[str]:
    values = []
    for key in ("roots", "aliases"):
        for item in spec.get(key) or []:
            if item:
                values.append(str(item))
    return values


def project_index(config: dict | None = None) -> list[tuple[str, str, str]]:
    """Mỗi dòng: tên repo, path chuẩn hoá, slug workspace."""
    config = config if config is not None else load_config()
    rows = []
    for name, spec in (config.get("projects") or {}).items():
        for raw in _aliases_of(spec or {}):
            rows.append((name, _norm(raw), encode_workspace(raw)))
            rewritten = _rewrite_user(raw)
            if rewritten != raw:
                rows.append((name, _norm(rewritten), encode_workspace(rewritten)))
    rows.sort(key=lambda item: len(item[1]), reverse=True)
    return rows


def workspace_token(source_path: str) -> str:
    parts = Path(source_path).parts
    lower = [part.lower() for part in parts]
    if "projects" in lower:
        index = lower.index("projects")
        if index + 1 < len(parts):
            return parts[index + 1]
    return ""


MAPPING_VERSION = "map-2"


def _rewrite_user(path: str) -> str:
    text = path or ""
    return (
        text.replace("C:\\Users\\winhtuan", "C:\\Users\\huuth")
        .replace("C:/Users/winhtuan", "C:/Users/huuth")
        .replace("c:\\users\\winhtuan", "C:\\Users\\huuth")
    )


def _match_root(candidate: str, index: list[tuple[str, str, str]]) -> str:
    if not candidate:
        return ""
    current = _norm(_rewrite_user(candidate))
    hits = []
    for name, root, _slug in index:
        if current == root or current.startswith(root + os.sep) or current.startswith(root + "/"):
            hits.append(name)
    unique = list(dict.fromkeys(hits))
    return unique[0] if len(unique) == 1 else ""


def resolve_mapping(
    source_path: str,
    cwd: str = "",
    config: dict | None = None,
    parent_project: str = "",
) -> dict:
    """Map repo khi có bằng chứng. Không đoán theo tên folder hay nội dung câu."""
    config = config if config is not None else load_config()
    names = set((config.get("projects") or {}).keys())
    index = project_index(config)
    token = workspace_token(source_path)
    token_key = slug_key(token)
    original = token
    lowered = (source_path or "").replace("/", "\\").lower()

    def result(project: str, method: str, status: str, confidence: str, reason: str) -> dict:
        return {
            "project": project,
            "original_project": original,
            "mapping_method": method,
            "mapping_status": status,
            "mapping_confidence": confidence,
            "mapping_version": MAPPING_VERSION,
            "reason": reason,
        }

    if "scratch-workspaces" in lowered or "scratch-workspace" in token_key:
        return result("", "scratch", "not_applicable", "high", "workspace tạm, không thuộc repo")
    cwd_l = (cwd or "").replace("/", "\\").lower()
    if "\\documents\\codex\\" in cwd_l or "\\.codex\\.chatgpt-projects\\" in cwd_l:
        return result("", "codex_general", "not_applicable", "high", "cwd Codex không thuộc repo đã cấu hình")
    if "subagents" in [part.lower() for part in Path(source_path).parts] and parent_project in names:
        return result(parent_project, "parent_session", "verified", "high", "subagent kế thừa repo parent đã xác minh")

    if cwd:
        named = _match_root(cwd, index)
        if named:
            return result(named, "cwd_root", "verified", "high", "cwd nằm trong root/alias đã cấu hình")
        rewritten = _match_root(_rewrite_user(cwd), index)
        if rewritten:
            return result(rewritten, "historical_user", "verified", "high", "cwd user cũ khớp alias sau khi đổi username")
        if "\\.codex\\" in lowered or "/.codex/" in (source_path or "").replace("\\", "/").lower():
            return result("", "cwd_unmatched", "unmapped", "low", "có cwd nhưng không khớp root/alias đã cấu hình")

    if token_key:
        exact = list(dict.fromkeys(name for name, _root, slug in index if slug and slug == token_key))
        if len(exact) == 1:
            return result(exact[0], "encoded_workspace", "verified", "high", "slug workspace khớp đúng một root/alias")
        if len(exact) > 1:
            return result(token, "encoded_workspace", "ambiguous", "low", "slug khớp nhiều repo")
        prefix = list(dict.fromkeys(name for name, _root, slug in index if slug and slug.startswith(token_key + "-")))
        if len(prefix) > 1:
            return result(token, "encoded_workspace", "ambiguous", "low", "token là thư mục cha của nhiều repo")
        if token in names:
            return result(token, "config_name", "verified", "medium", "token trùng tên repo trong config")

    named = _match_root(source_path, index)
    if named:
        return result(named, "source_path", "verified", "medium", "đường dẫn nguồn chứa root/alias")

    if token:
        return result(token, "workspace_token", "unmapped", "low", "có workspace nhưng chưa có root/alias khớp")
    if "\\.codex\\" in lowered or "/.codex/" in (source_path or "").replace("\\", "/").lower():
        return result("", "missing_cwd", "unmapped", "low", "Codex không có cwd; file lịch sử có thể đã mất")
    return result("", "missing_metadata", "unmapped", "low", "không có workspace/cwd")


def canonical_project(source_path: str, cwd: str = "", config: dict | None = None) -> str:
    """Trả tên repo đã map. Unmapped giữ token workspace, không bịa repo."""
    mapped = resolve_mapping(source_path, cwd=cwd, config=config)
    if mapped["mapping_status"] == "verified":
        return mapped["project"]
    if mapped["mapping_status"] == "not_applicable":
        return ""
    return mapped["project"] or workspace_token(source_path)


def unmapped_project(project: str, config: dict | None = None) -> bool:
    if not project:
        return True
    names = set(((config or load_config()).get("projects") or {}).keys())
    return project not in names
