import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from personal_harness.paths import harness_home, load_config

L1_LIMIT = 3500
L2_LIMIT = 6000
BEGIN = "<!-- BEGIN personal-harness -->"
END = "<!-- END personal-harness -->"


def project_for(cwd: str) -> str | None:
    config = load_config()
    current = Path(cwd).resolve()
    best = None
    best_len = -1
    for name, spec in (config.get("projects") or {}).items():
        for root in spec.get("roots") or []:
            try:
                root_path = Path(root).resolve()
            except OSError:
                continue
            if current == root_path or root_path in current.parents:
                if len(str(root_path)) > best_len:
                    best = name
                    best_len = len(str(root_path))
    return best


def _prefs() -> list[str]:
    path = harness_home() / "memory" / "preferences.jsonl"
    if not path.exists():
        return []
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        item = json.loads(raw)
        if item.get("status") == "promoted" and item.get("scope") in {"personal", ""}:
            lines.append(f"- {item['rule']}")
    return lines


def cli_entry() -> str:
    import shutil

    py = shutil.which("python") or "python"
    return f"{Path(py).as_posix()} {(harness_home() / 'harness.py').as_posix()}"


def l1_text() -> str:
    from personal_harness.observe import accepted_lines

    body = "\n".join(_prefs() + [f"- {line}" for line in accepted_lines()]) or "- Giữ diff nhỏ và không thêm việc ngoài yêu cầu."
    text = (
        "Quy tắc cá nhân đã được xác nhận. Không áp quy tắc của repo khác.\n"
        "Không tiếp tục task cũ nếu người dùng chưa yêu cầu.\n"
        "Rule trong context của phiên này đã được nạp. Không cần chạy Python để nhận chúng.\n"
        "Nếu cwd thuộc một repo đã nạp trong personal-harness, chỉ đọc "
        f"{(harness_home() / 'data' / 'generated').as_posix()}/<tên repo>/context.md của đúng repo đó.\n"
        f"{body}\n"
    )
    if len(text) > L1_LIMIT:
        return text + "\n[L1 vượt ngân sách; giữ nguyên rule đã approve.]\n"
    return text


def l2_text(project: str | None) -> str:
    if not project:
        return ""
    spec = (load_config().get("projects") or {}).get(project) or {}
    rel = spec.get("l2")
    if not rel:
        return ""
    path = harness_home() / rel
    if not path.exists():
        return ""
    body = path.read_text(encoding="utf-8").strip()
    extra = ""
    if project == "RailwayPatrol":
        extra = "Checklist này đã nằm trong context. Nếu Python chạy được, trước khi báo xong hãy chạy preflight, tối đa 2 vòng.\n"
    from personal_harness.discovery import approved_project_rules

    project_rules = approved_project_rules(project)
    rule_block = ("\n".join(project_rules) + "\n") if project_rules else ""
    text = (
        f"Ngữ cảnh dự án {project}. Không dùng cho repo khác.\n"
        f"{extra}"
        f"{rule_block}"
        f"{body}\n"
    )
    if len(text) > L2_LIMIT:
        return text[:L2_LIMIT] + "\n[L2 vượt ngân sách ký tự; không cắt rule đã approve ở L1.]\n"
    return text


_TOPICS = (
    ("Chiều đi và chiều về", ("chiều đi", "chiều về")),
    ("Ngưỡng vượt tốc", ("tốc độ", "quá tốc", "vượt tốc")),
    ("Lý trình", ("lý trình",)),
    ("Vẽ bản đồ", ("vạch", "polyline")),
    ("Loa theo công ty", ("loa", "công ty")),
)


def document_map(db: Path | None = None) -> str:
    """Bản đồ mục rút từ chỉ mục. Không chép nội dung 154 section."""
    from personal_harness.knowledge import connect, knowledge_db

    db = db or knowledge_db()
    if not db.exists():
        return "Chưa có chỉ mục tài liệu."
    con = connect(db)
    try:
        rows = [(row["heading"] or "", row["path"] or "") for row in con.execute("SELECT heading, path FROM docs")]
    finally:
        con.close()
    lines = []
    for label, words in _TOPICS:
        best = None
        best_rank = (0, 0)
        for heading, path in rows:
            score = sum(1 for word in words if word in heading.lower())
            if not score:
                continue
            numbered = 1 if heading[:1].isdigit() else 0
            rank = (score, numbered, 1 if path.lower().endswith("gps.md") else 0)
            if rank > best_rank:
                best = (heading, path)
                best_rank = rank
        if best:
            lines.append(f"- {label} → {Path(best[1]).as_posix()} § {best[0]}")
    return "\n".join(lines) if lines else "Chưa khớp mục nào."


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _generated_dir(project: str | None) -> Path:
    root = harness_home() / "data" / "generated"
    return root / project if project else root


