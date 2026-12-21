# Machine Techniques curriculum fixtures

The v1 experiment uses authored examples and the published Machine Techniques
catalog. Build outside the source tree with the pinned runtime.

```sh
python -m pip install 'machine-techniques==0.2.1' 'hidden-moves==0.2.2' 'function-sequence==0.2.0'
python experiments/hero-machine-techniques-v1/build.py NEW_DIRECTORY
```

The two JSONL files are independent inputs. Use only `train.jsonl` for
curriculum admission. Freeze the tokenizer and check representability,
token counts and overlap with the existing research datasets before selecting
a measured mixture. Keep `heldout.jsonl` outside the training source inventory.
The held-out set includes new argument values and alternate imperative forms.

Score the fields independently. Recognition and capability selection use
the analysis candidates and technique ID. Grounding uses the typed argument
object. Canonical rendering uses the compiler's text. For malformed inputs,
score the diagnostic and the separately authored, compiler-checked repair.
The result is the reference output of an explicitly authorized, bundled pure
capability. Model-produced text is evaluation data throughout.

This initial fixture covers valid commands, malformed syntax, invalid typed
arguments and unsupported requests. The ambiguity example uses multiple
focused passages in an explicit reference context. The composition example
uses an authored Function Sequence script to verify a two-operation result.
The corpus still needs a mixture decision and model evaluation.
