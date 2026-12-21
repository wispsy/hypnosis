"""Continue both audited Nano trajectories with a fixed ten-hour budget."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import signal
import subprocess
import sys

# Systemd installs both scripts in the same root-owned operations directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import Session, session_lock

from hypnosis.data import load_corpus
from hypnosis.evaluation import measure_split, thoughtformula_metrics
from hypnosis.selection import is_coding
from hypnosis.training import _read, _write
from thoughtform.artifacts import load_artifact
from thoughtformula import evaluate, token_sequences


COHORTS = ("general_heldout", "coding_heldout")
SPLITS = ("validation", "test")
SAMPLE_FIELDS = ("selected_ids", "selected_window_indexes", "tokens", "sequences")
METRICS = ("loss", "perplexity", "tokens", "sequences")


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def artifact_hash(artifact):
    return artifact.receipt["checkpoint"]["sha256"]


def matched(measured, baseline):
    if any(measured[key] != baseline[key] for key in SAMPLE_FIELDS):
        raise ValueError("Fixed cohort document windows changed")
    if measured["status"] != "measured":
        raise ValueError("Fixed evaluation cohort has no measurement")
    return {key: measured[key] for key in METRICS}


class ConvergenceSession(Session):
    def __init__(self, root):
        super().__init__(root, "session-04")
        self.previous = root / "state" / "session-03"
        self.baseline_paths = {}
        self.baseline_audit = {}
        self.curves_path = self.directory / "curves.json"

    @property
    def experiment_id(self):
        return "HERO-SESSION-04"

    def preflight(self):
        prior_session = _read(self.previous / "session.json")
        audit = _read(self.previous / "post-experiment-verification.json")
        if prior_session["status"] != "completed" or audit["aggregate"]["status"] != "verified":
            raise ValueError("Session 04 requires the independently audited session 03 candidates")
        if not all(audit["aggregate"]["verified"].values()) or audit["identity"] != prior_session["identity"]:
            raise ValueError("The selected session 03 evidence differs")
        self.baseline_audit = audit["candidate_evidence"]
        runtime = _read(self.root / "runtime" / "identity.json")
        corpus, self.documents = load_corpus(self.corpus)
        if runtime != audit["identity"]["runtime"] or corpus["sha256"] != audit["identity"]["corpus_sha256"]:
            raise ValueError("The frozen runtime or corpus changed")
        checkpoint_hashes = {}
        for phase, model in (("hero", "hero"), ("coding", "hero-coding")):
            row = prior_session["phases"][phase]
            path = (self.previous / row["artifact"]).resolve()
            path.relative_to(self.previous.resolve())
            artifact = load_artifact(path)
            if (artifact.receipt != self.baseline_audit[model]["final"] or
                    artifact_hash(artifact) != row["sha256"] or artifact.recipe.model_id != model or
                    artifact.receipt["tokenizer_sha256"] != audit["identity"]["tokenizer_sha256"] or
                    artifact.receipt["corpus_sha256"] != corpus["sha256"] or
                    artifact.state.step != row["step"] or artifact.state.tokens != row["tokens"]):
                raise ValueError("A selected continuation checkpoint failed identity verification")
            self.baseline_paths[phase] = path
            checkpoint_hashes[phase] = artifact_hash(artifact)
        return {
            "runtime": runtime,
            "corpus_sha256": corpus["sha256"],
            "tokenizer_sha256": audit["identity"]["tokenizer_sha256"],
            "prior_checkpoint_sha256": checkpoint_hashes,
            "baseline_audit_sha256": sha256(self.previous / "post-experiment-verification.json"),
            "operations": {file: sha256(Path(__file__).with_name(file)) for file in ("launch.py", "controller.py")},
        }

    def qualify(self, identity):
        # The preflight just reopened both audited checkpoints with the same installed runtime.
        print(json.dumps({"event": "continuations-verified", "model_ids": ["hero", "hero-coding"]}), flush=True)

    def phase_source(self, phase, hero=None):
        return self.baseline_paths[phase]

    def chunk_lineage(self, phase, source, previous):
        return None, previous or source

    def baseline_metrics(self, phase):
        model = "hero" if phase == "hero" else "hero-coding"
        return self.baseline_audit[model]["independent_final"]

    def publish(self, **fields):
        super().publish(**fields)
        if fields.get("status") == "running" and not getattr(self, "announced", False):
            self.announced = True
            print(json.dumps({
                "event": "session-schedule",
                "session": self.experiment_id,
                "started_utc": self.status["started_utc"],
                "deadline_utc": self.status["deadline_utc"],
            }), flush=True)

    def step_observed(self, path, event):
        if self.status.get("first_verified_checkpoint"):
            return
        history = sorted((path / "checkpoints").glob("step-*/artifact.json"))
        if not history:
            return
        probe = """
