---
language:
- en
tags:
- thoughtform
- thoughtformula
- research
---

# Hero Nano

Hero Nano is an experimental independently trained general-language foundation model in the HERO family. The selected
`hero` checkpoint has 240,355 parameters and uses the balanced-v2
recipe, width 64, two layers, four attention heads, two key/value heads and
two experts with hidden width 128. Training and evaluation used blocks of
32 tokens. The native inference adapter allows up to 256 tokens in the
prompt and generation combined.

## Candidate

- Optimizer step 53,540 and 1,609,154 cumulative training tokens.
- Checkpoint SHA-256 `a777899b4d9bdd2e74cecfae61fbca0fb1db8b63146f11e2494aa492cb172225`.
- Recipe SHA-256 `ef2fc8007b41ef77c8c0ce1f49c7787c7e9a295c0007b4db02e9aea24cea4e0d`.
- Frozen BPE tokenizer SHA-256 `2781a9159527d6a2e95ffa4bd51fe6e0637beb4fae8c2bb4c2a84527eddb1079`.
- Prepared corpus SHA-256 `e8be291ecabd23192f570f337d21feb7bded318f4f8cbf73086cd45e85463336`.

The trajectory continued the general-language model with native Adam state. Session 05 selected the step 53,540 checkpoint by general validation loss.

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
| General validation | 432 | 1.901662 / 6.697017 |
| General test | 354 | 2.157005 / 8.645203 |
| Coding validation | 468 | 1.680851 / 5.370124 |
| Coding test | 456 | 1.573267 / 4.822377 |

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

The recorded greedy token IDs were `[92, 74, 800, 9, 92, 798, 9, 823]`.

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
