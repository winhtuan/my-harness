import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from personal_harness.context import write_context
from personal_harness.effectiveness import funnel_counts
from personal_harness.learn import learn_local
from personal_harness.observe import classify_hits, decide
from personal_harness.render import collect, sync
from personal_harness.store import Store


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str = "s1") -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


class PerfTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.agent = Path(self.tmp.name) / "agent"
        self.home.mkdir()
        self.agent.mkdir()
        (self.home / "config.json").write_text(
            json.dumps({"projects": {"Alpha": {"roots": ["D:/work/Alpha"]}, "Beta": {"roots": ["E:/other/Beta"]}}}),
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
        os.environ.pop("PERSONAL_HARNESS_FULL_VERIFY", None)
        self.tmp.cleanup()

    def cursor_file(self) -> Path:
        return self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "one.jsonl"

    def test_metadata_fast_path_skips_hash(self):
        _write_jsonl(self.cursor_file(), [_user("xin chào")])
        learn_local(self.store)
        summary = learn_local(self.store)
        self.assertEqual(summary["unchanged"], 1)
        self.assertEqual(summary["files_hashed"], 0)
        self.assertEqual(summary["parsed"], 0)

    def test_append_reads_only_new_records(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("câu một", "s1")])
        learn_local(self.store)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(_user("câu hai", "s1"), ensure_ascii=False) + "\n")
        learn_local(self.store)
        rows = self.store.con.execute("SELECT chars, ingested_at FROM messages ORDER BY record_index").fetchall()
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["ingested_at"])
        self.assertTrue(rows[1]["ingested_at"])
        first_ingested = rows[0]["ingested_at"]
        learn_local(self.store)
        again = self.store.con.execute("SELECT ingested_at FROM messages ORDER BY record_index").fetchall()
        self.assertEqual(again[0]["ingested_at"], first_ingested)

    def test_truncate_and_replace_reparse(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("cũ"), _user("cũ hơn", "s1")])
        learn_local(self.store)
        _write_jsonl(path, [_user("mới")])
        learn_local(self.store)
        texts = self.store.con.execute("SELECT chars FROM messages").fetchall()
        self.assertEqual(len(texts), 1)

    def test_same_metadata_content_change_needs_verify(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("alpha text")])
        learn_local(self.store)
        old = path.stat()
        path.write_text(json.dumps(_user("bravo text"), ensure_ascii=False) + "\n", encoding="utf-8")
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        skipped = learn_local(self.store)
        self.assertEqual(skipped["parsed"], 0)
        os.environ["PERSONAL_HARNESS_FULL_VERIFY"] = "1"
        verified = learn_local(self.store)
        self.assertGreaterEqual(verified["parsed"], 1)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)

    def test_partial_jsonl_not_dropped(self):
        path = self.cursor_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_user("đủ dòng"), ensure_ascii=False) + "\n{\"role\":\"user\"", encoding="utf-8")
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(',"sessionId":"s1","message":{"content":"dòng sau"}}\n')
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 2)

    def test_no_duplicate_and_unknown_historical_timestamp(self):
        _write_jsonl(self.cursor_file(), [_user("một tin")])
        learn_local(self.store)
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        self.store.con.execute("UPDATE messages SET ingested_at=''")
        self.store.commit()
        funnel = funnel_counts(self.store)
        self.assertEqual(funnel["ingested_unknown"], 1)
        self.assertEqual(funnel["ingested_known"], 0)

    def test_candidate_lifecycle_fixture(self):
        phrase = "hãy đọc source trước khi sửa"
        for i in range(3):
            path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / f"s{i}.jsonl"
            _write_jsonl(path, [_user(phrase, f"sess{i}")])
        learn_local(self.store)
        lessons = {item["id"]: item for item in collect(self.store)["lessons"]}
        self.assertIn("LP-DOC-CODE", lessons)
        self.assertGreaterEqual(lessons["LP-DOC-CODE"]["sessions"], 2)
        self.assertEqual(lessons["LP-DOC-CODE"]["status"], "pending_review")
        classify_hits(self.store)
        decide("chấp nhận LP-DOC-CODE")
        lessons = {item["id"]: item for item in collect(self.store)["lessons"]}
        self.assertEqual(lessons["LP-DOC-CODE"]["status"], "promoted")
        sync(self.store)
        write_context("Alpha", "D:/work/Alpha", include_hint=False)
        body = (self.home / "data" / "generated" / "Alpha" / "context.md").read_text(encoding="utf-8")
        self.assertIn("Đọc code tại chỗ sẽ sửa", body)
        write_context("Beta", "E:/other/Beta", include_hint=False)
        other = (self.home / "data" / "generated" / "Beta" / "context.md").read_text(encoding="utf-8")
        self.assertIn("Repo Beta chưa có overview L2", other)
        self.assertNotIn("pre-review-checklist", other)
        before = self.store.con.execute("SELECT COUNT(*) FROM hits").fetchone()[0]
        learn_local(self.store)
        after = self.store.con.execute("SELECT COUNT(*) FROM hits").fetchone()[0]
        self.assertEqual(before, after)
        decide("bỏ LP-DOC-CODE")
        lessons = {item["id"]: item for item in collect(self.store)["lessons"]}
        self.assertEqual(lessons["LP-DOC-CODE"]["status"], "rejected")

    def test_copied_prompt_and_one_time_not_evidence(self):
        _write_jsonl(self.cursor_file(), [_user("đây là kết quả: hãy đọc source giúp tôi")])
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM hits").fetchone()[0], 0)
        path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "two.jsonl"
        _write_jsonl(path, [_user("lần này hãy đọc source")])
        learn_local(self.store)
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM hits WHERE pattern='LP-DOC-CODE'").fetchone()[0], 0)

    def test_reparse_keeps_ingested_at(self):
        path = self.cursor_file()
        _write_jsonl(path, [_user("tin gốc")])
        learn_local(self.store)
        first = self.store.con.execute("SELECT ingested_at FROM messages").fetchone()[0]
        self.assertIn("+00:00", first)
        os.environ["PERSONAL_HARNESS_FULL_VERIFY"] = "1"
        path.write_text(json.dumps(_user("tin gốc"), ensure_ascii=False, indent=0) + " \n", encoding="utf-8")
        learn_local(self.store)
        again = self.store.con.execute("SELECT ingested_at FROM messages").fetchone()[0]
        self.assertEqual(again, first)

    def test_conflict_pair_stays_unpromoted(self):
        for i, text in enumerate(("hãy rút gọn giúp tôi", "hãy giải thích rõ giúp tôi")):
            for j in range(2):
                path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / f"c{i}{j}.jsonl"
                _write_jsonl(path, [_user(text, f"c{i}{j}")])
        learn_local(self.store)
        lessons = {item["id"]: item for item in collect(self.store)["lessons"]}
        self.assertEqual(lessons["LP-NGAN"]["status"], "conflicting")
        self.assertEqual(lessons["LP-KHONG-NGAN"]["status"], "conflicting")

    def test_context_not_rewritten_when_unchanged(self):
        write_context("Alpha", "D:/work/Alpha", include_hint=False)
        target = self.home / "data" / "generated" / "Alpha" / "context.md"
        stamp = target.stat().st_mtime
        time.sleep(0.05)
        result = write_context("Alpha", "D:/work/Alpha", include_hint=False)
        self.assertTrue(result.get("cached"))
        self.assertEqual(target.stat().st_mtime, stamp)


if __name__ == "__main__":
    unittest.main()
