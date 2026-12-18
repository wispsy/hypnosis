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
