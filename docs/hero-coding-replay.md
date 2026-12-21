# Hero Coding replay curriculum v3

The frozen Session 05 coding mixture offered no explicit general-language
replay. The final coding checkpoint lost ground on both matched validation
cohorts. Curriculum v3 reuses approved training documents and adds a bounded
replay percentage without changing architecture or token IDs.

Set `coding_replay_percent` explicitly on a balanced-v2 Hero Coding job.
Supply a compatible `--warm-start-artifact` and the original
`--reference-corpus`. The permitted general sources are TinyStories train,
Simple English Wikipedia, UD English EWT train and Wiktionary. Coding source
weights and general source relative weights come from the two existing
balanced-v2 policies. The gate checks content hashes and groups against
the original held-out documents.

The percentage targets windows. The algorithm first covers every selected
source and allocates the remaining windows using largest remainders. The
supplied percentages can differ from actual window and token proportions.
Compare the realized general/coding token shares in the manifest and the
optimizer's consumed-source counters. The job records source fingerprints and
terms, corpus and split identities, parent, tokenizer, data window digest,
seed, progression order, exclusions and per-source window and token counts
in its private `curriculum.json`. The corpus builder remains authoritative
for normalization, group assignment and deduplication.

Compare the retained Hero step 53,540 and Hero Coding step 18,314 as two
distinct candidate parents. Their coding/general validation losses were
1.6809/1.9017 and 1.5028/2.8150 respectively. Start both candidates with a
fresh optimizer and use equal token budgets at each proposed replay
share. Include a zero-replay comparison in the experiment design. Measure
the coding-loss improvement and require general-validation loss at or
below the retained coding baseline before admitting a successor. Preserve
the exact chosen parent, seed and observed share. Fixed test metrics are
for reporting after selection.

Machine Techniques fixtures are owned by their separate versioned experiment.
Their addition requires an explicitly measured curriculum phase and a
distinct data receipt.

## Qualification probes

Two local, two-step smoke jobs used the frozen approved corpus and its
matching tokenizer from retained Session 02 artifacts. The 20-percent probe
allocated 28 of 128 windows and 832 of 3,889 target tokens to general
replay. The 35-percent probe allocated 45 of 128 windows and 1,318 of
3,861 target tokens. Both jobs saved and reopened their native checkpoints
and emitted independent curriculum manifests. Those probes verify accounting
and interoperability. A matched validation study with the selected
Session 05 boundaries will determine the parent and replay share.