def _l3_refs(project: str | None) -> str:
    if not project:
        return ""
    home = harness_home()
    refs = []
    overview = home / "projects" / project
    if overview.exists():
        refs.append(f"- L3 project docs: {overview.as_posix()}")
    dk = home.parent / "developer_knowledge" / "PROJECT_PROFILES" / f"{project}.md"
    if dk.exists():
        refs.append(f"- L3 developer_knowledge: {dk.as_posix()}")
    if not refs:
        return "L3: chưa có tài liệu chi tiết cho repo này."
    return "L3 tham chiếu, không copy nội dung:\n" + "\n".join(refs)


def project_context(project: str | None, hint: str, doc_map: str) -> str:
    parts = [l1_text().rstrip()]
    if project and l2_text(project):
        parts.append(l2_text(project).rstrip())
        if doc_map:
            parts.append(
                "Bản đồ tài liệu đã nằm trong context. Khi hỏi nghiệp vụ, nêu đúng mục được trỏ. Không tìm file cùng tên trong repo.\n"
                + doc_map
            )
        parts.append(_l3_refs(project))
    elif project:
        parts.append(f"Repo {project} chưa có overview L2. Không dùng tài liệu RailwayPatrol.")
        parts.append(_l3_refs(project))
    if hint:
        parts.append(hint)
    return "\n\n".join(parts).strip() + "\n"


def handoff_hint(project: str | None, cwd: str, snap: dict | None = None) -> str:
    path = harness_home() / "data" / "handoff" / f"{project or 'global'}.json"
    if not path.exists():
        return ""
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return ""
    snap = snap if snap is not None else git_snapshot(cwd)
    age = time.time() - path.stat().st_mtime
    lines = []
    if age < 90 and old.get("cwd") == cwd:
        lines.append("Vừa có phiên cùng thư mục. Không gộp hai task.")
    if old.get("branch") and snap.get("branch") and old["branch"] != snap["branch"]:
        lines.append(f"Branch phiên trước là {old['branch']}, hiện tại {snap['branch']}. Bỏ task cũ.")
    else:
        dirty = old.get("dirty") or []
        note = (old.get("note") or "").strip()
        if dirty or note:
            shown = ", ".join(dirty[:8])
            lines.append(
                f"Phiên trước branch {old.get('branch') or '?'} file đang sửa: {shown or 'không'}. "
                f"Ghi chú: {note or 'không'}. Không tự làm tiếp."
            )
    return "\n".join(lines)


def _ensure_global() -> Path:
    path = _generated_dir(None) / "global.md"
    body = l1_text()
    if not path.exists() or path.read_text(encoding="utf-8") != body:
        _atomic_write(path, body)
    return path


