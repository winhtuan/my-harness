import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from personal_harness.context import document_map, fit_rules, preflight_findings, write_context
from personal_harness.knowledge import ask, index_knowledge
from personal_harness.observe import _class_pattern, decide


class KnowledgeTests(unittest.TestCase):
    def test_index_updates_and_drops_deleted_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "docs"
            root.mkdir()
            doc = root / "gps.md"
            doc.write_text("# Lượt đi\n\nĐoàn đi từ ga A.\n", encoding="utf-8")
            db = Path(folder) / "knowledge.sqlite"
            roots = ((root, "RailwayPatrol", "Deep_Business-Rules"),)
            first = index_knowledge(roots, db)
            self.assertEqual(first["files"], 1)
            self.assertGreaterEqual(first["sections"], 1)
            rows = ask("lượt đi", repo="RailwayPatrol", db=db)
            self.assertTrue(any(row["heading"] == "Lượt đi" for row in rows))
            self.assertEqual(rows[0]["status"], "documented")
            self.assertEqual(ask("lượt đi", repo="RUN", db=db), [])
            same = index_knowledge(roots, db)
            self.assertEqual(same["added"], 0)
            self.assertEqual(same["updated"], 0)
            doc.unlink()
            gone = index_knowledge(roots, db)
            self.assertEqual(gone["removed"], 1)
            self.assertEqual(ask("lượt đi", repo="RailwayPatrol", db=db), [])

    def test_whitespace_and_staging_hint(self):
        diff = "diff --git a/app/Speed.php b/app/Speed.php\n+++ b/app/Speed.php\n+line \n"
        text = "\n".join(preflight_findings(diff))
        self.assertIn("khoảng trắng", text)
        self.assertIn("STAGING_REQUIRED", text)
        self.assertIn("SPD-08", text)

    def test_keyword_candidate_is_not_confirmed(self):
        label, _reason = _class_pattern("LP-NGAN", ["rút gọn đoạn này"])
        self.assertEqual(label, "insufficient")
        label, _reason = _class_pattern("LP-LAM-LAI", ["viết lại commit message giúp tôi"])
        self.assertEqual(label, "false_positive")

    def test_decide_needs_a_clear_verb(self):
        self.assertIn("chấp nhận", decide("làm ơn nhớ"))

    def test_entry_runs_outside_package_dir(self):
        script = Path(__file__).resolve().parents[1] / "harness.py"
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        with tempfile.TemporaryDirectory() as folder:
            proc = subprocess.run(
                [sys.executable, str(script), "context-show"],
                cwd=folder,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("No module named personal_harness", proc.stderr)
        self.assertIn("quy tắc chung", proc.stdout)

    def test_map_comes_from_index_and_run_stays_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "docs"
            root.mkdir()
            (root / "gps.md").write_text("# 4. Chiều đi, chiều về\n\nĐoạn đi.\n", encoding="utf-8")
            db = Path(folder) / "knowledge.sqlite"
            index_knowledge(((root, "RailwayPatrol", "gps"),), db)
            mapped = document_map(db)
            self.assertIn("gps.md", mapped)
            self.assertIn("Chiều đi", mapped)
            home = Path(folder) / "home"
            home.mkdir()
            (home / "config.json").write_text('{"projects":{"RUN":{"roots":["H:/RUN"]}}}', encoding="utf-8")
            old = os.environ.get("PERSONAL_HARNESS_HOME")
            os.environ["PERSONAL_HARNESS_HOME"] = str(home)
            try:
                first = write_context("RUN", "")
                second = write_context("RailwayPatrol", "")
            finally:
                if old is None:
                    os.environ.pop("PERSONAL_HARNESS_HOME", None)
                else:
                    os.environ["PERSONAL_HARNESS_HOME"] = old
            run_text = first["l2"].read_text(encoding="utf-8")
            patrol_text = second["l2"].read_text(encoding="utf-8")
            self.assertNotIn("gps.md", run_text)
            self.assertIn("Repo RUN", run_text)
            self.assertNotEqual(first["l2"], second["l2"])
            self.assertIn("Rule trong context", patrol_text)
            os.environ["PERSONAL_HARNESS_HOME"] = str(home)
            again = write_context("RUN", "")
            self.assertTrue(again["cached"])

    def test_rules_cut_on_a_line(self):
        cut = fit_rules("aaa\nbbb\nccc\n", 8)
        self.assertLessEqual(len(cut), 8)
        self.assertTrue(cut.endswith("aaa") or cut.endswith("bbb"))
