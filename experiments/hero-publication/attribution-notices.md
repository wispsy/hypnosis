# Draft attribution notices for HERO balanced-v2

These acknowledgments apply to both retained checkpoints through their shared
general-language foundation and embedded tokenizer. The Coding specialization
adds the coding mixture described in the [source lineage](source-lineage.md).
The release decision and any additional rights-holder notices belong in each
model's publication receipt. This draft records source credits while
[HERO-PUBLISH-01](https://github.com/wispsy/registry/issues/87) is open.

- **Wispsy.** Original Python vault and programming wiki material by Ella
  Inng / Wispsy. Internal exercises by Wispsy, generated with the frozen
  `internal-v1` recipe. The owner grants training, specialization, evaluation,
  and public distribution of the resulting weights and tokenizer for the
  original authored portions. [Wispsy programming wiki](https://wispsy.tech/wiki)
- **TinyStories.** Ronen Eldan and Yuanzhi Li, *TinyStories: How Small Can
  Language Models Be and Still Speak Coherent English?* The selected
  dataset revision uses CDLA-Sharing-1.0. The data was parsed into story
  records and bounded into tokenizer and model input windows.
  [Paper](https://arxiv.org/abs/2305.07759) ·
  [Frozen dataset card](https://huggingface.co/datasets/roneneldan/TinyStories/blob/f54c09fd23315a6f9c86f9dc80f725de7d8f9c64/README.md) ·
  [CDLA-Sharing-1.0](https://cdla.dev/sharing-1-0/)
- **Simple English Wikipedia.** Text by Simple English Wikipedia contributors.
  The frozen manifest retains 497 article revision IDs and their title
  provenance. Preparation removed markup and bounded excerpts. Contributor
  history links and applicable additional credit for imported text accompany
  any distribution of covered material.
  [Wikimedia terms, section 7](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_Content) ·
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
- **English Wiktionary.** Entries by Wiktionary contributors. Tatu Ylönen,
  *Wiktextract: Wiktionary as Machine-Readable Structured Data*, LREC 2022.
  The matching Kaikki extraction is dated 30 October 2026, from the 1 October
  2026 English Wiktionary dump. Preparation selected lemma, part of speech,
  and gloss text. Entry histories and any imported-content credit belong
  with covered text and adaptations.
  [Wiktionary copyright](https://en.wiktionary.org/wiki/Wiktionary:Copyrights) ·
  [Kaikki extraction](https://kaikki.org/dictionary/rawdata.html) ·
  [Extractor citation and terms](https://kaikki.org/dictionary/)
- **English Web Treebank.** Ann Bies, Justin Mott, Colin Warner, and Seth Kulick,
  *English Web Treebank*, LDC2012T13, Linguistic Data Consortium, 2012. Credit
  the Universal Dependencies contributors and the Stanford copyright in
  the pinned release for the annotation and database layer. Preparation
  selected sentence text and omitted the syntactic annotations. The
  underlying weblog works require their own rights and contributor notices.
  [LDC catalog](https://catalog.ldc.upenn.edu/LDC2012T13) ·
  [Pinned UD release](https://github.com/UniversalDependencies/UD_English-EWT/tree/491be069d36e378f67c29f183699eea88308ea42#licensecopyright)
- **Python documentation.** Python Software Foundation and the copyright
  holders listed in the frozen Python 3.14 text archive. The archive
  carries the Python Software Foundation License Version 2, with code
  examples also licensed under Zero-Clause BSD. The preparation selected
  text sections and bounded excerpts. The same source notices apply to
  incorporated documentation passages in Wispsy vault material where
  required by the applicable terms.
  [Python documentation copyright](https://docs.python.org/3.14/copyright.html) ·
  [Python license history](https://docs.python.org/3.14/license.html)
- **Python Wiki.** Credit the Python community wiki contributors at pinned
  revision `9b86e1393e8a36897f9a7fc46a3a5610508e92a7`. Preparation selected
  Markdown pages under getting-started and guides and bounded the parsed blocks.
  Original terms and author credits for migrated contributions must be
  recovered and applied where required.
  [Pinned Python Wiki license](https://github.com/psf/wiki/tree/9b86e1393e8a36897f9a7fc46a3a5610508e92a7#license)
- **Additional vault references.** Credit Guido van Rossum, Barry Warsaw,
  and Alyssa Coghlan for the public-domain PEP 8. Retain attribution to
  Geir Arne Hjelle for the referenced Real Python decorator tutorial.
  Its companion repository provides a separate MIT grant for the companion
  code. Use the article's own terms for any incorporated prose.
  [PEP 8](https://peps.python.org/pep-0008/#copyright) ·
  [Decorator tutorial](https://realpython.com/primer-on-python-decorators/) ·
  [Pinned companion code](https://github.com/realpython/materials/tree/2d143860665bb99a63c9d57313ad5bc753867b72/primer-on-python-decorators)
