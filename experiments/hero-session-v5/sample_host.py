"""Collect bounded, read-only Ubuntu host samples for training and CI overlap."""
import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
from shutil import disk_usage
import re
import subprocess
import time


CGROUP = Path("/sys/fs/cgroup")
DISKS = Path("/proc/diskstats")
TRAINING = "wispsy-hero@session-05.service"
RUNNER = "wispsy-ubuntu-pilot.service"
FREE = ("MemAvailable", "MemTotal", "SwapTotal", "SwapFree")
VM = ("pswpin", "pswpout", "oom_kill")
CGROUP_FILES = ("cpu.stat", "cpu.pressure", "cpu.weight", "memory.current", "memory.peak",
                "memory.swap.current", "memory.events", "memory.pressure",
                "io.stat", "io.weight", "io.pressure")


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def command(*args):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=3, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout


def sample_cgroup(path):
    return {name: read(path / name) for name in CGROUP_FILES} if path.is_dir() else None


def selected(path, names):
    result = {}
    for row in (read(path) or "").splitlines():
        key, value, *_ = row.split()
        key = key.rstrip(":")
        if key in names:
            result[key] = int(value)
    return result


def diagnostics():
    raw = command("journalctl", "--no-pager", "-u", TRAINING, "-n", "20",
                  "--output=json", "--output-fields=MESSAGE,__REALTIME_TIMESTAMP")
    progress = None
    events = {}
    for row in (raw or "").splitlines():
        entry = json.loads(row)
        try:
            event = json.loads(entry["MESSAGE"])
        except (KeyError, ValueError, TypeError):
            continue
        if not isinstance(event, dict):
            continue
        timestamp = int(entry["__REALTIME_TIMESTAMP"])
        if event.get("kind") == "step":
            progress = {key: event[key] for key in ("run_id", "step", "tokens", "elapsed_seconds")}
            progress["journal_timestamp_us"] = timestamp
        kind = event.get("event")
        if kind in ("session-schedule", "independent-checkpoint-verified", "workflow-recovery"):
            events[kind] = timestamp
    return {"progress": progress, "event_times_us": events}


def readings():
    vm_scope = next((CGROUP / "machine.slice").glob("*win2k25*.scope"), None)
    groups = {
        "training_parent": CGROUP / "wispsy.slice",
        "training_service": CGROUP / "wispsy.slice/wispsy-training.slice" / TRAINING,
        "linux_runner": CGROUP / "system.slice" / RUNNER,
        "windows_vm": vm_scope,
    }
    guest = command("virsh", "-c", "qemu:///system", "domstats", "win2k25",
                    "--cpu-total", "--balloon", "--nowait")
    guest_stats = dict(line.strip().split("=", 1) for line in (guest or "").splitlines() if "=" in line)
    disk_fields = {"reads": 3, "read_sectors": 5, "read_ms": 6, "writes": 7,
                   "write_sectors": 9, "write_ms": 10, "in_flight": 11,
                   "busy_ms": 12, "weighted_io_ms": 13}
    disk_rows = (row.split() for row in (read(DISKS) or "").splitlines())
    disks = {
        fields[2]: {name: int(fields[index]) for name, index in disk_fields.items()} for fields in disk_rows
        if len(fields) > 13 and re.fullmatch(r"(?:sd[a-z]+|nvme[0-9]+n[0-9]+|vd[a-z]+)", fields[2])
    }
    thermals = [{name: read(zone / name) for name in ("type", "temp")}
                for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*"))]
    throttle = {
        str(path.relative_to("/sys/devices/system/cpu")): read(path)
        for path in sorted(Path("/sys/devices/system/cpu").glob("cpu*/thermal_throttle/*throttle_count"))
    }
    return {
        "observed_utc": datetime.now(UTC).isoformat(),
        "monotonic_ns": time.monotonic_ns(),
        "training": diagnostics(),
        "cpu_ticks": (read(Path("/proc/stat")) or "").splitlines()[0].split()[1:],
        "pressure": {name: read(Path("/proc/pressure") / name) for name in ("cpu", "memory", "io")},
        "memory_kib": selected(Path("/proc/meminfo"), FREE),
        "vm_counters": selected(Path("/proc/vmstat"), VM),
        "root_free_bytes": disk_usage("/").free,
        "disk_counters": disks,
        "thermal_zones": thermals or None,
        "thermal_throttle": throttle or None,
        "groups": {name: sample_cgroup(path) if path else None for name, path in groups.items()},
        "libvirt": guest_stats or None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--interval", type=int, default=10)
    parser.add_argument("--samples", type=int, default=3960)
    args = parser.parse_args()
    if not (5 <= args.interval <= 60 and 1 <= args.samples <= 7920 and args.interval * args.samples <= 39600):
        parser.error("Use a 5–60 second interval and a sampling budget of at most 11 hours.")

    with args.output.open("x", encoding="utf-8", buffering=1) as output:
        for index in range(args.samples):
            start = time.monotonic()
            record = readings()
            record["sample"] = index
            print(json.dumps(record, separators=(",", ":")), file=output)
            if index + 1 < args.samples:
                time.sleep(max(0, args.interval - (time.monotonic() - start)))


if __name__ == "__main__":
    main()
