"""Reopen persistent experiment receipts without starting a training job."""

from datetime import UTC, datetime
from pathlib import Path

from .training import _read


PHASES = ("hero", "coding")
COHORTS = ("general_heldout", "coding_heldout")
MAX_CHECKPOINTS = 128


def artifact_path(root, relative):
    candidate = (root / relative).resolve()
    if candidate.name != "artifact.json" or not candidate.is_relative_to(root):
        raise ValueError("Checkpoint selection must stay inside the experiment directory")
    return candidate


def read_experiment(directory):
    root = Path(directory).resolve()
    state = _read(root / "session.json")
    saved_curves = root / "curves.json"
    phases = _read(saved_curves)["phases"] if saved_curves.exists() else {}
    curves = {}
    for phase in PHASES:
        points = phases.get(phase, [])
        curves[phase] = [
            {
                "step": row["step"], "tokens": row["tokens"],
                "training": row.get("training_probe", {}).get("loss"),
                **{cohort: row["heldout"][cohort]["validation"]["loss"] for cohort in COHORTS},
            }
            for row in points[:MAX_CHECKPOINTS]
        ]
    paths = set(root.glob("session-*-*/artifact.json"))
    for row in state.get("phases", {}).values():
        paths.add(artifact_path(root, row["artifact"]))
    if state.get("active"):
        job = (root / state["active"]["name"]).resolve()
        if job.parent != root:
            raise ValueError("Active job must be inside its experiment")
        paths.update(job.glob("checkpoints/step-*/artifact.json"))
    items = []
    for path in sorted(paths, reverse=True)[:MAX_CHECKPOINTS]:
        safe_path = artifact_path(root, path.relative_to(root))
        receipt = _read(safe_path, 65536)
        items.append({
            "artifact": str(safe_path.relative_to(root)), "model": receipt["model_id"],
            "checkpoint_sha256": receipt["checkpoint"]["sha256"],
        })
    comparison_file = root / "comparison.json"
    comparison = _read(comparison_file) if comparison_file.exists() else {}
    if not comparison:
        for phase in PHASES:
            points = phases.get(phase, [])
            if len(points) >= 2:
                before, after = points[0]["heldout"], points[-1]["heldout"]
                comparison[phase] = {
                    cohort: {
                        split: {"prior": before[cohort][split], "current": after[cohort][split]}
                        for split in ("validation", "test")
                    }
                    for cohort in COHORTS
                }
    start = datetime.fromisoformat(state["started_utc"])
    deadline = datetime.fromisoformat(state["deadline_utc"])
    end = datetime.fromisoformat(state["finished_utc"]) if state.get("finished_utc") else datetime.now(UTC)
    progress = state.get("progress", {})
    return {
        "status": "completed", "session": state["session"], "state": state["status"],
        "phase": state.get("phase"), "heartbeat_utc": state["heartbeat_utc"],
        "elapsed_seconds": max(0, round((end - start).total_seconds())),
        "remaining_seconds": max(0, round((deadline - end).total_seconds())) if not state.get("finished_utc") else 0,
        "progress": {name: progress.get(name) for name in ("step", "tokens", "loss")},
        "curves": curves, "checkpoints": items, "comparison": comparison,
    }


def verify_checkpoint(directory, relative):
    from thoughtform.artifacts import load_artifact

    root = Path(directory).resolve()
    artifact = load_artifact(artifact_path(root, relative))
    return {
        "artifact": relative, "checkpoint_sha256": artifact.receipt["checkpoint"]["sha256"],
        "model": artifact.recipe.model_id, "step": artifact.state.step, "tokens": artifact.state.tokens,
    }
