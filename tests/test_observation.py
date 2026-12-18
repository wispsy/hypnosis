import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hypnosis.observation import artifact_path, read_experiment


def fixture(directory):
    root = Path(directory)
    relative = "session-04-hero-001/artifact.json"
    sidecar = root / relative
    sidecar.parent.mkdir()
    sidecar.write_text(json.dumps({"model_id": "hero", "checkpoint": {"sha256": "a" * 64}}))
    state = {
        "session": "HERO-SESSION-04", "status": "running", "phase": "hero",
        "started_utc": "2026-12-18T06:00:00+00:00", "deadline_utc": "2026-12-18T16:00:00+00:00",
        "heartbeat_utc": "2026-12-18T06:03:00+00:00",
        "progress": {"step": 128, "tokens": 4000, "loss": 2.2},
        "phases": {"hero": {"artifact": relative}},
    }
    (root / "session.json").write_text(json.dumps(state))

    def point(step, loss):
        return {
            "step": step, "tokens": step * 30, "training_probe": {"loss": loss - .2},
            "heldout": {
                cohort: {split: {"loss": loss} for split in ("validation", "test")}
                for cohort in ("general_heldout", "coding_heldout")
            },
        }

    (root / "curves.json").write_text(json.dumps({"phases": {"hero": [point(1, 3.0), point(128, 2.2)]}}))
    return root


class ObservationTests(unittest.TestCase):
    def test_reopens_curves_and_builds_live_comparison(self):
        with TemporaryDirectory() as directory:
            root = fixture(directory)
            report = read_experiment(root)
            self.assertEqual(report["progress"]["tokens"], 4000)
            self.assertEqual(report["checkpoints"][0]["model"], "hero")
            self.assertEqual(report["curves"]["hero"][-1]["general_heldout"], 2.2)
            comparison = report["comparison"]["hero"]["general_heldout"]["test"]
            self.assertEqual((comparison["prior"]["loss"], comparison["current"]["loss"]), (3, 2.2))
            with self.assertRaises(ValueError):
                artifact_path(root, "../artifact.json")

    def test_carets_views_and_checkpoint_navigation(self):
        from carets import KeyMsg
        from carets.testing import TestProgram
        from hypnosis.observation_terminal import ExperimentDashboard, sparkline

        async def check(root):
            model = ExperimentDashboard(root)
            async with TestProgram(model) as app:
                model.program = app.program
                await app.send(KeyMsg("2"))
                self.assertIn("General", model.curves())
                self.assertTrue(sparkline([3, 2.2]).endswith("▁"))
                await app.send(KeyMsg("3"))
                self.assertIn("hero", model.checkpoints())
                await app.send(KeyMsg("4"))
                self.assertIn("3.0000 → 2.2000", model.comparison())
                await app.resize(24, 6)
                app.assert_fits(24, 6)

        with TemporaryDirectory() as directory:
            asyncio.run(check(fixture(directory)))
