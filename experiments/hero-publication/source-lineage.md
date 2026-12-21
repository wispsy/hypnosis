# HERO balanced-v2 source lineage and release eligibility

Review recorded 21 December 2026 in
[HERO-PUBLISH-01](https://github.com/wispsy/registry/issues/87).
Both native model revisions remain blocked pending the third-party rights and
artifact checks below. MIT is the intended license for Wispsy's trained
weights once eligible. The embedded tokenizer requires its own disposition
before it can ship in the same checkpoint.

## Owner authorization

Ella Inng / Wispsy authorizes the original authored content in the frozen
Python vault selection for HERO training, specialization and evaluation,
including public distribution of the resulting weights and tokenizer artifacts.
Attribute this first-party material to **Ella Inng / Wispsy** and identify the
[Wispsy programming wiki](https://wispsy.tech/wiki) as its source. This
authorization clears the original authored portions of both Python vault source
IDs. Incorporated material continues under its own terms. The authorization
covers the resulting model artifacts. The vault and prepared corpus stay local.

The frozen manifest retains per-file hashes, source spans, source terms and
declared references. The tutorial and reference buckets contain 55 and 512
retained chunks, respectively. All 512 reference chunks carry a Python
documentation reference. Tutorial references include Python documentation,
Python.org, PEP 8 and Real Python. The frozen Python documentation archive
matched its full digest and contains the PSF v2 and Zero-Clause BSD notices.
Comparison against the cited archive pages found an exact normalized span of
at least 16 consecutive words in 47 vault reference chunks (42 train,
three validation and two test). Treat the overlapping passages as
documentation-derived for notice review. A citation by itself records
provenance. Other incorporated passages or examples still need a separate
rights disposition. PEP 8
declares its text public domain. Real Python's site terms supply no general
redistribution grant for incorporated prose. The single cited training chunk
had zero exact normalized eight-word matches across the retrieved article
text. The longest match was six words. The inspected
[MIT-licensed companion code](https://github.com/realpython/materials/tree/2d143860665bb99a63c9d57313ad5bc753867b72/primer-on-python-decorators)
yielded zero exact normalized 12-word matches. The comparison supports
retaining the tutorial as a reference. Incorporated expression identified
in further review remains subject to the source terms.
[PEP 8 copyright](https://peps.python.org/pep-0008/#copyright) ·
[Real Python terms](https://realpython.com/terms/)

## Model and tokenizer ancestry

The prepared balanced-v2 corpus is
`e8be291ecabd23192f570f337d21feb7bded318f4f8cbf73086cd45e85463336`.
The frozen BPE tokenizer is
`2781a9159527d6a2e95ffa4bd51fe6e0637beb4fae8c2bb4c2a84527eddb1079`.
Its alphabet was derived from the selected training documents and the declared
ASCII alphabet. The merge fit used a bounded source-interleaved training sample.
The smaller pilot family and its matched shuffle used a separate tokenizer and
weight lineage.

- **Hero Nano.** Session 02 initialized balanced-v2 from scratch. Its first
  foundation and continuation checkpoints have respective SHA-256 identities
  `e80e9c3359e273441f708fe4b97aea7492cf9ad3377bdd5ae52a1e68a37efa79` and
  `a74bea7efd0c024e84afa83ba88bf6b149a2d2a2b4f1d34df38f05f2cf30ff23`.
  The measured foundation consumed windows from all nine training source
  buckets in the table. Sessions 03–06 reused the frozen corpus, tokenizer
  and native optimizer state at their continuation boundaries.
- **Hero Coding Nano.** Session 03 specialized from its completed general
  Hero checkpoint
  `9ca5c6cf4e2226562d571a6bc5096f95233d35eebfb7898a5aa167a7d52c42c6`.
  Coding inherited all nine general training buckets through those parent
  weights and the same tokenizer. The coding optimizer additionally used
  the internal Python exercises, vault tutorials and references, Python
  documentation and Python community wiki. Its Sessions 04–06 were native
  continuations. The Session 02 coding run was a comparison boundary.

[Session 02 receipt](../hero-session-v2/results-2026-11-21.json) ·
[Session 03 controller](../hero-session-v3/controller.py) ·
[Session 05 selection](../hero-session-v5/results-2026-12-19.md) ·
[Session 06 control](../hero-session-v6/README.md)

## Source terms and required notices

The two models share the weight and tokenizer dispositions in this table.
Frozen corpus and source identities bind the review to the existing artifacts.
File-level provenance and original notices belong with the local manifest.

| Source | Observed contribution and terms | Disposition for weights, tokenizer and evaluation |
| --- | --- | --- |
| `internal-v1` | Wispsy's deterministic curriculum recipe `0258838d22c548be379fdc62be92b034d9647dc7f2d81a3d21f4ac2c26474928` supplies training and fixed validation/test. | First-party exercises. Credit Wispsy and identify the generator and recipe. |
| `python-vault-tutorials`, `python-vault-reference` | Frozen tree fingerprints `1e88df3323284629e1520d0ea0e30f21ce9f90bfb5065562dbcedb35435c3831` and `02e0116dd7e9f1040e21039838eb3cb01265c87b378226f75c5781325dc92162`. Both contribute train and held-out windows. | Owner grant clears original authored portions for all three uses. Reviewed incorporated material needs its own applicable terms, attribution and notices. |
| `tinystories-train`, `tinystories-valid` | [Pinned TinyStories dataset card](https://huggingface.co/datasets/roneneldan/TinyStories/blob/f54c09fd23315a6f9c86f9dc80f725de7d8f9c64/README.md) declares CDLA-Sharing-1.0. Train contributes weights and tokenizer. Valid supplies general validation windows. | The agreement permits training and evaluation and leaves qualifying Results unrestricted. Verify that the released weights, tokenizer and aggregates meet its de minimis data criterion. Credit Ronen Eldan and Yuanzhi Li, the pinned dataset and the [agreement](https://cdla.dev/sharing-1-0/). |
| `simplewiki` | Simple English Wikipedia articles and retained revision IDs contribute general train, validation and test. The preparation strips markup and bounds excerpts. | Preserve author-history links, revision IDs, CC BY-SA terms, change notices and any imported-content exceptions. Review whether either native artifact contains material subject to these terms before applying MIT. [Wikimedia terms, section 7](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_Content) |
| `wiktionary` | The English Wiktionary/Wiktextract snapshot supplies lemma, part-of-speech and gloss text in general train, validation and test. | Match the frozen extraction to its dump and terms. Retain Wiktionary contributor attribution and Wiktextract extraction credit. Review applicable share-alike and imported-content notices before approving the artifacts. [Wiktextract data](https://kaikki.org/dictionary/rawdata.html) |
| `ud-train`, `ud-dev`, `ud-test` | All 1,492 retained sentences match the three split files at [UD EWT revision `491be06`](https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42). The selected train rows are weblog text. Each fixed general held-out split uses three weblog windows from its corresponding release file. | The treebank's CC BY-SA 4.0 grant covers annotations and database rights. The underlying text has distinct owners and terms. Establish use and redistribution of the resulting artifacts and evaluation for the exact retained text. Credit the UD project, Stanford annotations and applicable underlying authors and notices. [Pinned UD EWT terms](https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42#licensecopyright) · [LDC Web Treebank](https://catalog.ldc.upenn.edu/LDC2012T13) |
| `python314-docs` | The Python 3.14 text archive, SHA-256 `d1fc33865abdc2141478afb004c0fd305e279e03b0133700a64dce794a7bf52a`, contributes coding train, validation and test. | PSF License v2 permits use and analysis and establishes terms for derivatives. Code examples are also available under Zero-Clause BSD. Match the frozen archive notice and preserve required copyrights, terms and changes for incorporated documentation. [Python documentation license](https://docs.python.org/3.14/license.html) |
| `psf-wiki-python` | The Python community wiki frozen tree `8635c8d45204c22e7af0d2f9b16130a928620773a511571025c51778e2ad7dfb` contributes coding train, validation and test. The original clone at [Python Wiki revision `9b86e13`](https://github.com/psf/wiki/tree/9b86e1393e8a36897f9a7fc46a3a5610508e92a7) matches all 79 selected file hashes. Sixty-five pages retain an explicit legacy notice. Preparation flagged all 239 chunks as migrated. | The clone's MIT/Apache-2.0 terms preserve the original terms of migrated content. Obtain page-level rights and attribution for retained train, tokenizer and evaluation inputs. [Pinned Python Wiki license](https://github.com/psf/wiki/tree/9b86e1393e8a36897f9a7fc46a3a5610508e92a7#license) |

Both candidates use the same held-out windows. Each cohort contains 16 windows.
General validation/test score 432/354 target tokens. Coding validation/test
score 468/456. Evaluation used the local corpus under the research admission
records. A release is scoped to aggregate scores and denominators. Public
reproducibility requires access to the same authorized source revisions and
a documented way to reconstruct the same windows. Source rows, individual
IDs and window indexes are private experiment evidence.

## Follow-up rights evidence

The attribution text for both candidates is in
[draft attribution notices](attribution-notices.md). It records sources,
terms and preparation changes without exposing corpus rows or evaluation
windows.

**English Web Treebank.** The 505 retained training sentences come from 11
weblog documents. The pinned UD license applies to annotations and database
rights. The LDC catalog points to its non-member agreement, which limits
use of the databases it covers to noncommercial education, research and
development and allows limited excerpts in reporting. Those terms supply
no affirmative evidence for the proposed public artifact release from the
public UD checkout. Establish which source terms apply to the 11 documents
and the fixed weblog evaluation windows. Written confirmation needs to
identify the competent rights holders and cover both resulting artifacts,
the aggregate evaluation and any required notices.
[LDC catalog](https://catalog.ldc.upenn.edu/LDC2012T13) ·
[LDC non-member agreement](https://catalog.ldc.upenn.edu/license/ldc-non-members-agreement.pdf) ·
[Pinned UD terms](https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42#licensecopyright)

**Python Wiki.** The selected pages with explicit MoinMoin legacy notices
supply 170 training chunks and all 54 retained community-wiki validation and
test chunks. The 14 unmarked pages account for the other 15 training chunks.
The historical contributor terms for the migrated text still need confirmation.
The PSF's general website and GitHub statements describe grants from
contributors, while the pinned repository specifically preserves original
terms for migrated material. The reviewed snapshot provides no blanket
grant for that legacy material.
[PSF website terms](https://www.python.org/about/legal/) ·
[PSF GitHub terms](https://www.python.org/psf/github/) ·
[Pinned Python Wiki terms](https://github.com/psf/wiki/tree/9b86e1393e8a36897f9a7fc46a3a5610508e92a7#license)

**Wiktionary and Simple English Wikipedia.** The raw Kaikki archive at the
published URL matches the frozen byte length and SHA-256 of the concatenated
first and last 64 KiB. Its gzip timestamp agrees with the 30 October 2026
extraction from the 1 October 2026 English Wiktionary dump. The extracted
records omit individual revision IDs. Simple English Wikipedia retains all
497 selected revision IDs. The source attribution and change notices are
documented. A release decision still needs to address any covered source
material or adaptation embedded in the exact artifacts, including
imported-content exceptions. CC BY-SA permits training on covered material
subject to the license, with attribution and share-alike obligations
triggered by public sharing of covered material or adaptations.
[Kaikki extraction metadata](https://kaikki.org/dictionary/) ·
[Wiktionary copyright](https://en.wiktionary.org/wiki/Wiktionary:Copyrights) ·
[Creative Commons training guidance](https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/)

**TinyStories and the embedded tokenizer.** The shared tokenizer binds to the
recorded BPE digest. It has 837 entries and 64 merges, and inspection found
no vocabulary pieces containing multiple words. The checkpoints use native
tensor and tokenizer serialization. The numeric state, vocabulary inspection
and bounded output probes support an assessment under the CDLA Results terms.
TinyStories source portions beyond the de minimis data threshold would
require compliance with the data-sharing terms. The two public artifact
licenses remain gated by the rest of their lineage.
[CDLA-Sharing-1.0, sections 1.11 and 3.5](https://cdla.dev/sharing-1-0/)

## Private material and publication decision

A preliminary inspection of the frozen corpus found no matches for the tested
private-key and provider-token patterns. It found address-like values in
community wiki and documentation training data and in held-out English Web
Treebank records. The six matched EWT evaluation windows came from weblogs.
The matching frozen tokenizer has 837 entries and 64 merges. The inspected
Session 02 native containers held the expected manifest, lineage identifiers,
tokenizer and numeric tensor members. Session 06 used the strict native
loader to verify the selected checkpoint bytes, declared tensor members,
lineage metadata and matching tokenizer, and reproduced the eight-token
inference probes. These checks establish the serialization boundary.
The final release receipt still needs a private-content review of the
staged public files and targeted output probes.

The outstanding gates are the third-party rights and notices above, exact
candidate inspection for private content and credentials, and a license
decision covering the embedded tokenizer. Both Hub repositories were
observed private at initialization revision
`0cbc33158a23d38f3d3aeb9417739aa1281b0ed7`. After each candidate clears
independently, the [publication procedure](../../docs/hero-publication.md)
requires allowlisted staging, private upload, fresh exact-revision download
and verification, then public promotion and anonymous verification.
