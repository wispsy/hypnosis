# Publish a native HERO research revision

Use the selected, immutable model boundary from the Hypnosis experiment
record. Thoughtformula owns numerical state and its native loader.
Thoughtform owns the recipe, tokenizer identity and artifact sidecar.
The registry holds eligibility and publication receipts. The Hub holds
release artifacts. GitHub and GitLab carry matching source commits.

## Prepare the candidate

1. Apply the recorded validation rule and retain rejected candidates. Reopen
   the native checkpoint and independently repeat the fixed evaluation using
   the same tokenizer, document IDs, window indexes and token denominators.
2. Confirm weight and tokenizer redistribution for every source in the full
   training lineage. Record corpus revisions, applicable terms and notices,
   included evaluation rights, artifact licensing and the review decision.
   Resolve private-source and personal-data questions before transfer.
3. Use a new isolated directory. Copy the exact sidecar and its named native
   `.tft` file. The training checkpoint embeds its tokenizer and model
   configuration and retains Adam. Numerical continuation also needs matching
   corpus and job context. Keep the private context, jobs, logs and datasets
   on the experiment host.
4. Add the reviewed `README.md`, `provenance.json`, `evaluation.json`, and
   applicable `LICENSE.md` or `NOTICE.md`. Allow `training-curves.json` for
   reviewed aggregate curves. Exclude corpus rows, private paths, per-document
   identifiers, infrastructure details and secrets.
5. Use the same published runtime for staging and the independent download.

```sh
python -m pip install 'thoughtform[thoughtformula]==0.1.0a1' 'thoughtformula==0.3.1'
python experiments/hero-publication/verify.py STAGING artifact.json --write-checksums
```

Use the selected runtime versions when they differ from this example.
Examine the file list and reviewed metadata before uploading.

## Private upload and verification

Confirm the organization identity and repository's private visibility with
`hf auth whoami` and `hf models info REPO`. Use the existing model repository
or create it with `hf repos create REPO --type model --private --exist-ok`.
For a Git upload, check both effective Git identities and confirm the Hub
large-file attributes cover the checkpoint. An API upload uses the authenticated
Hub account. Read back the resulting commit's authorship and record the method.

Use `hf upload REPO STAGING . --type model --private` with explicit
`--include` arguments matching the reviewed allowlist. The Hub CLI handles
large-file placement. Record the returned commit and inspect its remote tree.
After interruption, compare remote paths and hashes with the staged manifest
before retrying. If the exact tree already exists, reuse its commit. Keep any
failed candidate private and stage a corrected candidate as a new revision.

Download the exact commit into a fresh location and run the verifier there.

```sh
hf download REPO --type model --revision FULL_COMMIT --local-dir FRESH_DIRECTORY
python experiments/hero-publication/verify.py FRESH_DIRECTORY artifact.json
```

Compare the inference token IDs with the staging run. Repeat the recorded
fixed evaluation and check the card's parameter count, context, results,
lineage and eligibility against the downloaded artifact. Set a first-release
tag on the verified commit, confirm the tag points at it and change the
repository's visibility only after the review passes. Test an anonymous download
of that exact revision after visibility changes.

## Model card and registry receipt

State the model family, full recipe identity and actual parameter count,
tokenizer, context, training lineage, data, validation selection methodology,
evaluation denominators, intended uses, limitations, rights, source commits and
published runtime. Demonstrate bounded local inference with
`thoughtform.artifacts.load_artifact` and `GenerationConfig`. Keep model
capability claims tied to measured results.

Record a `hero-publication/1` receipt outside the uploaded revision. Use the
following field names and exact identities so future releases can link back
without embedding a commit identifier in the commit it describes.

| Field | Value |
| --- | --- |
| `schema` | `hero-publication/1` |
| `model_id`, `recipe_version`, `recipe_sha256`, `artifact_schema` | Values from the native sidecar |
| `parent` | Parent model ID and checkpoint SHA-256, or null |
| `training_session`, `checkpoint_sha256`, `tokenizer_sha256` | Selected experiment boundary and native identities |
| `datasets` | Training and evaluation dataset IDs, revisions, split names and manifest hashes |
| `files` | Mapping from filename to byte count and SHA-256 |
| `source_revisions`, `packages` | Repository URL to full source commit and package name to published version |
| `evaluation` | Methodology ID, recorded metrics, coverage and loss denominators |
| `eligibility` | Weight, tokenizer, corpus and evaluation permissions, notices and reviewed evidence references |
| `hub` | Model repo, exact commit, release tag, upload method and observed authorship |
| `verified_at`, `published_at` | UTC verification and public visibility timestamps, with null for a pending phase |
| `status`, `visibility` | Pending, blocked or qualified status and private or public visibility |

See the [Hub CLI](https://huggingface.co/docs/huggingface_hub/en/package_reference/cli)
and [model card metadata](https://huggingface.co/docs/hub/model-cards).
