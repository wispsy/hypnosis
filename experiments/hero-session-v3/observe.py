"""Read verified session checkpoints and closed-field held-out results."""

import argparse
import json
from pathlib import Path
import time

from hypnosis.checkpoints import CheckpointCollection
from hypnosis.training import _read
from thoughtform.artifacts import load_artifact


ROOT = Path("/srv/wispsy/training")


def inspect(directory, qualification=False):
    state = _read(directory / "session.json")
    if qualification and state["status"] != "completed":
        raise ValueError("Supervised qualification has not completed")
    report = {
        key: state.get(key) for key in (
            "session", "status", "phase", "reason", "started_utc", "deadline_utc",
            "heartbeat_utc", "progress", "starts", "qualification_killed", "recovered_boundary",
        )
    }
    report["remaining_seconds"] = max(0, round(state["deadline"] - time.time()))
    database = directory / "checkpoints.sqlite"
    if database.exists():
        with CheckpointCollection(database, directory) as collection:
            report["registered"] = collection.page(limit=8)["checkpoints"]
    artifacts = state["phases"].copy()
    active = state.get("active")
    if active:
        history = sorted((directory / active["name"] / "checkpoints").glob("step-*/artifact.json"))
        if history:
            artifacts["active"] = {"artifact": str(history[-1].relative_to(directory))}
    report["validated"] = {}
    for phase, row in artifacts.items():
        path = directory / row["artifact"]
        identity = load_artifact(path)
        digest = identity.receipt["checkpoint"]["sha256"]
        if "sha256" in row and digest != row["sha256"]:
            raise ValueError("Candidate hash differs from the session receipt")
        report["validated"][phase] = {
            "artifact": row["artifact"], "sha256": digest,
            "step": identity.state.step, "tokens": identity.state.tokens,
        }
    comparison = directory / "comparison.json"
    if comparison.exists():
        report["comparison"] = _read(comparison)
    if qualification and set(report["validated"]) != {"hero", "coding"}:
        raise ValueError("Qualification requires two independently reloadable artifacts")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-qualification", action="store_true")
    args = parser.parse_args()
    session = "qualification" if args.require_qualification else "session-03"
    details = inspect(ROOT / "state" / session, args.require_qualification)
    if args.require_qualification:
        print("Supervised qualification reopened with both native candidates.")
    else:
        print(json.dumps(details, indent=2))
