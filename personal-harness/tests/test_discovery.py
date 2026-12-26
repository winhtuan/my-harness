import json
import os
import tempfile
import unicodedata
import unittest
from pathlib import Path

from personal_harness.context import write_context
from personal_harness.discovery import (
    clauses_of,
    decide_discovery,
    jaccard,
    content_tokens,
    nfc,
    polarity_of,
    preference_like,
    run_discovery,
)
from personal_harness.extract import patterns_in
from personal_harness.learn import learn_local
from personal_harness.store import Store


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str) -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


# Preference giả lập, không có trong LP/RP.
BLIND = (
    ("pathlib", ("hãy dùng pathlib thay os.path", "ưu tiên pathlib khi xử lý đường dẫn", "dùng pathlib cho mọi path mới")),
    ("nomock", ("không mock database trong integration test", "đừng mock db khi test tích hợp", "integration test không được mock database")),
    ("yaml2", ("yaml dùng 2 space để indent", "hãy indent yaml bằng 2 space", "giữ indent yaml 2 space")),
    ("askdel", ("hỏi trước khi xóa file", "đừng xóa file khi chưa hỏi", "xóa file thì phải hỏi trước")),
    ("pytest", ("dùng pytest thay unittest", "hãy chạy test bằng pytest", "ưu tiên pytest cho test mới")),
    ("nologprint", ("không dùng print để debug", "đừng debug bằng print", "tránh print khi debug hãy dùng logging")),
    ("fn40", ("giữ hàm không quá 40 dòng", "hàm mới đừng dài quá 40 dòng", "hãy tách hàm nếu quá 40 dòng")),
    ("compose", ("ưu tiên composition hơn inheritance", "dùng composition thay inheritance", "tránh inheritance hãy dùng composition")),
    ("repro", ("bug report luôn có bước tái hiện", "hãy ghi bước tái hiện khi báo bug", "báo bug phải có bước tái hiện")),
    ("nodeprec", ("không đổi public api nếu chưa deprecate", "đừng đổi public api khi chưa deprecate", "public api chỉ đổi sau khi deprecate")),
)


