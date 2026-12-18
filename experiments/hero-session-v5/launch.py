"""Launch the two independently audited Session 05 continuations."""
from argparse import ArgumentParser
from pathlib import Path
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from convergence import ConvergenceSession, Session, artifact_hash, session_lock, sha256
from hypnosis.data import load_corpus
from hypnosis.training import _read
from thoughtform.artifacts import load_artifact


class NextSession(ConvergenceSession):
    def __init__(self, root):
        Session.__init__(self, root, "session-05")
        self.previous = root / "state/session-04"
        self.baseline_paths = {}
        self.curves_path = self.directory / "curves.json"

    @property
    def experiment_id(self):
        return "HERO-SESSION-05"

    def preflight(self):
        receipt = self.previous / "session.json"
        selection_path = self.previous / "session-05-selection.json"
        audit = _read(selection_path)
        prior = _read(receipt)
        if prior["status"] != "completed" or audit["session_sha256"] != sha256(receipt) or audit["identity"] != prior["identity"]:
            raise ValueError("Session 04 audit or completed receipt differs")
        runtime = _read(self.root / "runtime/identity.json")
        corpus, self.documents = load_corpus(self.corpus)
        if runtime != audit["identity"]["runtime"] or corpus["sha256"] != audit["identity"]["corpus_sha256"]:
            raise ValueError("The frozen runtime or corpus changed")
        self.baseline_audit = audit["selection"]
        hashes = {}
        for phase, model in (("hero", "hero"), ("coding", "hero-coding")):
            choice = self.baseline_audit[phase]
            path = (self.root / choice["artifact"]).resolve(strict=True)
            if not any(path.is_relative_to(self.root / "state" / session) for session in ("session-03", "session-04")):
                raise ValueError("Continuation path leaves its audited sessions")
            artifact = load_artifact(path)
            if (artifact_hash(artifact) != choice["sha256"] or artifact.recipe.model_id != model or
                    artifact.receipt["corpus_sha256"] != corpus["sha256"] or
                    artifact.receipt["tokenizer_sha256"] != audit["identity"]["tokenizer_sha256"]):
                raise ValueError("The independently selected continuation checkpoint changed")
            self.baseline_paths[phase] = path
            hashes[phase] = artifact_hash(artifact)
        return {
            "runtime": runtime, "corpus_sha256": corpus["sha256"],
            "tokenizer_sha256": audit["identity"]["tokenizer_sha256"],
            "prior_checkpoint_sha256": hashes, "baseline_audit_sha256": sha256(selection_path),
            "operations": {name: sha256(Path(__file__).with_name(name)) for name in
                           ("launch.py", "controller.py", "convergence.py")},
        }

    def baseline_metrics(self, phase):
        return self.baseline_audit[phase]["metrics"]


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--preflight", action="store_true")
    arguments = parser.parse_args()
    session = NextSession(arguments.root)
    if arguments.preflight:
        session.preflight()
        print("Both independently audited Nano continuations reopen.")
    else:
        signal.signal(signal.SIGTERM, session.on_signal)
        signal.signal(signal.SIGINT, session.on_signal)
        with session_lock(session.directory):
            session.run()
