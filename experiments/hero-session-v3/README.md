# Hero Nano session 03 on Ubuntu

HERO-SESSION-03 spends six hours on exact Hero continuation and three and a
half hours on Hero Coding specialization, with up to thirty minutes for final
evaluation, indexing, and backup verification. The controller stores the UTC
start, cutoffs, and deadline before the first training job. Every continuation
reopens the same deadline. Project 28 tracks the
[Ubuntu training host](https://github.com/wispsy/wispsy/issues/62) and
[experiment](https://github.com/wispsy/hypnosis/issues/67).
The [verified final results](results-2026-12-17.md) record both candidates and
their matched held-out comparisons.

The approved balanced-v2 corpus and both prior baselines remain local. Hero
continues its native weights, Adam state, training corpus, tokenizer and sample
order. Hero Coding starts a new optimizer trajectory from the selected Hero
artifact with the same architecture and tokenizer. Both candidates are
experimental. The final report includes held-out loss, perplexity, token
denominators, and loss deltas in the original general and coding cohorts.

## Storage and operating limits

`/srv/wispsy/training` contains immutable installed runtimes and wheel hashes,
the frozen corpus and prior artifacts, service-owned job state and typed
Backpack checkpoint indexes, and same-host backup staging. Systemd keeps
diagnostics and progress in the journal. The training identity has no
interactive shell, home access, network interfaces, or runner credentials.
The top-level `wispsytraining.slice` has CPU weight 10 and a 125% CPU ceiling,
I/O weight 10,
a 1 GiB memory high threshold, a 2 GiB memory limit, and a 128 MiB swap limit.
Jobs also check available disk, host memory, CPU package temperature, and
memory and I/O pressure at numerical step boundaries. Systemd retries
abnormal termination within its start limit. The controller validates the
optimizer checkpoint before retrying an uncertain Function Sequence stage.

The installer takes the verified staging directory as its only argument. It
installs the wheel lock offline into a private CPython runtime, verifies a
staged copy of the approved inputs and baselines, installs the system units,
and starts the sacrificial qualification. The qualification deliberately
terminates once after reloading a checkpoint and verifies both candidate
artifacts in a second process before the experiment starts. Keep the verified
backup staging on the host until a separate backup destination is selected.

## Operator commands

Run these commands on the Ubuntu host. The observer reads and verifies
native artifacts from a separate process and reports elapsed status,
remaining time, steps, tokens, and final held-out metrics.

```sh
systemctl status wispsy-hero@session-03.service
sudo journalctl -fu wispsy-hero@session-03.service
sudo -u wispsy-training /srv/wispsy/training/runtime/venv/bin/python -I \
  /srv/wispsy/training/runtime/observe.py
```

List immutable candidate sidecars or read the final comparison directly.

```sh
sudo find /srv/wispsy/training/state/session-03 -name artifact.json -print
sudo cat /srv/wispsy/training/state/session-03/comparison.json
```

Pause across reboots, or re-enable and resume against the original deadline.

```sh
sudo systemctl disable --now wispsy-hero@session-03.service
sudo systemctl enable --now wispsy-hero@session-03.service
```

Check competing workloads, cgroup limits, and host resource pressure.

```sh
systemctl is-active wispsy-ubuntu-pilot.service libvirtd.service
virsh -c qemu:///system domstate win2k25
slice=$(systemctl show wispsy-hero@session-03.service -p Slice --value)
systemctl show "$slice" -p CPUUsageNSec -p MemoryCurrent -p MemoryHigh -p MemoryMax
cat /proc/pressure/{cpu,memory,io}
vmstat 1 5
```

If a prior process exited after its workflow committed a stage and before it
released the workflow lock, the next start may refuse the retained lock.
Keep the service stopped, confirm the recorded lock owner is gone, inspect
the retained workflow and native checkpoint, and archive the stale lock before
starting the service again. The session identity and deadline stay in the
existing session receipt.

The first deployment used `wispsy-training.slice`, which systemd places under
`wispsy.slice`. While a session remains active there and the parent contains
only the training slice, apply the parent weights live:

```sh
sudo systemctl set-property wispsy.slice CPUWeight=10 IOWeight=10
```

## Authored Hero evaluation

`hypnosis evaluate-hero ARTIFACT` selects the development cohort. Pass
`--cohort validation` for the disjoint validation cohort. The result records
the suite, cohort, checkpoint identity, per-category denominators, and case
outcomes. Source prompts and generated output stay local.

The suite checks authored reading, arithmetic, general language, expected
Python output, syntax, and short completion. Syntax cases parse a bounded
response and completion cases compare its AST with the authored expression.
Functional cases have independently checked expected input/output vectors.
Their results record zero executed checks pending a separately qualified
execution boundary.

For a separately held cohort, supply `--cohort sealed-test --sealed-path FILE
--sealed-sha256 DIGEST`. The bounded JSON file uses schema
`hero-sealed-cohort/1`, declares the installed suite version, and contains
the authored cases. The runner refuses a wrong digest, a conflicting case
identifier or an overlapping prompt. Keep this cohort out of training and
development validation.