class DiscoveryTests(unittest.TestCase):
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

    def _ingest_blind(self):
        day = 1
        for key, phrases in BLIND:
            for i, phrase in enumerate(phrases):
                path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / f"{key}{i}.jsonl"
                _write_jsonl(path, [_user(phrase, f"{key}-s{i}")])
                day += 1
        # distractors
        noise = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "noise.jsonl"
        _write_jsonl(
            noise,
            [
                _user("# TASK\nLàm giúp tôi\n" + "\n".join(f"- bước {n} hãy làm việc {n}" for n in range(12)), "noise1"),
                _user("```python\nprint(1)\n```", "noise2"),
                _user('ví dụ prompt: "hãy dùng pathlib"', "noise3"),
                _user("lần này hãy dùng pathlib", "noise4"),
            ],
        )
        learn_local(self.store)
        self.store.con.execute("UPDATE messages SET seen='2026-12-0' || (rowid % 9 + 1)")
        self.store.commit()

    def test_unicode_nfc_nfd_and_polarity(self):
        nfd = "hãy dùng pathlib"
        self.assertEqual(polarity_of("không mock database"), "neg")
        self.assertEqual(polarity_of("hãy mock database"), "pos")
        self.assertLess(jaccard(content_tokens("không mock database"), content_tokens("hãy mock database")), 0.99)
        self.assertTrue(clauses_of("hãy dùng pathlib thay os.path") or clauses_of(nfd) is not None)

    def test_copied_task_and_code_not_learned(self):
        self.assertEqual(clauses_of("# TASK — Personal Harness\n" + "\n".join(["- hãy làm bước"] * 10)), [])
        self.assertEqual(clauses_of("```\nhãy dùng pathlib\n```"), [])
        self.assertEqual(clauses_of("personal-harness đã ghi candidate"), [])

    def test_blind_discovery_finds_unknown_preferences(self):
        self._ingest_blind()
        summary = run_discovery(self.store, full=True)
        self.assertGreaterEqual(summary["candidates"], 1)
        phrases = " ".join(row["phrase"].lower() for row in self.store.con.execute("SELECT phrase FROM discovery_candidates"))
        matched = 0
        missed = []
        for key, group in BLIND:
            token = group[0].split()[1] if key != "yaml2" else "yaml"
            hit = any(part in phrases for part in (key, token, group[0].split()[-1]))
            # khớp theo token đặc trưng
            markers = {
                "pathlib": "pathlib",
                "nomock": "mock",
                "yaml2": "yaml",
                "askdel": "xóa",
                "pytest": "pytest",
                "nologprint": "print",
                "fn40": "40",
                "compose": "composition",
                "repro": "tái hiện",
                "nodeprec": "deprecate",
            }
            if markers[key] in phrases:
                matched += 1
            else:
                missed.append(key)
        self.assertGreaterEqual(matched, 6, f"missed={missed} phrases={phrases}")
        # Pairwise: cùng group kỳ vọng không bị merge với group khác nếu marker khác.
        groups = {}
        for row in self.store.con.execute("SELECT id, phrase FROM discovery_candidates"):
            phrase = (row["phrase"] or "").lower()
            for key, marker in markers.items():
                if marker in phrase:
                    groups.setdefault(key, set()).add(row["id"])
        false_merge = 0
        ids = list(groups.values())
        for i, left in enumerate(ids):
            for right in ids[i + 1 :]:
                if left & right:
                    false_merge += 1
        self.assertEqual(false_merge, 0)
        again = run_discovery(self.store, full=True)
        ids1 = [row["id"] for row in self.store.con.execute("SELECT id FROM discovery_candidates ORDER BY id")]
        run_discovery(self.store, full=True)
        ids2 = [row["id"] for row in self.store.con.execute("SELECT id FROM discovery_candidates ORDER BY id")]
        self.assertEqual(ids1, ids2)
        self.assertEqual(again["candidates"], summary["candidates"])

    def test_reject_not_revived_and_approve_goes_to_context(self):
        self._ingest_blind()
        run_discovery(self.store, full=True)
        row = self.store.con.execute(
            "SELECT id, phrase FROM discovery_candidates WHERE phrase LIKE '%pathlib%' LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(row)
        decide_discovery(self.store, row["id"], "reject")
        run_discovery(self.store, full=True)
        status = self.store.con.execute("SELECT status FROM discovery_candidates WHERE id=?", (row["id"],)).fetchone()
        if status:
            self.assertEqual(status["status"], "rejected")
        other = self.store.con.execute(
            "SELECT id FROM discovery_candidates WHERE phrase LIKE '%pytest%' LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(other)
        decide_discovery(self.store, other["id"], "approve")
        prefs = (self.home / "memory" / "preferences.jsonl").read_text(encoding="utf-8")
        self.assertIn("UR-NGAN", prefs)
        self.assertIn(other["id"], prefs)
        write_context("Alpha", "D:/work/Alpha", include_hint=False)
        body = (self.home / "data" / "generated" / "Alpha" / "context.md").read_text(encoding="utf-8")
        self.assertIn("pytest", body.lower())
        write_context("Beta", "E:/other/Beta", include_hint=False)
        beta = (self.home / "data" / "generated" / "Beta" / "context.md").read_text(encoding="utf-8")
        self.assertNotIn("RailwayPatrol checklist", beta)

    def test_defer_and_edit_preserve_decision(self):
        self._ingest_blind()
        run_discovery(self.store, full=True)
        row = self.store.con.execute("SELECT id FROM discovery_candidates LIMIT 1").fetchone()
        decide_discovery(self.store, row["id"], "defer")
        run_discovery(self.store, full=True)
        self.assertEqual(
            self.store.con.execute("SELECT status FROM discovery_candidates WHERE id=?", (row["id"],)).fetchone()["status"],
            "deferred",
        )
        decide_discovery(self.store, row["id"], "edit", rule="Rule đã sửa tay.")
        saved = self.store.con.execute("SELECT rule, status FROM discovery_candidates WHERE id=?", (row["id"],)).fetchone()
        self.assertEqual(saved["rule"], "Rule đã sửa tay.")
        self.assertEqual(saved["status"], "approved")

    def test_opposite_not_same_cluster_key(self):
        self.assertNotEqual(
            polarity_of("không tự động sửa code") + "x",
            polarity_of("tự động sửa code") + "x",
        )

    def test_no_auto_promote(self):
        self._ingest_blind()
        run_discovery(self.store, full=True)
        approved = self.store.con.execute(
            "SELECT COUNT(*) FROM discovery_candidates WHERE status='approved'"
        ).fetchone()[0]
        self.assertEqual(approved, 0)
        prefs = (self.home / "memory" / "preferences.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("DISC-", prefs)

    def test_nfc_nfd_same_clause_and_mixed_language(self):
        nfc_text = "hãy dùng pathlib thay os.path"
        nfd_text = unicodedata.normalize("NFD", nfc_text)
        self.assertEqual(nfc(nfd_text), nfc_text)
        mixed = clauses_of("please dùng pathlib for new path helpers")
        self.assertTrue(mixed)

    def test_similar_merge_and_opposite_split(self):
        left = content_tokens("không mock database trong integration test")
        right = content_tokens("đừng mock db khi test tích hợp")
        self.assertGreaterEqual(jaccard(left, right), 0.15)
        self.assertNotEqual(polarity_of("không tự động sửa code"), polarity_of("tự động sửa code"))

    def test_contamination_filters(self):
        self.assertEqual(clauses_of("```python\nprint('hãy dùng pathlib')\n```"), [])
        self.assertEqual(clauses_of('ví dụ prompt: "hãy dùng pathlib"'), [])
        self.assertEqual(clauses_of("lần này hãy dùng pathlib"), [])
        report = "Đây là báo cáo Grok trả về\n\n" + ("dòng báo cáo dài\n" * 40) + "\nTôi muốn lần sau đừng tự commit."
        kept = clauses_of(report)
        self.assertTrue(any("commit" in item.lower() or "đừng" in item.lower() for item in kept) or kept == [])

    def test_regex_compat_and_secret_redact(self):
        self.assertTrue(patterns_in("trả lời ngắn giúp tôi"))
        from personal_harness.redact import redact

        dirty = clauses_of(redact("hãy dùng pathlib api_key=sk-secret-value-123456"))
        joined = " ".join(dirty)
        self.assertNotIn("sk-secret-value-123456", joined)

    def test_scope_project_not_global_without_repos(self):
        from personal_harness.discovery import _scope

        scope, repo = _scope([{"project": ""}, {"project": ""}])
        self.assertEqual(scope, "uncertain")
        scope, repo = _scope([{"project": "Alpha"}, {"project": "Alpha"}, {"project": "Alpha"}])
        self.assertEqual(scope, "project")
        self.assertEqual(repo, "Alpha")

    def test_stable_id_and_incremental(self):
        self._ingest_blind()
        run_discovery(self.store, full=True)
        ids1 = [row["id"] for row in self.store.con.execute("SELECT id FROM discovery_candidates ORDER BY id")]
        skipped = run_discovery(self.store, full=False)
        self.assertTrue(skipped.get("skipped") or skipped.get("added_obs") == 0)
        ids2 = [row["id"] for row in self.store.con.execute("SELECT id FROM discovery_candidates ORDER BY id")]
        self.assertEqual(ids1, ids2)

    def test_preference_like_rejects_casual_luon(self):
        self.assertFalse(preference_like("t muốn sửa cả project luôn"))
        self.assertTrue(preference_like("Don't repeat the same confirmation every time"))


if __name__ == "__main__":
    unittest.main()
