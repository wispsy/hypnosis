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
    sidecar.write_text(json.dumps({
        "model_id": "hero", "recipe_sha256": "c" * 64, "parent_sha256": None,
        "checkpoint": {"file": "model.tft", "sha256": "a" * 64},
    }))
    (sidecar.parent / "model.tft").write_bytes(b"fixture has no native weights")
    (sidecar.parent / "context.json").write_text(json.dumps({"continued_from_sha256": "d" * 64}))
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

    def test_transient_sidecar_and_unfinished_session_are_not_completion(self):
        with TemporaryDirectory() as directory:
            root = fixture(directory)
            newest = root / "session-04-hero-002"
            newest.mkdir()
            (newest / "artifact.json").write_text('{"checkpoint":')
            report = read_experiment(root)
            self.assertEqual(report["status"], "observed")
            self.assertEqual(report["state"], "running")
            self.assertEqual(len(report["checkpoints"]), 1)
            receipt = root / "session.json"
            state = json.loads(receipt.read_text())
            state.update(status="completed", finished_utc="2026-12-18T14:00:00+00:00")
            receipt.write_text(json.dumps(state))
            self.assertEqual(read_experiment(root)["state"], "incomplete")

    def test_matches_complete_samples_to_the_active_job(self):
        with TemporaryDirectory() as directory:
            root = fixture(directory)
            receipt = root / "session.json"
            state = json.loads(receipt.read_text())
            state["active"] = {"name": "session-04-hero-001"}
            receipt.write_text(json.dumps(state))
            log = root / "host.jsonl"
            samples = [
                {"training": {"progress": {"run_id": "session-04-hero-001",
                                            "step": step, "tokens": step * 30,
                                            "journal_timestamp_us": timestamp}}}
                for step, timestamp in ((100, 1_000_000), (120, 11_000_000))
            ]
            log.write_text("".join(json.dumps(sample) + "\n" for sample in samples) + '{"latest":')
            jobs = root / "qualification.json"
            jobs.write_text(json.dumps([{
                "platform": "Windows x64", "job_id": 7, "started_utc": "2026-12-18T05:59:00+00:00",
                "finished_utc": "2026-12-18T06:02:00+00:00",
            }]))
            report = read_experiment(root, host_log=log, qualification_log=jobs)
            self.assertEqual(report["throughput"]["tokens_per_second"], 60)
            self.assertEqual(report["qualification_overlap"][0]["overlap_seconds"], 120)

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
