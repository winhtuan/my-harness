import json
import os
from pathlib import Path


def harness_home() -> Path:
    override = os.environ.get("PERSONAL_HARNESS_HOME")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[1]


def db_path() -> Path:
    return harness_home() / "data" / "personal.sqlite"


def load_config() -> dict:
    path = harness_home() / "config.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
