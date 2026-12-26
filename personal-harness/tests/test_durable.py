import json
import os
import tempfile
import unittest
from pathlib import Path

from personal_harness.discovery import (
    backfill_observations,
    decide_discovery,
    habit_class,
    import_proposals,
    polarity_of,
    run_discovery,
    write_review_pack,
)
from personal_harness.learn import learn_local
from personal_harness.observe import classify_hits
from personal_harness.store import Store


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str) -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


class DurableTests(unittest.TestCase):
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
        (self.home / "memory").mkdir()
        (self.home / "memory" / "preferences.jsonl").write_text(
            json.dumps({"id": "UR-NGAN", "status": "promoted", "scope": "personal", "rule": "Trả lời ngắn."}) + "\n",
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

    def _transcript(self, name: str, text: str, session: str) -> Path:
        path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / f"{name}.jsonl"
        _write_jsonl(path, [_user(text, session)])
        return path

    def test_classify_hits_row_has_no_get(self):
        for i in range(2):
            self._transcript(f"ngan{i}", "trả lời ngắn giúp tôi", f"n{i}")
            self._transcript(f"dai{i}", "đừng viết quá ngắn, hãy giải thích chi tiết", f"d{i}")
        learn_local(self.store)
        result = classify_hits(self.store)
        self.assertIn("counts", result)

    def test_durable_after_source_deleted(self):
        paths = []
        for i in range(3):
            paths.append(self._transcript(f"p{i}", "hãy dùng pathlib cho path mới", f"s{i}"))
        learn_local(self.store)
        self.store.con.execute("UPDATE messages SET seen='2026-12-0' || (rowid % 9 + 1)")
        self.store.commit()
        run_discovery(self.store, full=True)
        obs1 = self.store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
        self.assertGreater(obs1, 0)
        row = self.store.con.execute("SELECT id FROM discovery_candidates LIMIT 1").fetchone()
        decide_discovery(self.store, row["id"], "approve")
        for path in paths:
            path.unlink()
        run_discovery(self.store, full=True)
        obs2 = self.store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
        self.assertEqual(obs1, obs2)
        status = self.store.con.execute(
            "SELECT status FROM discovery_candidates WHERE id=?", (row["id"],)
        ).fetchone()
        self.assertEqual(status["status"], "approved")
        prefs = (self.home / "memory" / "preferences.jsonl").read_text(encoding="utf-8")
        self.assertIn("UR-NGAN", prefs)
        again = backfill_observations(self.store)
        self.assertEqual(again["added_obs"], 0)

    def test_redact_and_review_pack_has_no_secret(self):
        self._transcript("sec", "hãy dùng pathlib api_key=sk-secret-value-123456", "sec1")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        blob = " ".join(
            (row["excerpt"] or "") + (row["sanitized_clause"] or "")
            for row in self.store.con.execute("SELECT excerpt, sanitized_clause FROM discovery_obs")
        )
        self.assertNotIn("sk-secret-value-123456", blob)
        path = write_review_pack(self.store, limit=10)
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("sk-secret-value-123456", text)
        self.assertNotIn("api_key=", text)

    def test_opposite_and_task_class(self):
        self.assertNotEqual(polarity_of("không mock database"), polarity_of("hãy mock database"))
        self.assertEqual(habit_class("xấu quá, chuyển tên và logout lên trên luôn"), "repeated_task")

    def test_import_rejects_approve_and_unknown_evidence(self):
        self._transcript("a", "hãy dùng pathlib cho path mới", "s1")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        bad = self.home / "bad.json"
        bad.write_text(
            json.dumps(
                {
                    "proposals": [
                        {
                            "proposal_id": "SEM-1",
                            "source_candidate_ids": ["DISC-missing"],
                            "evidence_ids": ["nope"],
                            "scope": "global",
                            "proposed_rule": "Dùng pathlib.",
                            "status": "approved",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        result = import_proposals(self.store, bad, dry_run=True)
        self.assertEqual(result["accepted"], 0)
        self.assertTrue(result["rejected"])
        prefs = (self.home / "memory" / "preferences.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("SEM-1", prefs)

    def test_import_pending_idempotent(self):
        self._transcript("a", "hãy dùng pathlib cho path mới", "s1")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        cid = self.store.con.execute("SELECT id FROM discovery_candidates LIMIT 1").fetchone()["id"]
        oid = self.store.con.execute("SELECT observation_id FROM discovery_obs LIMIT 1").fetchone()["observation_id"]
        path = self.home / "ok.json"
        payload = {
            "proposals": [
                {
                    "proposal_id": "SEM-PATH",
                    "source_candidate_ids": [cid],
                    "evidence_ids": [oid],
                    "scope": "global",
                    "proposed_rule": "Ưu tiên pathlib khi xử lý đường dẫn.",
                    "reason": "lặp lại",
                }
            ]
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        first = import_proposals(self.store, path)
        second = import_proposals(self.store, path)
        self.assertEqual(first["accepted"], 1)
        self.assertEqual(second["accepted"], 1)
        n = self.store.con.execute("SELECT COUNT(*) FROM semantic_proposals").fetchone()[0]
        self.assertEqual(n, 1)
        status = self.store.con.execute("SELECT status FROM semantic_proposals").fetchone()["status"]
        self.assertEqual(status, "pending_review")
        prefs = (self.home / "memory" / "preferences.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("SEM-PATH", prefs)
        self.assertIn("UR-NGAN", prefs)

    def test_processed_skip_and_coverage(self):
        from personal_harness.discovery import coverage_report

        self._transcript("a", "hãy dùng pathlib cho path mới", "s1")
        self._transcript("b", "xin chào bạn khỏe không", "s2")
        learn_local(self.store)
        first = backfill_observations(self.store)
        second = backfill_observations(self.store)
        self.assertEqual(first["added_obs"], 0)
        self.assertEqual(second["added_obs"], 0)
        self.assertEqual(second["pending_messages"], 0)
        report = coverage_report(self.store)
        self.assertGreaterEqual(report["eligible"], 1)
        self.assertGreaterEqual(report["processed"], 1)
        self.assertGreaterEqual(report["messages_with_observations"], 1)

    def test_incremental_new_message_creates_observation(self):
        self._transcript("a", "hãy dùng pathlib cho path mới", "s1")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        before = self.store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
        self._transcript("b", "ưu tiên pathlib khi xử lý đường dẫn", "s2")
        learn_local(self.store)
        run_discovery(self.store, full=False)
        after = self.store.con.execute("SELECT COUNT(*) FROM discovery_obs").fetchone()[0]
        self.assertGreater(after, before)

    def test_common_verb_not_false_merge(self):
        self._transcript("a", "hãy chuyển nút lên ngang tiêu đề luôn", "s1")
        self._transcript("b", "hãy chuyển sang mysql luôn đi", "s2")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        ids = {
            row["candidate_id"]
            for row in self.store.con.execute("SELECT candidate_id FROM discovery_obs")
        }
        self.assertGreaterEqual(len(ids), 2)

    def test_review_pack_has_no_raw_transcript_marker(self):
        self._transcript("a", "hãy dùng pathlib cho path mới", "s1")
        learn_local(self.store)
        run_discovery(self.store, full=True)
        path = write_review_pack(self.store, limit=10)
        text = path.read_text(encoding="utf-8")
        self.assertIn("DISC-", text)
        self.assertNotIn("agent-transcripts", text)
        self.assertNotIn('"role": "user"', text)


if __name__ == "__main__":
    unittest.main()
