"""Run the frozen balanced-v2 control of HERO-SESSION-06."""

import argparse
from pathlib import Path
import signal
import sys

from hypnosis.data import load_corpus
from hypnosis.training import _read
from thoughtform.artifacts import load_artifact

OPERATIONS = Path(__file__).resolve().parent
PREVIOUS_OPERATIONS = OPERATIONS.with_name("session-05")
sys.path.insert(0, str(PREVIOUS_OPERATIONS))
from convergence import ConvergenceSession, Session, artifact_hash, session_lock, sha256


class FrozenControl(ConvergenceSession):
    def __init__(self, root):
        Session.__init__(self, root, "session-06")
        self.baseline_paths = {}
        self.baseline = {}
        self.curves_path = self.directory / "curves.json"

    @property
    def experiment_id(self):
        return "HERO-SESSION-06"

    def preflight(self):
        prior_path = self.root / "state/session-05/session.json"
        curve_path = prior_path.with_name("curves.json")
        prior = _read(prior_path)
        audit_path = OPERATIONS / "selection.json"
        audit = _read(audit_path)
        if (prior["session"], prior["status"], prior["active"]) != ("HERO-SESSION-05", "completed", None):
            raise ValueError("Session 05 has no completed receipt")
        if (audit["session_sha256"], audit["curves_sha256"]) != (sha256(prior_path), sha256(curve_path)):
            raise ValueError("Session 05 evidence changed")
        identity = prior["identity"]
        runtime = _read(self.root / "runtime/identity.json")
        corpus, self.documents = load_corpus(self.corpus)
        if runtime != identity["runtime"] or corpus["sha256"] != identity["corpus_sha256"]:
            raise ValueError("Frozen runtime or corpus changed")
        for name, digest in identity["operations"].items():
            if sha256(PREVIOUS_OPERATIONS / name) != digest:
                raise ValueError("The reused operations changed")
        curves = _read(curve_path)["phases"]
        hashes = {}
        for phase, model, cohort in (("hero", "hero", "general_heldout"), ("coding", "hero-coding", "coding_heldout")):
            choice = audit["selected"][phase]
            selected = min(curves[phase], key=lambda row: (row["heldout"][cohort]["validation"]["loss"], -row["step"]))
            path = (self.root / choice["artifact"]).resolve(strict=True)
            if not any(path.is_relative_to(self.root / "state" / name) for name in ("session-03", "session-04", "session-05")):
                raise ValueError("Selection leaves its audited session directories")
            artifact = load_artifact(path)
            if (
                artifact_hash(artifact) != selected["checkpoint_sha256"]
                or (artifact.state.step, artifact.state.tokens) != (selected["step"], selected["tokens"])
                or artifact.recipe.model_id != model
                or artifact.receipt["corpus_sha256"] != corpus["sha256"]
                or artifact.receipt["tokenizer_sha256"] != identity["tokenizer_sha256"]
            ):
                raise ValueError("Selected native boundary changed")
            self.baseline_paths[phase] = path
            self.baseline[phase] = choice["heldout"]
            hashes[phase] = artifact_hash(artifact)
        return {
            "experiment": "frozen-balanced-v2-control",
            "allocation_seconds": {"hero": 28800, "coding": 5400, "evaluation": 1800},
            "runtime": runtime,
            "corpus_sha256": corpus["sha256"],
            "tokenizer_sha256": identity["tokenizer_sha256"],
            "prior_checkpoint_sha256": hashes,
            "baseline_audit_sha256": sha256(audit_path),
            "operations": {**identity["operations"], "session-06-launch.py": sha256(Path(__file__))},
        }

    def publish(self, **fields):
        if fields.get("status") == "running" and "heartbeat_utc" not in self.status:
            start = self.status["deadline"] - 10 * 3600
            self.status["hero_cutoff"] = start + 8 * 3600
        super().publish(**fields)

    def baseline_metrics(self, phase):
        return self.baseline[phase]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    session = FrozenControl(args.root)
    if args.preflight:
        identity = session.preflight()
        print("Reopened both validation-selected control baselines", identity["prior_checkpoint_sha256"])
    else:
        signal.signal(signal.SIGTERM, session.on_signal)
        signal.signal(signal.SIGINT, session.on_signal)
        with session_lock(session.directory):
            session.run()
