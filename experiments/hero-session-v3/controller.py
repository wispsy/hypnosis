"""Operate the selected frozen Hero Nano experiment on the training host."""

import argparse
from contextlib import contextmanager
from datetime import UTC, datetime
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import time

from function_sequence import CheckpointStore
from hypnosis.checkpoints import CheckpointCollection, index_run
from hypnosis.data import load_corpus
from hypnosis.training import JobConfig, _read, _write, run_job
from thoughtform.artifacts import load_artifact
from thoughtformula import load_training_checkpoint


HOUR = 3600
GIB = 1024**3
TERMINAL = {"completed", "budget-limited"}


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, UTC).isoformat()


def notify(message):
    address = os.getenv("NOTIFY_SOCKET")
    if address:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
            channel.sendto(message.encode(), address.replace("@", "\0", 1) if address[0] == "@" else address)


@contextmanager
def session_lock(directory):
    with (directory / "session.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def host_pressure(directory):
    if shutil.disk_usage(directory).free < 5 * GIB:
        return "less than 5 GiB of free training storage"
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    if int(memory["MemAvailable"].split()[0]) < 2 * GIB // 1024:
        return "less than 2 GiB of available host memory"
    thermal = Path("/sys/class/thermal")
    package_sensors = [
        sensor / "temp" for sensor in thermal.glob("thermal_zone*")
        if (sensor / "type").read_text().strip() == "x86_pkg_temp"
    ]
    if not package_sensors:
        return "CPU package temperature unavailable"
    if max(int(sensor.read_text()) for sensor in package_sensors) >= 82_000:
        return "CPU package temperature at least 82 C"
    if any(
        float(entry.read_text().split()[1].split("=")[1]) >= 10
        for entry in (Path("/proc/pressure/memory"), Path("/proc/pressure/io"))
        if entry.exists()
    ):
        return "memory or I/O pressure"
    return None


class Session:
    def __init__(self, root, name):
        self.root = root
        self.name = name
        self.qualification = name == "qualification"
        self.directory = root / "state" / name
        self.directory.mkdir(exist_ok=True)
        self.database = self.directory / "checkpoints.sqlite"
        self.corpus = root / "inputs" / "corpus"
        self.priors = root / "priors"
        self.status_path = self.directory / "session.json"
        self.stop_requested = False
        self.next_pressure_check = 0.0
        self.pressure = None

    def publish(self, **fields):
        self.status.update(fields, heartbeat_utc=utc(time.time()))
        _write(self.status_path, self.status)
        notify(f"WATCHDOG=1\nSTATUS={self.status['status']} ({self.status.get('phase', 'startup')})")

    def on_signal(self, _signum, _frame):
        self.stop_requested = True

    @property
    def experiment_id(self):
        return "HERO-QUALIFICATION" if self.qualification else "HERO-SESSION-03"

    def baseline_metrics(self, phase):
        prior = "hero-continued" if phase == "hero" else "hero-coding"
        return _read(self.priors / prior / "evaluation.json")

    def qualify(self, identity):
        if not self.qualification:
            qualification = _read(self.root / "state" / "qualification" / "session.json")
            if qualification["status"] != "completed" or qualification["identity"] != identity:
                raise ValueError("This input and runtime require supervised qualification")

    def phase_source(self, phase, hero=None):
        return self.priors / "hero-continued" / "artifact.json" if phase == "hero" else hero

    def chunk_lineage(self, phase, source, previous):
        parent = source if phase == "coding" and previous is None else None
        continuation = previous or (source if phase == "hero" else None)
        return parent, continuation

    def step_observed(self, path, event):
        """Hook for independent inspection after a committed optimizer boundary."""

    def preflight(self):
        runtime = _read(self.root / "runtime" / "identity.json")
        corpus, _ = load_corpus(self.corpus)
        prior = load_artifact(self.priors / "hero-continued" / "artifact.json")
        coding = load_artifact(self.priors / "hero-coding" / "artifact.json")
        if prior.receipt["corpus_sha256"] != corpus["sha256"] or coding.receipt["corpus_sha256"] != corpus["sha256"]:
            raise ValueError("Selected prior checkpoints use a different corpus")
        if prior.receipt["tokenizer_sha256"] != coding.receipt["tokenizer_sha256"]:
            raise ValueError("Selected prior checkpoints use different tokenizers")
        if coding.receipt["parent_sha256"] != prior.receipt["checkpoint"]["sha256"]:
            raise ValueError("Prior coding specialization does not descend from the selected Hero")
        return {
            "runtime": runtime,
            "corpus_sha256": corpus["sha256"],
            "tokenizer_sha256": prior.receipt["tokenizer_sha256"],
            "prior_hero_sha256": prior.receipt["checkpoint"]["sha256"],
            "prior_coding_sha256": coding.receipt["checkpoint"]["sha256"],
        }

    def resume(self, path):
        """Reconcile an uncertain workflow with its committed native optimizer boundary."""
        workflow = CheckpointStore(path / "workflow.json")
        record = workflow.read()
        lock = workflow.lock_path
        if lock.exists():
            try:
                pid = int(lock.read_text().removeprefix("pid=").strip())
                os.kill(pid, 0)
            except ProcessLookupError:
                # Session flock excludes concurrent owners. Preserve stale lock evidence.
                lock.rename(path / f"workflow.stale-{time.time_ns()}")
            else:
                raise RuntimeError("Uncertain workflow still has a live owner")
        if record is None or record["active_step"] is None:
            return False
        stage = record["active_step"]
        if stage not in {"prepare", "train", "evaluate", "register"}:
            raise ValueError("Unknown uncertain workflow stage")
        boundary = path / "latest.tft"
        historical = sorted((path / "checkpoints").glob("step-*/artifact.json"))
        if boundary.exists():
            model, _, _, native, _ = load_training_checkpoint(boundary)
            if model.total_steps != native.step or (
                historical and load_artifact(historical[-1]).state.step > native.step
            ):
                raise ValueError("Interrupted job has inconsistent optimizer progress")
            self.publish(recovered_boundary={"step": native.step, "tokens": native.tokens})
        elif historical or (path / "model.tft").exists() or stage in {"evaluate", "register"}:
            raise ValueError("Interrupted workflow has effects without a native recovery checkpoint")
        if stage in {"evaluate", "register"}:
            load_artifact(path / "artifact.json")
        print(json.dumps({"event": "workflow-recovery", "stage": stage, "boundary": self.status.get("recovered_boundary")}), flush=True)
        return True

    def update_pressure(self):
        now = time.monotonic()
        if now >= self.next_pressure_check:
            self.next_pressure_check = now + 3
            self.pressure = host_pressure(self.directory)
        return self.pressure

    def stopped(self, cutoff):
        return self.stop_requested or time.time() >= cutoff or self.update_pressure() is not None

    def run_chunk(self, phase, source, previous, active):
        path = self.directory / active["name"]
        cutoff = active["until"]
        prior_name = "hero-continued" if phase == "hero" else "hero-coding"
        config = _read(self.priors / prior_name / "job.json")["config"]
        config.update(
            run_id=active["name"], max_steps=active["steps"], max_seconds=active["seconds"],
            checkpoint_interval=active["checkpoint_interval"],
        )
        retry = self.resume(path)
        parent, continuation = self.chunk_lineage(phase, source, previous)

        def observe(event):
            if event["kind"] == "step":
                self.publish(progress=event)
                print(json.dumps(event), flush=True)
                self.step_observed(path, event)
                if self.qualification and phase == "hero" and not self.status.get("qualification_killed"):
                    # Only interrupt after an immutable artifact and native state both reload.
                    history = sorted((path / "checkpoints").glob("step-*/artifact.json"))
                    if history:
                        checkpoint = load_artifact(history[-1])
                        self.publish(qualification_killed={
                            "step": checkpoint.state.step, "tokens": checkpoint.state.tokens,
                            "sha256": checkpoint.receipt["checkpoint"]["sha256"],
                        })
                        os.kill(os.getpid(), signal.SIGKILL)
            else:
                notify("WATCHDOG=1")

        result = run_job(
            self.corpus, path, JobConfig(**config), parent_artifact=parent,
            continue_artifact=continuation, retry=retry, observer=observe,
            stop=lambda: self.stopped(cutoff),
        )
        index_run(path, self.database, self.directory)
        if result["status"] == "paused":
            reason = "operator stop requested" if self.stop_requested else self.pressure or "chunk cutoff"
            self.publish(status="interrupted", reason=reason)
            return None
        if result["status"] not in {"completed", "limited"}:
            raise RuntimeError(f"Unexpected numerical job outcome {result['status']}")
        return path / "artifact.json"

    def last_boundary(self, phase):
        item = self.status.get("phases", {}).get(phase)
        return self.directory / item["artifact"] if item else None

    def remember(self, phase, path):
        model = load_artifact(path)
        self.status["phases"][phase] = {
            "artifact": str(path.relative_to(self.directory)),
            "step": model.state.step, "tokens": model.state.tokens,
            "sha256": model.receipt["checkpoint"]["sha256"],
        }
        self.publish(active=None)

    def run_phase(self, phase, source, cutoff):
        self.publish(phase=phase)
        while not self.stop_requested:
            previous = self.last_boundary(phase)
            active = self.status.get("active")
            if active is None:
                now = time.time()
                if now + 20 >= cutoff or (self.qualification and previous is not None):
                    return previous
                if self.update_pressure():
                    self.publish(status="interrupted", reason=self.pressure)
                    time.sleep(5)
                    continue
                sequence = self.status["next_sequence"]
                end = min(cutoff - 15, now + (120 if self.qualification else 2400))
                steps = (23 if phase == "hero" else 4) if self.qualification else 6000
                active = {
                    "name": f"{self.name}-{phase}-{sequence:03d}", "until": end,
                    "seconds": max(1, end - now - 12), "steps": steps,
                    "checkpoint_interval": 25 if self.qualification and phase == "hero" else 1 if self.qualification else 50,
                }
                self.publish(active=active, next_sequence=sequence + 1, status="running", reason=None)
            result = self.run_chunk(phase, source, previous, active)
            if result is not None:
                self.remember(phase, result)
                continue
            if self.stop_requested:
                break
            if time.time() >= active["until"]:
                history = sorted((self.directory / active["name"] / "checkpoints").glob("step-*/artifact.json"))
                if history:
                    self.remember(phase, history[-1])
                else:
                    self.publish(active=None)
            elif self.pressure:
                while not self.stop_requested and time.time() < active["until"] and self.update_pressure():
                    self.publish(status="interrupted", reason=self.pressure)
                    time.sleep(5)
                self.publish(status="running", reason=None)
        return self.last_boundary(phase)

    def finalize(self, hero, coding):
        self.publish(phase="evaluation")
        candidates = {"hero": hero, "coding": coding}
        comparison = {}
        for phase, artifact in candidates.items():
            report_path = artifact.parent / "evaluation.json"
            if report_path.exists():
                current = _read(report_path)
            else:
                from hypnosis.evaluation import thoughtformula_metrics
                from hypnosis.selection import is_coding

                checkpoint = load_artifact(artifact)
                _, documents = load_corpus(self.corpus)
                current = {
                    name: thoughtformula_metrics(
                        checkpoint.model, checkpoint.tokenizer,
                        [doc for doc in documents if is_coding(doc) == coding],
                        block_size=32, max_sequences=16,
                    )
                    for name, coding in (("general_heldout", False), ("coding_heldout", True))
                }
            baseline = self.baseline_metrics(phase)
            for cohort in ("general_heldout", "coding_heldout"):
                for split in ("validation", "test"):
                    for field in ("selected_ids", "selected_window_indexes", "tokens"):
                        if current[cohort][split][field] != baseline[cohort][split][field]:
                            raise ValueError("Held-out sample differs from the prior candidate")
            metric_fields = ("loss", "perplexity", "tokens", "sequences", "coverage")
            comparison[phase] = {
                cohort: {
                    split: {
                        "prior": {key: baseline[cohort][split][key] for key in metric_fields},
                        "current": {key: current[cohort][split][key] for key in metric_fields},
                        "loss_delta": current[cohort][split]["loss"] - baseline[cohort][split]["loss"],
                    }
                    for split in ("validation", "test")
                }
                for cohort in ("general_heldout", "coding_heldout")
            }
        _write(self.directory / "comparison.json", comparison)
        with CheckpointCollection(self.database, self.directory) as collection:
            if not collection.page(limit=1)["checkpoints"]:
                raise ValueError("Checkpoint collection is empty after indexing")
        if self.qualification:
            killed = self.status["qualification_killed"]
            recovered = self.status["recovered_boundary"]
            if (killed["step"], killed["tokens"]) != (recovered["step"], recovered["tokens"]):
                raise ValueError("Sacrificial retry did not recover the checkpointed optimizer boundary")
            if load_artifact(hero).state.step <= killed["step"] or load_artifact(coding).state.step <= 0:
                raise ValueError("Sacrificial training did not advance both optimizer trajectories")
        backup = self.root / "backups" / self.name
        backup.mkdir(exist_ok=True)
        for phase, source in candidates.items():
            destination = backup / phase
            destination.mkdir(exist_ok=True)
            for name in ("artifact.json", "context.json", "model.tft"):
                temporary = destination / (name + ".tmp")
                shutil.copyfile(source.parent / name, temporary)
                temporary.replace(destination / name)
            copied = load_artifact(destination / "artifact.json")
            if copied.receipt["checkpoint"]["sha256"] != self.status["phases"][phase]["sha256"]:
                raise ValueError("Backup checkpoint differs from the selected candidate")
        shutil.copyfile(self.directory / "comparison.json", backup / "comparison.json")
        self.publish(status="completed", finished_utc=utc(time.time()), reason=None)

    def run(self):
        identity = self.preflight()
        if self.status_path.exists():
            self.status = _read(self.status_path)
            if self.status["identity"] != identity:
                raise ValueError("Session identity changed")
            if self.status["status"] in TERMINAL:
                notify(f"READY=1\nSTATUS={self.status['status']} (reopened)")
                return
            self.status["starts"] += 1
            if self.status["starts"] > 4:
                self.publish(status="failed", reason="supervised start ceiling reached")
                raise RuntimeError("Supervised start ceiling reached")
        else:
            self.qualify(identity)
            start = time.time()
            offsets = (160, 280, 330) if self.qualification else (6 * HOUR, 9.5 * HOUR, 10 * HOUR)
            self.status = {
                "session": self.experiment_id,
                "identity": identity, "started_utc": utc(start),
                "hero_cutoff": start + offsets[0], "coding_cutoff": start + offsets[1],
                "deadline": start + offsets[2], "deadline_utc": utc(start + offsets[2]),
                "starts": 1, "phases": {}, "next_sequence": 1, "active": None,
            }
        self.publish(status="running", reason=None)
        notify("READY=1")
        try:
            remaining = self.status["deadline"] - time.time()
            if remaining <= 0:
                self.publish(status="budget-limited", reason="original session deadline reached")
                return

            def deadline(_signum, _frame):
                raise TimeoutError("original session deadline reached")

            signal.signal(signal.SIGALRM, deadline)
            signal.setitimer(signal.ITIMER_REAL, remaining)
            hero = self.last_boundary("hero")
            if self.status.get("phase") not in {"coding", "evaluation"}:
                hero = self.run_phase("hero", self.phase_source("hero"), self.status["hero_cutoff"])
            if not self.stop_requested and hero is not None:
                coding = self.run_phase("coding", self.phase_source("coding", hero), self.status["coding_cutoff"])
                if not self.stop_requested and coding is not None:
                    self.finalize(hero, coding)
                    return
            if self.stop_requested:
                self.publish(status="interrupted", reason="operator stop requested")
            else:
                self.publish(status="budget-limited", reason="both phases did not produce a retained candidate")
        except TimeoutError:
            self.publish(status="budget-limited", reason="original session deadline reached")
        except Exception as error:
            self.publish(status="failed", reason=type(error).__name__)
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("name", choices=("qualification", "session-03"))
    arguments = parser.parse_args()
    session = Session(arguments.root, arguments.name)
    signal.signal(signal.SIGTERM, session.on_signal)
    signal.signal(signal.SIGINT, session.on_signal)
    with session_lock(session.directory):
        session.run()


if __name__ == "__main__":
    main()