def write_context(project: str | None, cwd: str = "", snap: dict | None = None, include_hint: bool = True) -> dict[str, Path]:
    hint = handoff_hint(project, cwd, snap) if cwd and include_hint else ""
    doc_map = document_map() if project == "RailwayPatrol" else ""
    body = project_context(project, hint, doc_map)
    folder = _generated_dir(project)
    target = folder / ("context.md" if project else "global.md")
    index = folder / "business-index.md"
    digest = hashlib.sha1(body.encode("utf-8")).hexdigest()
    stamp = folder / "stamp.json"
    cached = False
    if stamp.exists() and target.exists():
        try:
            old = json.loads(stamp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = {}
        cached = old.get("digest") == digest and target.read_text(encoding="utf-8") == body
    if not cached:
        _atomic_write(target, body)
        if project == "RailwayPatrol":
            _atomic_write(index, doc_map + "\n")
        elif project and index.exists():
            index.unlink()
        _atomic_write(stamp, json.dumps({"digest": digest}, ensure_ascii=False))
    global_path = target if not project else _ensure_global()
    return {"l1": global_path if not project else global_path, "l2": target, "cached": cached}


def fit_rules(text: str, limit: int = 12000) -> str:
    if len(text) <= limit:
        return text
    cut = text.rfind("\n", 0, limit)
    return text[:cut] if cut > 0 else text[:limit]


def git_snapshot(cwd: str) -> dict:
    try:
        proc = subprocess.run(
            ["git", "-C", cwd, "status", "--porcelain=v2", "--branch"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"branch": "", "head": "", "dirty": []}
    if proc.returncode != 0:
        return {"branch": "", "head": "", "dirty": []}
    branch = ""
    head = ""
    dirty = []
    for line in proc.stdout.splitlines():
        if line.startswith("# branch.head "):
            branch = line.split(" ", 2)[2]
        elif line.startswith("# branch.oid "):
            head = line.split(" ", 2)[2][:7]
        elif line.startswith("? "):
            dirty.append(line[2:])
        elif line.startswith("1 "):
            dirty.append(line.split(" ", 8)[-1])
    return {"branch": branch, "head": head, "dirty": dirty[:30]}


def write_handoff(cwd: str, project: str | None, snap: dict | None = None) -> Path:
    folder = harness_home() / "data" / "handoff"
    folder.mkdir(parents=True, exist_ok=True)
    snap = snap if snap is not None else git_snapshot(cwd)
    previous = folder / f"{project or 'global'}.json"
    stale = ""
    if previous.exists():
        old = json.loads(previous.read_text(encoding="utf-8"))
        if old.get("branch") and snap.get("branch") and old["branch"] != snap["branch"]:
            stale = old["branch"]
    note_path = folder / f"{project or 'global'}.note"
    note = note_path.read_text(encoding="utf-8").strip()[:500] if note_path.exists() else ""
    payload = {
        "cwd": cwd,
        "project": project,
        "stale_branch": stale,
        "note": note,
        "objective": note,
        "pending": snap.get("dirty") or [],
        **snap,
    }
    previous.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return previous


def launch_plan(agent: str, cwd: str, user_args: list[str]) -> dict:
    project = project_for(cwd)
    snap = git_snapshot(cwd)
    files = write_context(project, cwd, snap)
    write_handoff(cwd, project, snap)
    extra: list[str] = []
    path = files.get("l2")
    if path and path.exists():
        if agent == "codex":
            extra = ["-c", f'model_instructions_file="{path.as_posix()}"']
        elif agent == "grok":
            extra = ["--rules", fit_rules(path.read_text(encoding="utf-8"))]
    return {
        "project": project,
        "extra": extra,
        "follow": _follow(user_args),
    }


def _follow(user_args: list[str]) -> bool:
    if not user_args:
        return True
    head = user_args[0]
    if head in {"--help", "--version", "-h", "-V", "help", "debug", "features", "login", "logout", "update", "mcp", "plugin", "doctor", "completion"}:
        return False
    return True


def splice_block(text: str, block: str, begin: str = BEGIN, end: str = END) -> str:
    import re

    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end) + r"\n?", re.S)
    chunk = f"{begin}\n{block.rstrip()}\n{end}\n"
    if pattern.search(text):
        return pattern.sub(chunk, text, count=1)
    if text and not text.endswith("\n"):
        text += "\n"
    return text + chunk


def strip_block(text: str, begin: str = BEGIN, end: str = END) -> str:
    import re

    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end) + r"\n?", re.S)
    return pattern.sub("", text)


QA_HINTS = (
    ("SPD-08", ("speed", "overspeed", "tocdo")),
    ("DIR-02", ("direction", "historymap")),
    ("DIR-04", ("direction", "historymap")),
    ("CACHE-07", ("cache",)),
    ("KM-01", ("mileage", "/km")),
)


def preflight_findings(diff: str) -> list[str]:
    findings = []
    lowered_paths = "\n".join(
        line.lower() for line in diff.splitlines() if line.startswith("diff --git")
    )
    if "composer.json" in diff and "\n+" in diff and '"require"' in diff:
        findings.append("Diff đụng composer.json. Chỉ thêm dependency khi yêu cầu cho phép.")
    lowered = diff.lower()
    if "config/app.php" in lowered and ("cooldown" in lowered or "alert" in lowered):
        findings.append("Cấu hình cảnh báo trong config/app.php phải là giá trị khởi tạo. Giá trị theo công ty nằm ở DB.")
    if any(token in lowered for token in ("historymap", "gps")) and ("::all(" in lowered or "->get();" in lowered):
        findings.append("Diff bản đồ/GPS có dấu hiệu lấy toàn bộ dòng. Kiểm tra có thể tính phần thay đổi hay không.")
    hinted = [code for code, keys in QA_HINTS if any(key in lowered_paths for key in keys)]
    if hinted:
        findings.append("STAGING_REQUIRED, không tự chạy: " + ", ".join(hinted))
    findings.extend(whitespace_findings(diff))
    findings.extend(scope_findings(diff))
    return findings


def whitespace_findings(diff: str) -> list[str]:
    count = 0
    for line in diff.splitlines():
        if line.startswith("+") and not line.startswith("+++") and (line.endswith(" ") or line.endswith("\t")):
            count += 1
    if not count:
        return []
    return [f"Có {count} dòng thêm bị khoảng trắng cuối dòng."]


def scope_findings(diff: str) -> list[str]:
    added = sum(1 for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++"))
    if added > 400:
        return [f"Diff thêm {added} dòng. Kiểm tra lại phạm vi trước khi gửi."]
    return []
