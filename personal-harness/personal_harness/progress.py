"""Hiển thị tiến trình tick. Không in nội dung hội thoại."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from personal_harness.paths import harness_home


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


class Progress:
    def __init__(self, mode: str = "interactive"):
        self.mode = mode if mode in {"interactive", "verbose", "quiet"} else "interactive"

    def stage(self, text: str):
        self._write_state(text)
        if self.mode == "quiet":
            return
        self._emit(f"[{_now()}] {text}")

    def line(self, text: str):
        if self.mode == "quiet":
            return
        self._emit(text)

    def verbose(self, text: str):
        if self.mode != "verbose":
            return
        self._emit(text)

    def summary(self, rows: list[tuple[str, object]]):
        if self.mode == "quiet":
            return
        self._emit("")
        self._emit("SUMMARY")
        for key, value in rows:
            self._emit(f"{key}: {value}")

    def _emit(self, text: str):
        stream = sys.stdout
        if stream is None:
            return
        stream.write(text + "\n")
        stream.flush()

    def _write_state(self, stage: str):
        path = harness_home() / "data" / "tick-state.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"stage": stage, "at": datetime.now().isoformat(timespec="seconds"), "mode": self.mode}
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def read_state() -> dict:
    path = harness_home() / "data" / "tick-state.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def clear_state():
    path = harness_home() / "data" / "tick-state.json"
    if path.exists():
        path.write_text(json.dumps({"stage": "SUCCESS", "at": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
