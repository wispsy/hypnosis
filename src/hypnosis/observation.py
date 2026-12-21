"""Reopen persistent experiment receipts without starting a training job."""

from datetime import UTC, datetime
import json
from pathlib import Path

from .training import _read


PHASES = ("hero", "coding")
COHORTS = ("general_heldout", "coding_heldout")
MAX_CHECKPOINTS = 128
OBSERVATION_BYTES = 256 * 1024
METRICS = ("loss", "perplexity", "tokens", "sequences", "coverage")


def artifact_path(root, relative):
    candidate = (root / relative).resolve()
    if candidate.name != "artifact.json" or not candidate.is_relative_to(root):
        raise ValueError("Checkpoint selection must stay inside the experiment directory")
    return candidate


def _host_samples(path):
    if not path:
        return []
    with Path(path).open("rb") as stream:
        size = stream.seek(0, 2)
        offset = max(0, size - OBSERVATION_BYTES)
        stream.seek(offset)
        lines = stream.read(OBSERVATION_BYTES).split(b"\n")
    return [json.loads(line) for line in lines[bool(offset):-1] if line][-12:]


def _telemetry(samples, run_id):
    if not samples:
        return None, None
    last = samples[-1]
    host = {key: last.get(key) for key in
            ("observed_utc", "memory_kib", "vm_counters", "root_free_bytes", "pressure", "thermal_zones")}
    progress = [
        sample["training"]["progress"] for sample in samples
        if sample.get("training", {}).get("progress") is not None
        and sample["training"]["progress"]["run_id"] == run_id
    ]
    if len(progress) < 2:
        return host, None
    first, latest = progress[0], progress[-1]
    seconds = (latest["journal_timestamp_us"] - first["journal_timestamp_us"]) / 1_000_000
    steps = latest["step"] - first["step"]
    tokens = latest["tokens"] - first["tokens"]
    throughput = {"seconds": seconds, "steps_per_second": steps / seconds, "tokens_per_second": tokens / seconds} if (
        seconds > 0 and steps > 0 and tokens > 0
    ) else None
    return host, throughput


def _overlap(path, start, end):
    if not path:
        return []
    jobs = _read(path, OBSERVATION_BYTES)
    if type(jobs) is not list or len(jobs) > 128:
        raise ValueError("Select a bounded list of qualification job intervals")
    result = []
    for job in jobs:
        if job.get("platform") not in ("Ubuntu x64", "Windows x64"):
            continue
        job_start = datetime.fromisoformat(job["started_utc"])
        job_end = datetime.fromisoformat(job["finished_utc"]) if job.get("finished_utc") else end
        seconds = (min(job_end, end) - max(job_start, start)).total_seconds()
        if seconds > 0:
            result.append({**{key: job.get(key) for key in
                              ("repository", "revision", "platform", "profile", "run_id", "job_id",
                               "status", "queued_utc", "started_utc", "finished_utc")},
                           "overlap_seconds": round(seconds, 3)})
    return result


def _checkpoint(root, path):
    safe_path = artifact_path(root, path.relative_to(root))
    try:
        receipt = _read(safe_path, 65536)
        context_path = safe_path.with_name("context.json")
        if context_path.is_symlink():
            return None
        context = _read(context_path, 65536)
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    checkpoint = receipt["checkpoint"]
    filename = checkpoint["file"]
    if not filename or Path(filename).name != filename or "\\" in filename:
        return None
    checkpoint_path = safe_path.with_name(filename)
    if checkpoint_path.is_symlink() or not checkpoint_path.is_file():
        return None
    return {
        "artifact": str(safe_path.relative_to(root)), "model": receipt["model_id"],
        "checkpoint_sha256": checkpoint["sha256"], "recipe_sha256": receipt["recipe_sha256"],
        "continued_from_sha256": context.get("continued_from_sha256"),
        "parent_sha256": receipt.get("parent_sha256"),
    }


def _comparison(values):
    return {
        phase: {
            cohort: {
                split: {
                    side: {key: row[side][key] for key in METRICS if key in row[side]}
                    for side in ("prior", "current")
                }
                for split, row in splits.items() if split in ("validation", "test")
            }
            for cohort, splits in cohorts.items() if cohort in COHORTS
        }
        for phase, cohorts in values.items() if phase in PHASES
    }


def read_experiment(directory, *, host_log=None, qualification_log=None):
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
            for row in points[-MAX_CHECKPOINTS:]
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
        candidate = _checkpoint(root, path)
        if candidate is not None:
            items.append(candidate)
    comparison_file = root / "comparison.json"
    comparison = _comparison(_read(comparison_file)) if comparison_file.is_file() else {}
    state_name = state["status"]
    if state_name == "completed":
        boundaries = state.get("phases", {})
        published = all(
            phase in boundaries
            and (artifact := _checkpoint(root, root / boundaries[phase]["artifact"])) is not None
            and artifact["checkpoint_sha256"] == boundaries[phase].get("sha256")
            for phase in PHASES
        )
        compared = all(
            set(comparison.get(phase, {})) == set(COHORTS)
            and all(set(splits) == {"validation", "test"} for splits in comparison[phase].values())
            for phase in PHASES
        )
        if not state.get("finished_utc") or not published or not compared:
            state_name = "incomplete"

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
    active = state.get("active") or {}
    host, throughput = _telemetry(_host_samples(host_log), active.get("name"))
    model_id = {"hero": "hero", "coding": "hero-coding"}.get(state.get("phase"))
    active_recipe = next((item["recipe_sha256"] for item in items if item["model"] == model_id), None)
    return {
        "status": "observed", "session": state["session"], "state": state_name,
        "model": model_id, "recipe_sha256": active_recipe,
        "started_utc": state["started_utc"], "deadline_utc": state["deadline_utc"],
        "throughput": throughput, "host": host, "qualification_overlap": _overlap(qualification_log, start, end),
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
