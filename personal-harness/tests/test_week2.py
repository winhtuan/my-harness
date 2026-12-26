import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from personal_harness.auto import resolve_python, tick
from personal_harness.context import l1_text, l2_text, write_context
from personal_harness.evidence import apply_mapping_and_evidence, classify_evidence
from personal_harness.extract import patterns_in, utterance_kind
from personal_harness.identity import resolve_mapping
from personal_harness.learn import learn_local
from personal_harness.store import Store, migrate


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _user(text: str, session: str = "s1") -> dict:
    return {"role": "user", "sessionId": session, "message": {"content": text}}


class Week2Tests(unittest.TestCase):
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
                        "Alpha": {"roots": ["D:/work/Alpha"], "aliases": ["H:/old/Alpha", "C:/Users/winhtuan/Alpha"]},
                        "Beta": {"roots": ["E:/other/Alpha"]},
                        "harness2": {"roots": ["E:/TuanNM/harness2"], "l2": "projects/harness2/overview.md"},
                    }
                }
            ),
            encoding="utf-8",
        )
        overview = self.home / "projects" / "harness2"
        overview.mkdir(parents=True)
        (overview / "overview.md").write_text("# harness2\nKhông sửa upstream.\n", encoding="utf-8")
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

    def test_mapping_alias_subdir_ambiguous_empty(self):
        self.assertEqual(resolve_mapping("x", cwd="H:/old/Alpha/src")["mapping_status"], "verified")
        self.assertEqual(resolve_mapping("x", cwd="C:/Users/winhtuan/Alpha")["project"], "Alpha")
        self.assertEqual(
            resolve_mapping(r"C:\Users\huuth\.cursor\projects\d-work-Alpha\agent-transcripts\x.jsonl")["project"],
            "Alpha",
        )
        self.assertEqual(resolve_mapping("x", cwd="D:/work/Alpha/src")["project"], "Alpha")
        self.assertNotEqual(
            resolve_mapping("x", cwd="D:/work/Alpha")["project"],
            resolve_mapping("x", cwd="E:/other/Alpha")["project"],
        )
        empty = resolve_mapping(r"C:\Users\huuth\.codex\sessions\rollout.jsonl")
        self.assertEqual(empty["mapping_status"], "unmapped")
        scratch = resolve_mapping(r"C:\Users\huuth\.claude\projects\C--Users-huuth-scratch-workspaces-abc\x.jsonl")
        self.assertEqual(scratch["mapping_status"], "not_applicable")
        general = resolve_mapping(
            r"C:\Users\huuth\.codex\sessions\rollout.jsonl",
            cwd=r"C:\Users\huuth\Documents\Codex\2026-10-23\demo",
        )
        self.assertEqual(general["mapping_status"], "not_applicable")
        unmatched = resolve_mapping(
            r"C:\Users\huuth\.codex\sessions\rollout.jsonl",
            cwd=r"D:\unknown-repo",
        )
        self.assertEqual(unmatched["mapping_status"], "unmapped")
        self.assertEqual(unmatched["mapping_method"], "cwd_unmatched")

    def test_parent_subagent_and_backfill_idempotent(self):
        parent = self.agent / ".grok" / "projects" / "d-work-Alpha" / "agent-transcripts" / "sess" / "sess.jsonl"
        child = parent.parent / "subagents" / "child.jsonl"
        _write_jsonl(parent, [_user("làm việc alpha", "sess")])
        _write_jsonl(child, [_user("subagent làm giúp", "child")])
        learn_local(self.store)
        apply_mapping_and_evidence(self.store)
        first = [dict(row) for row in self.store.con.execute("SELECT project, mapping_status, evidence_scope FROM messages ORDER BY source_path")]
        apply_mapping_and_evidence(self.store)
        second = [dict(row) for row in self.store.con.execute("SELECT project, mapping_status, evidence_scope FROM messages ORDER BY source_path")]
        self.assertEqual(first, second)
        child_row = self.store.con.execute("SELECT evidence_scope FROM messages WHERE source_path LIKE '%subagents%'").fetchone()
        self.assertEqual(child_row["evidence_scope"], "excluded")

    def test_mirror_excluded_after_learn(self):
        cursor = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "sess.jsonl"
        grok = self.agent / ".grok" / "projects" / "d-work-Alpha" / "agent-transcripts" / "sess.jsonl"
        _write_jsonl(cursor, [_user("tiếp tục", "sess")])
        _write_jsonl(grok, [_user("tiếp tục", "sess")])
        learn_local(self.store)
        rows = list(self.store.con.execute("SELECT agent, independent, evidence_scope FROM messages"))
        grok_row = next(row for row in rows if row["agent"] == "grok")
        self.assertEqual(grok_row["independent"], 0)
        self.assertEqual(grok_row["evidence_scope"], "excluded")

    def test_eligibility_mirror_native_unmapped(self):
        self.assertEqual(classify_evidence({"independent": 0, "source_path": "a.jsonl"})[0], "excluded")
        self.assertEqual(
            classify_evidence({"independent": 1, "native_id": "", "mapping_status": "unmapped", "project": "", "source_path": "a"})[0],
            "global",
        )
        self.assertEqual(
            classify_evidence({"independent": 1, "native_id": "n", "mapping_status": "unmapped", "project": "", "source_path": "a"})[0],
            "global",
        )
        self.assertEqual(
            classify_evidence({"independent": 1, "native_id": "n", "mapping_status": "verified", "project": "Alpha", "source_path": "a"})[0],
            "project",
        )

    def test_vietnamese_extraction_suite(self):
        cases = [
            ("Trả lời ngắn gọn thôi.", {"LP-NGAN"}, set()),
            ("Từ giờ luôn trả lời ngắn gọn.", {"LP-NGAN"}, set()),
            ("Lần này viết ngắn thôi.", set(), {"LP-NGAN"}),
            ("Không cần trả lời ngắn.", {"LP-KHONG-NGAN"}, {"LP-NGAN"}),
            ("Đừng viết quá ngắn.", {"LP-KHONG-NGAN"}, {"LP-NGAN"}),
            ("Không phải lúc nào cũng cần viết ngắn.", set(), {"LP-NGAN"}),
            ("Viết chi tiết phần phân tích nhưng kết luận ngắn gọn.", {"LP-NGAN", "LP-KHONG-NGAN"}, set()),
            ("Ví dụ prompt: hãy trả lời ngắn gọn.", set(), {"LP-NGAN"}),
            ("Sao lúc nào cũng trả lời ngắn vậy?", set(), {"LP-NGAN"}),
            ("Viết prompt để agent trả lời ngắn gọn.", set(), {"LP-NGAN"}),
            ("Tôi thích giải thích kỹ nguyên nhân trước khi sửa.", {"LP-KHONG-NGAN"}, set()),
            ("Hãy phân tích xem có nên viết ngắn hơn không.", set(), {"LP-NGAN"}),
            ("Đây là kết quả Grok trả về.", set(), {"LP-NGAN"}),
            ("Tôi đổi ý, từ giờ hãy giải thích chi tiết hơn.", {"LP-KHONG-NGAN"}, {"LP-NGAN"}),
            ("Không sửa code.", set(), set()),
            ("Không phải là không được sửa code.", set(), set()),
            ("Chỉ sửa file này.", set(), set()),
            ("Từ nay không tự ý sửa upstream.", set(), set()),
            ("Không cần hỏi lại, cứ triển khai.", set(), set()),
            ("Riêng project này không thêm dependency.", {"LP-DEPENDENCY"}, set()),
            ("Mặc định dùng tiếng Việt khi trao đổi với tôi.", set(), set()),
            ("Đừng chỉ phân tích, hãy sửa trực tiếp.", set(), set()),
            ("Chia thành hai prompt riêng cho từng tuần.", set(), set()),
            ("Trong README có ghi không được sửa file này.", set(), set()),
            ("Codex từng trả lời rằng phải dùng tiếng Anh.", set(), set()),
        ]
        false_pos = 0
        for text, must, forbid in cases:
            ids = {item.id for item in patterns_in(text)}
            if not must.issubset(ids) or ids & forbid:
                false_pos += 1
            self.assertTrue(must.issubset(ids), text)
            self.assertFalse(ids & forbid, text)
        self.assertEqual(false_pos, 0)
        self.assertEqual(utterance_kind("```\nrút gọn\n```"), "code_block")
        self.assertEqual(patterns_in("```\nrút gọn\n```"), [])
        nfc = "Từ giờ luôn trả lời ngắn gọn."
        nfd = "Tu\u0300 giờ luôn trả lời ngắn gọn."
        self.assertEqual({p.id for p in patterns_in(nfc)}, {p.id for p in patterns_in(nfd)})
        self.assertEqual(patterns_in("> hãy trả lời ngắn gọn"), [])
        fenced = "xem log\n```\nTraceback (most recent call last)\nngắn gọn\n```"
        self.assertEqual(patterns_in(fenced), [])

    def test_copied_prompt_not_preference(self):
        text = "Viết prompt yêu cầu Codex không sửa upstream. Từ nay hãy trả lời ngắn gọn trong prompt đó."
        self.assertEqual(utterance_kind(text), "copied_prompt")
        self.assertEqual(patterns_in(text), [])

    def test_approved_preserved_and_no_promote(self):
        pref = self.home / "memory" / "preferences.jsonl"
        pref.parent.mkdir(parents=True, exist_ok=True)
        pref.write_text('{"id":"UR-NGAN","status":"promoted"}\n', encoding="utf-8")
        (self.home / "overrides.json").write_text('{"promote":[],"reject":["LP-NGAN"]}', encoding="utf-8")
        path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "one.jsonl"
        _write_jsonl(path, [_user("Từ giờ luôn trả lời ngắn gọn.")])
        learn_local(self.store)
        from personal_harness.render import collect

        lessons = {item["id"]: item for item in collect(self.store)["lessons"]}
        if "LP-NGAN" in lessons:
            self.assertEqual(lessons["LP-NGAN"]["status"], "rejected")
        self.assertIn("promoted", pref.read_text(encoding="utf-8"))

    def test_context_harness2_no_railway_leak_and_mtime(self):
        body = l2_text("harness2")
        self.assertIn("harness2", body.lower())
        self.assertNotIn("RailwayPatrol", body)
        self.assertNotIn("công ty", l1_text())
        first = write_context("harness2", "E:/TuanNM/harness2", include_hint=False)
        target = first["l2"]
        mtime = target.stat().st_mtime
        time.sleep(0.05)
        second = write_context("harness2", "E:/TuanNM/harness2", include_hint=False)
        self.assertTrue(second["cached"])
        self.assertEqual(target.stat().st_mtime, mtime)
        self.assertNotIn("LP-NGAN", target.read_text(encoding="utf-8"))

    def test_python_resolve_and_migration(self):
        self.assertTrue(resolve_python())
        migrate(self.store.con)
        migrate(self.store.con)
        self.assertEqual(self.store.meta_get("schema_version"), "6")
        apply_mapping_and_evidence(self.store)
        from personal_harness.evidence import rollback_mapping

        n = rollback_mapping(self.store)
        self.assertGreaterEqual(n, 0)

    def test_concurrent_temp_db(self):
        path = self.agent / ".cursor" / "projects" / "d-work-Alpha" / "agent-transcripts" / "one.jsonl"
        _write_jsonl(path, [_user("tick concurrent")])
        env = os.environ.copy()
        cmd = [sys.executable, "-m", "personal_harness", "tick"]
        first = subprocess.Popen(cmd, cwd=str(Path(__file__).resolve().parents[1]), env=env)
        second = subprocess.Popen(cmd, cwd=str(Path(__file__).resolve().parents[1]), env=env)
        code1 = first.wait(timeout=60)
        code2 = second.wait(timeout=60)
        self.assertEqual(code1, 0)
        self.assertEqual(code2, 0)
        self.store.close()
        self.store = Store(self.home / "data" / "personal.sqlite")
        self.assertEqual(self.store.con.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        log = (self.home / "data" / "tick.log").read_text(encoding="utf-8")
        self.assertIn("skipped_locked", log)


if __name__ == "__main__":
    unittest.main()
