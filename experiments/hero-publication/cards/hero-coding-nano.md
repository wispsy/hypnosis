---
language:
- en
tags:
- thoughtform
- thoughtformula
- research
---

# Hero Coding Nano

Hero Coding Nano is an experimental coding-oriented specialization in the HERO family. The selected
`hero-coding` checkpoint has 240,355 parameters and uses the balanced-v2
recipe, width 64, two layers, four attention heads, two key/value heads and
two experts with hidden width 128. Training and evaluation used blocks of
32 tokens. The native inference adapter allows up to 256 tokens in the
prompt and generation combined.

## Candidate

- Optimizer step 18,314 and 564,170 cumulative training tokens.
- Checkpoint SHA-256 `8968a0e8de0fe6a373a894dcb5e1b0748ca0054e3ebed128258a1cc7c4a127d6`.
- Recipe SHA-256 `46bee9589ee9d74550be9690b3e8e2f465b83c06b1e5fbf8b9a213fe10bc6869`.
- Frozen BPE tokenizer SHA-256 `2781a9159527d6a2e95ffa4bd51fe6e0637beb4fae8c2bb4c2a84527eddb1079`.
- Prepared corpus SHA-256 `e8be291ecabd23192f570f337d21feb7bded318f4f8cbf73086cd45e85463336`.

The model specializes the Hero foundation checkpoint with SHA-256 `9ca5c6cf4e2226562d571a6bc5096f95233d35eebfb7898a5aa167a7d52c42c6`. Session 05 retained the Session 04 step 18,314 checkpoint because it had the lowest measured coding validation loss. Later continuation showed higher coding and general validation loss.

The [Session 06 control](https://github.com/wispsy/hypnosis/issues/86) reproduced
this candidate's fixed evaluation and retained it under the recorded validation rule.

## Data and evaluation

The balanced-v2 selection used approved, fixed snapshots. General-language
sources include TinyStories, Simple English Wikipedia, Wiktionary and UD
English EWT. The mixture also draws from authored material and selected
Python documentation, community wiki and reference material. The prepared
manifest retained 2,765 training, 1,198 validation and 753 test documents.
Model-specific window quotas determine which training sources contribute
to each trajectory. Source review and attribution follow the experiment
records. [Source selection](https://github.com/wispsy/hypnosis/issues/27)

Held-out evaluation uses 16 fixed windows per row. Perplexity is the
exponential of total cross-entropy divided by the scored target token count.
The published numerical runtime independently reproduced the listed values.
The test split was used for reporting after checkpoint selection.

| Cohort | Target tokens | Loss / perplexity |
| --- | ---: | ---: |
| General validation | 432 | 2.814996 / 16.693110 |
| General test | 354 | 2.918348 / 18.510692 |
| Coding validation | 468 | 1.502801 / 4.494259 |
| Coding test | 456 | 1.334179 / 3.796876 |

Use the model for reproducible experiments in small-model training,
language modeling and specialization. These fixed-window scores leave
instruction-following, functional programming ability, reasoning and
tool use unestablished. Validate generated text before use.

## Native inference

The `thoughtform-artifact/1` sidecar and its named `.tft` file belong
in the same directory. The native checkpoint contains model weights,
configuration, tokenizer and Adam state. Numerical continuation also
requires the training corpus and matching job context.

```sh
python -m pip install 'thoughtform[thoughtformula]==0.1.0a1' 'thoughtformula==0.3.1'
```

```python
from thoughtform import GenerationConfig
from thoughtform.artifacts import load_artifact

artifact = load_artifact("artifact.json")
generation = GenerationConfig(max_new_tokens=8, temperature=0)
tokens = list(artifact.adapter(generation=generation).stream("The "))
print([token.token_id for token in tokens])
```

The recorded greedy token IDs were `[11, 72, 72, 774, 790, 72, 72, 17]`.

## Source and redistribution status

The selected artifact uses the native loader from published Thoughtform
0.1.0a1 and numerical runtime from Thoughtformula 0.3.1. The original
authored Python vault material is first-party and authorized for training,
evaluation and public distribution of the resulting weights and tokenizer.
Credit Ella Inng / Wispsy and the [Wispsy programming wiki](https://wispsy.tech/wiki).
Third-party material follows its own terms. Weights and the embedded tokenizer
remain pending the [source lineage and eligibility review](../source-lineage.md).

- [Session 05 experiment and validation selection](https://github.com/wispsy/hypnosis/issues/79)
- [Training orchestration source](https://github.com/wispsy/hypnosis/tree/c9011130ebcde7d82b9dc51c43c275f70855834d)
- [Model contract source](https://github.com/wispsy/thoughtform/tree/604c2f3dfa476afea7523e1b60b344150499414f)
- [Numerical runtime source](https://github.com/wispsy/thoughtformula/tree/df26d2524a3b2e44db6566af020e001fa0834d22)
