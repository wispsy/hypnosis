# Hero warm start

A warm start selects one changed, already approved balanced-v2 corpus and an
existing general Hero artifact. It keeps the parent's architecture, token IDs,
and learned weights, resets Adam, and records the parent's checkpoint as a
same-model lineage edge. Source admission, the new corpus hash, and the
original held-out corpus remain explicit.

```sh
hypnosis train NEW_CORPUS NEW_RUN JOB.json \
  --warm-start-artifact PRIOR_RUN/artifact.json \
  --reference-corpus ORIGINAL_HELDOUT_CORPUS
```

The reference corpus must match the lineage's frozen evaluation identity.
Training refuses documents with the same content hash or group as an original
held-out document. Unsupported training characters are excluded with existing
per-source coverage receipts. Both general and coding held-out measurements
use the original reference. Continue a warm-started trajectory using
`--continue-artifact` and the same `--reference-corpus`. An ordinary exact
continuation keeps its existing invocation and optimizer behavior.