import json, sys
from thoughtform.artifacts import load_artifact
a = load_artifact(sys.argv[1])
print(json.dumps({"step": a.state.step, "tokens": a.state.tokens,
                  "checkpoint_sha256": a.receipt["checkpoint"]["sha256"]}))
"""
        verification = subprocess.run(
            [sys.executable, "-I", "-B", "-c", probe, str(history[-1])],
            timeout=30, check=True, capture_output=True, text=True,
        )
        boundary = json.loads(verification.stdout)
        self.publish(first_verified_checkpoint=boundary)
        print(json.dumps({"event": "independent-checkpoint-verified", **boundary}), flush=True)

    def fixed_training_probe(self, phase, artifact):
        training = (
            d for d in self.documents
            if d["split"] == "train" and (phase == "hero" or is_coding(d))
        )
        selected = sorted(training, key=lambda d: (d["content_sha256"], d["id"]))[:64]
        return measure_split(
            selected, "train", max_sequences=16,
            encode_sequences=lambda text: token_sequences(artifact.tokenizer, [text], block_size=32, max_sequences=256),
            score=lambda pairs: evaluate(artifact.model, pairs, block_size=32, max_sequences=16),
        )

    def curve_point(self, phase, path, metrics):
        artifact = load_artifact(path)
        return {
            "checkpoint_sha256": artifact_hash(artifact),
            "step": artifact.state.step, "tokens": artifact.state.tokens,
            "optimizer_seconds": artifact.state.elapsed_seconds,
            "training_probe": self.fixed_training_probe(phase, artifact),
            "heldout": {
                cohort: {
                    split: matched(metrics[cohort][split], self.baseline_metrics(phase)[cohort][split])
                    for split in SPLITS
                }
                for cohort in COHORTS
            },
        }

    def remember(self, phase, path):
        if self.curves_path.exists():
            curves = _read(self.curves_path)
        else:
            curves = {"schema": "hero-convergence/1", "phases": {}}
        if phase not in curves["phases"]:
            curves["phases"][phase] = [self.curve_point(phase, self.baseline_paths[phase], self.baseline_metrics(phase))]
        points = curves["phases"][phase]
        current_metrics = path.with_name("evaluation.json")
        if current_metrics.exists():
            metrics = _read(current_metrics)
        else:
            artifact = load_artifact(path)
            metrics = {
                name: thoughtformula_metrics(
                    artifact.model, artifact.tokenizer,
                    [doc for doc in self.documents if is_coding(doc) == (name == "coding_heldout")],
                    block_size=32, max_sequences=16,
                )
                for name in COHORTS
            }
        point = self.curve_point(phase, path, metrics)
        matched(point["training_probe"], points[0]["training_probe"])
        if point["checkpoint_sha256"] != points[-1]["checkpoint_sha256"]:
            points.append(point)
        _write(self.curves_path, curves)
        super().remember(phase, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    session = ConvergenceSession(args.root)
    if args.preflight:
        session.preflight()
        print("Both independently audited Nano continuations reopen.")
        return
    signal.signal(signal.SIGTERM, session.on_signal)
    signal.signal(signal.SIGINT, session.on_signal)
    with session_lock(session.directory):
        session.run()


if __name__ == "__main__":
    main()
