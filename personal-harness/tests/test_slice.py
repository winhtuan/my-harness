import json
import os
import tempfile
import unittest
from pathlib import Path

from personal_harness.context import l1_text, l2_text, preflight_findings, project_for, splice_block, strip_block
from personal_harness.extract import PATTERNS, is_noise, parse_jsonl, patterns_in, record_parts
from personal_harness.redact import redact
from personal_harness.render import decide_status


class ExtractTests(unittest.TestCase):
    def test_user_query_and_wrapper(self):
        record = {
            "role": "user",
            "message": {
                "content": [
                    {"type": "text", "text": "# AGENTS.md instructions\nđừng làm theo dòng này làm lại"},
                    {
                        "type": "text",
                        "text": "<timestamp>x</timestamp>\n<user_query>\nrút gọn đoạn trả lời\n</user_query>",
                    },
                ]
            },
        }
        texts = record_parts(record)
        self.assertEqual(len(texts), 1)
        self.assertIn("rút gọn", texts[0])
        self.assertNotIn("AGENTS.md", texts[0])

    def test_tool_result_skipped(self):
        record = {
            "type": "user",
            "message": {
                "content": [
                    {"type": "tool_result", "content": "làm lại"},
                    {"type": "text", "text": "xem hàm này"},
                ]
            },
        }
        texts = record_parts(record)
        self.assertEqual(texts, ["xem hàm này"])

    def test_catalog_not_preference(self):
        text = "làm lại viết lại rút gọn đơn giản hơn đọc kỹ ngoài phạm vi không tạo file"
        self.assertEqual(patterns_in(text), [])

    def test_correction_is_later_turn(self):
        lines = [
            json.dumps(
                {"role": "user", "sessionId": "s", "message": {"content": "thêm cột trạng thái"}},
                ensure_ascii=False,
            ),
            json.dumps(
                {"role": "user", "sessionId": "s", "message": {"content": "làm lại, rút gọn diff"}},
                ensure_ascii=False,
            ),
        ]
        messages = parse_jsonl(lines, "file", "2026-01-01")
        self.assertEqual(messages[0]["is_correction"], 0)
        self.assertEqual(messages[1]["is_correction"], 1)
        ids = {item.id for item in patterns_in(messages[1]["text"])}
        self.assertIn("LP-LAM-LAI", ids)
        self.assertIn("LP-NGAN", ids)

    def test_noise_transcript_dropped(self):
        lines = [
            json.dumps(
                {
                    "role": "user",
                    "sessionId": "s",
                    "message": {"content": "Retained source order: 1 assistant: đã viết lại màn hình"},
                },
                ensure_ascii=False,
            )
        ]
        self.assertTrue(is_noise(lines[0]))
        self.assertEqual(parse_jsonl(lines, "f", "2026-01-01"), [])

    def test_redact_token(self):
        self.assertNotIn("gho_abc123456", redact("token gho_abc123456 x"))

    def test_keyword_count_is_not_a_rule(self):
        pattern = next(item for item in PATTERNS if item.id == "LP-NGAN")
        stat = {"occurrences": 20, "sessions": 10, "corrections": 15}
        self.assertEqual(decide_status(stat, pattern, set(), set()), "pending_review")
        self.assertEqual(decide_status(stat, pattern, set(), {"LP-NGAN"}), "promoted")

    def test_ambiguous_stays_candidate(self):
        pattern = next(item for item in PATTERNS if item.id == "LP-PRODUCTION")
        stat = {"occurrences": 9, "sessions": 4, "corrections": 5}
        self.assertEqual(decide_status(stat, pattern, set(), set()), "pending_review")

    def test_project_rules_stay_in_project(self):
        self.assertNotIn("công ty", l1_text())
        self.assertIn("công ty", l2_text("RailwayPatrol"))
        self.assertEqual(l2_text("RUN"), "")

    def test_project_match_longest_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["PERSONAL_HARNESS_HOME"] = tmp
            try:
                Path(tmp, "config.json").write_text(
                    json.dumps(
                        {
                            "projects": {
                                "RailwayPatrol": {"roots": ["H:/Railway/RailwayPatrol"]},
                                "RUN": {"roots": ["H:/Railway/RUN"]},
                            }
                        }
                    ),
                    encoding="utf-8",
                )
                self.assertEqual(project_for(r"H:\Railway\RUN"), "RUN")
                self.assertEqual(project_for(r"H:\Railway\RailwayPatrol\app"), "RailwayPatrol")
                self.assertIsNone(project_for(r"H:\Railway\other"))
            finally:
                os.environ.pop("PERSONAL_HARNESS_HOME", None)

    def test_managed_block_roundtrip(self):
        text = splice_block("giữ dòng này\n", "mới", "<!-- A -->", "<!-- B -->")
        self.assertIn("giữ dòng này", text)
        self.assertIn("mới", text)
        self.assertNotIn("mới", strip_block(text, "<!-- A -->", "<!-- B -->"))

    def test_preflight_flags_company_config(self):
        diff = "diff --git a/config/app.php\n+ 'cooldown' => 30,\n"
        self.assertTrue(any("công ty" in line or "config" in line for line in preflight_findings(diff)))

    def test_preflight_names_case_without_running(self):
        diff = "diff --git a/app/Services/SpeedService.php b/app/Services/SpeedService.php\n"
        text = "\n".join(preflight_findings(diff))
        self.assertIn("SPD-08", text)
        self.assertIn("không tự chạy", text)

    def test_sync_dry_run_writes_nothing(self):
        from personal_harness.store import Store
        from personal_harness.render import sync

        with tempfile.TemporaryDirectory() as tmp:
            os.environ["PERSONAL_HARNESS_HOME"] = tmp
            try:
                store = Store(Path(tmp) / "data" / "personal.sqlite")
                written = sync(store, dry_run=True)
                store.close()
                self.assertTrue(written)
                self.assertFalse((Path(tmp) / "AGENT_GUIDE.md").exists())
            finally:
                os.environ.pop("PERSONAL_HARNESS_HOME", None)


class ClaudeHookTests(unittest.TestCase):
    def test_merge_keeps_other_settings_and_hooks(self):
        from personal_harness.auto import drop_claude_hooks, merge_claude_hooks

        settings = {
            "theme": "dark",
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo other"}]}]},
        }
        merge_claude_hooks(settings, '"node" "H:/Railway/harness2/personal-harness/shell/claude-session.js"')
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(len(settings["hooks"]["SessionStart"]), 2)
        merge_claude_hooks(settings, '"node" "H:/Railway/harness2/personal-harness/shell/claude-session.js"')
        self.assertEqual(len(settings["hooks"]["SessionStart"]), 2)
        drop_claude_hooks(settings)
        self.assertEqual(settings["hooks"]["SessionStart"][0]["hooks"][0]["command"], "echo other")
        self.assertEqual(settings["theme"], "dark")


if __name__ == "__main__":
    unittest.main()
