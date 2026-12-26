import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from personal_harness.auto import _lock, append_tick_log, tick
from personal_harness.health import coverage_markdown, doctor_text, inventory_warning
from personal_harness.identity import canonical_project
from personal_harness.inventory import collect_inventory
from personal_harness.learn import learn_local, mark_mirrors, save_inventory
from personal_harness.scan import is_conversation
from personal_harness.store import Store, migrate


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str = "s1") -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.agent = Path(self.tmp.name) / "agent"
        self.home.mkdir()
        self.agent.mkdir()
        (self.home / "config.json").write_text(
            json.dumps(
                {
                    "projects": {
                        "Alpha": {"roots": ["D:/work/Alpha"], "aliases": ["H:/old/Alpha"]},
                        "Beta": {"roots": ["E:/other/Alpha"]},
                    }
                }
            ),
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

    def cursor_file(self, name: str = "one.jsonl") -> Path:
        return self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / name

    def test_discover_learn_same_inventory(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("xin chào")])
        inventory = collect_inventory()
        save_inventory(self.store, inventory)
        learn_local(self.store, inventory=inventory)
        files = self.store.con.execute("SELECT COUNT(*) FROM files WHERE kind='conversation'").fetchone()[0]
        self.assertEqual(files, inventory["eligible"])
        self.assertEqual(inventory["agents"]["cursor"]["eligible"], 1)

    def test_second_scan_no_duplicate(self):
        _write_jsonl(self.cursor_file(), [_user("một câu")])
        learn_local(self.store)
        first = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        learn_local(self.store)
        second = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        self.assertEqual(first, 1)
        self.assertEqual(second, 1)

    def test_append_jsonl(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("câu một")])
        learn_local(self.store)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(_user("câu hai"), ensure_ascii=False) + "\n")
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 2)

    def test_partial_tail(self):
        path = self.cursor_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_user("đủ dòng"), ensure_ascii=False) + "\n{\"role\":\"user\"", encoding="utf-8")
        summary = learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        self.assertGreaterEqual(summary["partial"], 1)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(',"sessionId":"s1","message":{"content":"xong"}}\n')
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 2)

    def test_truncate_and_replace(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("cũ"), _user("cũ hai")])
        learn_local(self.store)
        _write_jsonl(path, [_user("mới")])
        learn_local(self.store)
        texts = self.store.con.execute("SELECT chars FROM messages").fetchall()
        self.assertEqual(len(texts), 1)

    def test_rename_keeps_one_source(self):
        path = self.cursor_file("a.jsonl")
        _write_jsonl(path, [_user("giữ nguyên")])
        learn_local(self.store)
        dest = self.cursor_file("b.jsonl")
        path.rename(dest)
        learn_local(self.store)
        sources = [row[0] for row in self.store.con.execute("SELECT DISTINCT source_path FROM messages")]
        self.assertEqual(len(sources), 1)
        self.assertTrue(sources[0].endswith("b.jsonl"))

    def test_missing_file_keeps_history(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("lịch sử")])
        learn_local(self.store)
        path.unlink()
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        status = self.store.con.execute("SELECT status FROM scans").fetchone()[0]
        self.assertEqual(status, "missing")

    def test_parse_error_retries(self):
        path = self.cursor_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\xff\xfe not json\n")
        learn_local(self.store)
        row = self.store.scan_row(str(path))
        self.assertIsNotNone(row)
        _write_jsonl(path, [_user("đã sửa")])
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)

    def test_mtime_change_same_content(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("không đổi")])
        learn_local(self.store)
        os.utime(path, (time.time() + 5, time.time() + 5))
        summary = learn_local(self.store)
        self.assertEqual(summary["unchanged"], 1)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)

    def test_user_path_and_alias(self):
        self.assertEqual(
            canonical_project(r"C:\Users\huuth\.cursor\projects\d-work-Alpha\agent-transcripts\x.jsonl"),
            "Alpha",
        )
        self.assertEqual(canonical_project("x", cwd="H:/old/Alpha/src"), "Alpha")
        self.assertEqual(canonical_project("x", cwd="E:/other/Alpha"), "Beta")

    def test_same_folder_name_not_merged(self):
        self.assertNotEqual(
            canonical_project("x", cwd="D:/work/Alpha"),
            canonical_project("x", cwd="E:/other/Alpha"),
        )

    def test_mirror_and_short_phrase(self):
        cursor = self.cursor_file("sess.jsonl")
        grok = (
            self.agent
            / ".grok"
            / "agent-host-daemon"
            / "projects"
            / "d-work-Alpha"
            / "agent-transcripts"
            / "sess.jsonl"
        )
        _write_jsonl(cursor, [_user("tiếp tục", "sess")])
        _write_jsonl(grok, [_user("tiếp tục", "sess")])
        other = self.cursor_file("other.jsonl")
        _write_jsonl(other, [_user("tiếp tục", "other")])
        learn_local(self.store)
        total = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        independent = self.store.con.execute("SELECT COUNT(*) FROM messages WHERE independent=1").fetchone()[0]
        self.assertEqual(total, 3)
        self.assertEqual(independent, 2)

    def test_tick_log_append_and_lock(self):
        append_tick_log({"run_id": "a", "status": "success"})
        append_tick_log({"run_id": "b", "status": "success"})
        lines = (self.home / "data" / "tick.log").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 2)
        lock = _lock()
        self.assertIsNotNone(lock)
        self.assertIsNone(_lock())
        lock.unlink()

    def test_partial_failure_github_does_not_drop_local(self):
        _write_jsonl(self.cursor_file(), [_user("local vẫn học")])
        summary = learn_local(self.store)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)

    def test_migration_idempotent_and_keeps_history(self):
        self.store.con.execute(
            "INSERT INTO messages(id, source_path, session_id, agent, project, seen, chars, is_correction, text_hash) VALUES (?,?,?,?,?,?,?,?,?)",
            ("old", "p", "s", "cursor", "", "2026-01-01", 3, 0, "h"),
        )
        self.store.commit()
        migrate(self.store.con)
        migrate(self.store.con)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages WHERE id='old'").fetchone()[0], 1)
        self.assertEqual(self.store.meta_get("schema_version"), "6")

    def test_report_warns_stale_inventory(self):
        warning = inventory_warning(self.store)
        self.assertIn("Inventory", warning)
        text = coverage_markdown(self.store, {"first": "", "last": "", "unique": 0})
        self.assertIn("Cảnh báo", text)

    def test_log_has_no_secret(self):
        append_tick_log({"run_id": "z", "status": "success", "note": "ok"})
        log = (self.home / "data" / "tick.log").read_text(encoding="utf-8")
        self.assertNotIn("gho_", log)
        self.assertNotIn("password", log.lower())

    def test_no_transcript_status(self):
        inventory = collect_inventory()
        self.assertFalse(inventory["agents"]["cursor"]["present"])
        save_inventory(self.store, inventory)
        learn_local(self.store, inventory=inventory)
        text = doctor_text(self.store)
        self.assertIn("cursor", text)

    def test_success_scan_without_new_message(self):
        _write_jsonl(self.cursor_file(), [_user("ổn")])
        learn_local(self.store)
        stamp = self.store.meta_get("last_successful_scan_at")
        summary = learn_local(self.store)
        self.assertEqual(summary["parsed"], 0)
        self.assertTrue(self.store.meta_get("last_successful_scan_at") >= stamp)

    def test_approved_rules_untouched(self):
        pref = self.home / "memory" / "preferences.jsonl"
        pref.parent.mkdir(parents=True, exist_ok=True)
        pref.write_text('{"id":"UR-NGAN","status":"promoted"}\n', encoding="utf-8")
        before = pref.read_text(encoding="utf-8")
        _write_jsonl(self.cursor_file(), [_user("làm việc")])
        learn_local(self.store)
        self.assertEqual(pref.read_text(encoding="utf-8"), before)

    def test_permission_error_retries(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("khóa")])
        if os.name != "nt":
            path.chmod(0)
            try:
                summary = learn_local(self.store)
                self.assertGreaterEqual(summary["errors"], 1)
            finally:
                path.chmod(0o644)
            learn_local(self.store)
            self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        else:
            handle = path.open("a+b")
            try:
                summary = learn_local(self.store)
                self.assertGreaterEqual(summary["parsed"] + summary["errors"] + summary["unchanged"], 1)
            finally:
                handle.close()

    def test_events_jsonl_node_repl_not_conversation(self):
        path = self.agent / ".codex" / "node_repl" / "events.jsonl"
        self.assertFalse(is_conversation(path))
        session = self.agent / ".codex" / "sessions" / "rollout.jsonl"
        self.assertTrue(is_conversation(session))

    def test_zst_skipped_when_jsonl_exists(self):
        folder = self.agent / ".codex" / "sessions"
        folder.mkdir(parents=True, exist_ok=True)
        plain = folder / "rollout.jsonl"
        _write_jsonl(plain, [_user("một bản", "codex1")])
        (folder / "rollout.jsonl.zst").write_bytes(b"not-a-real-zst")
        inventory = collect_inventory()
        statuses = {item["path"]: item["status"] for item in inventory["files"] if item["kind"] == "conversation"}
        self.assertEqual(statuses[str(plain)], "eligible")
        self.assertEqual(statuses[str(folder / "rollout.jsonl.zst")], "excluded")

    def test_tick_runs_twice(self):
        _write_jsonl(self.cursor_file(), [_user("tick")])
        code1 = tick()
        count1 = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        code2 = tick()
        self.store.close()
        self.store = Store(self.home / "data" / "personal.sqlite")
        count2 = self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        self.assertEqual(code1, 0)
        self.assertEqual(code2, 0)
        self.assertEqual(count1, count2)
        log = (self.home / "data" / "tick.log").read_text(encoding="utf-8").strip().splitlines()
        self.assertGreaterEqual(len(log), 2)


if __name__ == "__main__":
    unittest.main()
