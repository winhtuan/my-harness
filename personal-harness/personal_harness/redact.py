import re

_SECRET = re.compile(
    r"(?i)("
    r"gho_[A-Za-z0-9_]+|"
    r"ghp_[A-Za-z0-9_]+|"
    r"github_pat_[A-Za-z0-9_]+|"
    r"sk-[A-Za-z0-9_\-]{10,}|"
    r"bearer\s+[A-Za-z0-9\-._]+|"
    r"(api[_-]?key|token|password|secret)\s*[:=]\s*\S+"
    r")"
)


def redact(text: str) -> str:
    if not text:
        return ""
    return _SECRET.sub("[REDACTED]", text)
