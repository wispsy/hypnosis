# Observe Hero experiments

`hypnosis observe-experiment SESSION_DIRECTORY` prints progress and retained
measurements as JSON. Pass `--terminal` on a supported POSIX terminal to open
the Carets dashboard. Select an existing session directory accessible to the
operator. Session receipts and histories stay on disk across process restarts.

Press 1 for progress, 2 for training and held-out curves, 3 for retained
checkpoints, and 4 for matched model comparisons. In the checkpoint view, use
arrow keys to select a row and Enter to verify and reopen the native artifact.
Press q to quit. The dashboard reads saved training receipts and does not
invoke the trainer. A curve appears when its experiment records measurements.

A headless report uses `status: observed`. Its `state` field reflects the
training receipt. An asserted completion without both retained final
checkpoints and the final comparison appears as `incomplete`. A partially
published checkpoint is omitted until its sidecar, context and native file
are present. The checkpoint verification command reopens the native file.

Pass `--host-log HOST_JSONL` to include the latest complete host sample and
sampled throughput for the active job. Pass `--qualification-log JOBS_JSON`
to include matching Linux and Windows overlap. The job file is a JSON list
with each job's platform, repository, revision, profile, run and job IDs,
and UTC queue, start and finish timestamps. Pending jobs have no overlap
until execution starts.

From a Mac, inspect the supervised live journal and the operator's read-only
host samples over SSH.

```sh
ssh ubuntu 'journalctl -fu wispsy-hero@session-05.service'
ssh ubuntu 'tail -n 1 ~/.local/share/wispsy/hero-session-05/host-supervised.jsonl'
```

Run the headless checkpoint view in an installed Hypnosis environment whose
account already has read access to the training receipts. The sampler and
the observer never launch or write to training.
