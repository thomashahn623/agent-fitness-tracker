from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path

from tracker_core.cli import REPO_ROOT, main
from tracker_core.storage import TrackerError, add_meal, add_weight, all_meals, assert_safe_new_data_dir, init_data_dir


class TrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.data = Path(self.temp.name) / "private-data"
        init_data_dir(self.data, REPO_ROOT, {"daily_calorie_target": "2200", "protein_target_g": "150"})

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_init_refuses_non_empty_directory(self) -> None:
        target = Path(self.temp.name) / "existing"; target.mkdir(); (target / "note.txt").write_text("private", encoding="utf-8")
        with self.assertRaisesRegex(TrackerError, "non-empty"):
            init_data_dir(target, REPO_ROOT, {})

    def test_init_refuses_project_path(self) -> None:
        with self.assertRaisesRegex(TrackerError, "outside the repository"):
            assert_safe_new_data_dir(REPO_ROOT / "tracker-data", REPO_ROOT)

    def test_project_pointer_resolves_data_dir_for_later_commands(self) -> None:
        project = Path(self.temp.name) / "claude-project"; project.mkdir()
        linked_data = Path(self.temp.name) / "linked-private-data"
        previous = Path.cwd()
        try:
            os.chdir(project)
            self.assertEqual(main(["init", "--data-dir", str(linked_data)]), 0)
            self.assertTrue((project / ".tracker-data-dir").exists())
            self.assertEqual(main(["meal", "add", "--name", "Photo meal", "--kcal", "300", "--protein-g", "20", "--source", "photo-label"]), 0)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["status"]), 0)
            self.assertIn("300 kcal", output.getvalue())
        finally:
            os.chdir(previous)

    def test_planned_meal_is_not_actual_until_confirmed(self) -> None:
        record_id = add_meal(self.data, when=datetime.now().astimezone(), name="Dinner", kcal=600, protein_g=30, status="planned", source="estimate")
        output = io.StringIO()
        with redirect_stdout(output):
            main(["status", "--data-dir", str(self.data)])
        self.assertIn("Today actual: 0 kcal", output.getvalue())
        self.assertIn("Planned forecast: 600 kcal", output.getvalue())
        main(["meal", "confirm", "--data-dir", str(self.data), record_id])
        self.assertEqual(all_meals(self.data)[0]["status"], "actual")

    def test_calibration_dry_run_and_explicit_apply(self) -> None:
        start = datetime(2026, 1, 1, 8, 0)
        for offset in range(21):
            add_meal(self.data, when=start + timedelta(days=offset), name="Meal", kcal=2000, protein_g=140, status="actual", source="test")
        for offset, kg in ((0, 90), (10, 89.5), (21, 89)):
            add_weight(self.data, when=start + timedelta(days=offset), kg=kg, condition="fasted")
        output = io.StringIO()
        with redirect_stdout(output):
            main(["calibrate", "--data-dir", str(self.data), "--dry-run"])
        self.assertIn("Dry run only", output.getvalue())
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main(["calibrate", "--data-dir", str(self.data), "--apply"])
        self.assertEqual(code, 2)
        self.assertIn("--apply --yes", stderr.getvalue())
        self.assertEqual(main(["calibrate", "--data-dir", str(self.data), "--apply", "--yes"]), 0)
        self.assertEqual(len(list((self.data / "profile-history").glob("*.yaml"))), 1)

    def test_validate_rejects_malformed_numeric_data(self) -> None:
        path = self.data / "meals" / "2026-KW01.md"
        path.write_text("# Meals\n\n| id | local_time | name | kcal | protein_g | status | source |\n|---|---|---|---:|---:|---|---|\n| x | 2026-01-01T08:00 | bad | nope | 1 | actual | test |\n", encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main(["validate", "--data-dir", str(self.data)])
        self.assertEqual(code, 2)
        self.assertIn("invalid meal record", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
