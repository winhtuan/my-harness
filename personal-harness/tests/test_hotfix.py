import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from personal_harness.auto import tick
from personal_harness.learn import learn_local
from personal_harness.progress import Progress
from personal_harness.store import Store
from personal_harness.trace import trace_marker


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str = "s1") -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


class HotfixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.agent = Path(self.tmp.name) / "agent"
        self.home.mkdir()
        self.agent.mkdir()
        (self.home / "config.json").write_text(
            json.dumps({"projects": {"Alpha": {"roots": ["D:/work/Alpha"]}}}),
            encoding="utf-8",
        )
        self.old_home = os.environ.get("PERSONAL_HARNESS_HOME")
        self.old_agent = os.environ.get("PERSONAL_HARNESS_AGENT_HOME")
        os.environ["PERSONAL_HARNESS_HOME"] = str(self.home)
        os.environ["PERSONAL_HARNESS_AGENT_HOME"] = str(self.agent)
        self.store = Store(self.home / "data" / "personal.sqlite")

    def tearDown(self):
        self.store.close()
        if self.old_home is None:
            os.environ.pop("PERSONAL_HARNESS_HOME", None)
        else:
            os.environ["PERSONAL_HARNESS_HOME"] = self.old_home
        if self.old_agent is None:
            os.environ.pop("PERSONAL_HARNESS_AGENT_HOME", None)
        else:
            os.environ["PERSONAL_HARNESS_AGENT_HOME"] = self.old_agent
        self.tmp.cleanup()

    def cursor_file(self) -> Path:
        return self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "one.jsonl"

    def test_progress_flush_and_quiet(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            Progress("interactive").stage("Discovering agent transcripts")
        self.assertIn("Discovering agent transcripts", buf.getvalue())
        quiet = io.StringIO()
        with redirect_stdout(quiet):
            Progress("quiet").stage("Discovering agent transcripts")
        self.assertEqual(quiet.getvalue(), "")

    def test_interactive_tick_prints_progress(self):
        _write_jsonl(self.cursor_file(), [_user("xin chào")])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = tick("interactive")
        text = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Personal Harness started", text)
        self.assertIn("SUMMARY", text)
        self.assertIn("[cursor]", text)

    def test_scheduled_env_is_quiet(self):
        _write_jsonl(self.cursor_file(), [_user("nền")])
        os.environ["PERSONAL_HARNESS_SCHEDULED"] = "1"
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = tick("interactive")
            self.assertEqual(code, 0)
            self.assertNotIn("SUMMARY", buf.getvalue())
        finally:
            os.environ.pop("PERSONAL_HARNESS_SCHEDULED", None)

    def test_quiet_tick_hides_progress(self):
        _write_jsonl(self.cursor_file(), [_user("im lặng")])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = tick("quiet")
        self.assertEqual(code, 0)
        self.assertNotIn("SUMMARY", buf.getvalue())
        log = (self.home / "data" / "tick.log").read_text(encoding="utf-8")
        self.assertIn("messages_inserted", log)

    def test_second_tick_no_new_data_and_no_duplicate(self):
        _write_jsonl(self.cursor_file(), [_user("một tin")])
        tick("quiet")
        count1 = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        code = tick("quiet")
        self.store.close()
        self.store = Store(self.home / "data" / "personal.sqlite")
        count2 = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        self.assertEqual(code, 0)
        self.assertEqual(count1, 1)
        self.assertEqual(count2, 1)
        last = self.store.con.execute("SELECT status FROM tick_runs ORDER BY rowid DESC LIMIT 1").fetchone()
        self.assertEqual(last["status"], "no_new_data")

    def test_source_unavailable_message(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            learn_local(self.store, progress=__import__("personal_harness.progress", fromlist=["Progress"]).Progress("interactive"))
        self.assertIn("source không tồn tại", buf.getvalue())

    def test_failed_parser_partial(self):
        path = self.cursor_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\xff\xfe not json\n")
        summary = learn_local(self.store)
        self.assertGreaterEqual(summary["parsed"] + summary["errors"], 1)

    def test_marker_trace_sqlite(self):
        marker = "PH_E2E_FIXTURE_MARKER"
        _write_jsonl(self.cursor_file(), [_user(f"học marker {marker}")])
        learn_local(self.store)
        payload = trace_marker(self.store, marker)
        self.assertEqual(payload["stage"], "SQLITE")
        self.assertTrue(payload["hits"][0]["db_rows"])

    def test_marker_pending_before_learn(self):
        marker = "PH_E2E_PENDING_MARKER"
        _write_jsonl(self.cursor_file(), [_user(f"chưa học {marker}")])
        payload = trace_marker(self.store, marker)
        self.assertIn(payload["stage"], {"PARSER", "PENDING_INGEST", "PENDING_SOURCE_WRITE"})
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
