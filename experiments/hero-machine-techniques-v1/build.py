"""Generate bounded controlled-English research examples from published capabilities."""

import argparse
import asyncio
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path

from function_sequence import Script
from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog
from machine_techniques import CommandError, Entity, ReferenceContext, ReferenceSlot, Technique, TechniqueCatalog
from machine_techniques.techniques import builtin_catalog, count_words, uppercase


SCHEMA = "hero-machine-techniques/1"
MOVES = {"search.find_integer", "text.count_words", "text.uppercase"}
SPLITS = {
    "train": (
        ("Find 5 in \"2 5 5 8\".", None),
        ("Find 3 in \"1 3 7\".", None),
        ("Find 6 in \"2 7 9\".", None),
        ("Count words in \"winter roads\".", None),
        ("Count \"clear evening skies\".", None),
        ("Uppercase \"soft rain\".", None),
        ("Find \"7\" in \"1 7 9\".", 'Find 7 in "1 7 9".'),
        ('Uppercase "morning fog', 'Uppercase "morning fog".'),
        ("Explain the seasons.", None),
    ),
    "heldout": (
        ("Find -4 in \"-9 -4 -4 0\".", None),
        ("Find 18 in \"10 13 21\".", None),
        ("Count \"quiet pine woods\"'s words.", None),
        ("Convert \"orange dusk\" to uppercase.", None),
        ("Find true in \"11 14 17\".", 'Find 14 in "11 14 17".'),
        ('Count "three small stones', 'Count "three small stones".'),
        ("Identify the nearest mountain.", None),
    ),
}


def canonical_bytes(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")


def label(catalog, statement, correction):
    """Evaluate only fixed authored sentences and dispatch only bundled pure moves."""
    try:
        analysis = catalog.analyze(statement)
    except CommandError as error:
        return {"analysis": None, "compile": error.code, "correction": correction}
    try:
        plan = catalog.compile(statement)
    except CommandError as error:
        return {"analysis": list(analysis.candidates), "compile": error.code,
                "correction": correction}
    preview = plan.to_dict()
    result = asyncio.run(catalog.execute(
        plan, authorize=lambda checked: checked.invocation.move in MOVES
    ))
    return {
        "analysis": list(analysis.candidates),
        "compile": "valid",
        "technique": preview["technique"],
        "capability": preview["move"],
        "arguments": preview["arguments"],
        "canonical": preview["canonical"],
        "result": result,
    }


def extra_examples(split):
    """Use explicit host context for ambiguity and a typed pure composition."""
    if split == "train":
        entities = (("lark", "amber leaf"), ("robin", "small green bud"))
        phrase = "spring gust"
        command = "Inspect it."
    else:
        entities = (("maple", "short river path"), ("alder", "smooth gray pebble"))
        phrase = "summer stream bends"
        command = "Inspect that."
    moves = Moves()
    moves.learn(count_words, namespace="text")
    catalog = TechniqueCatalog(
        CapabilityCatalog(moves, ["text.count_words"]),
        [Technique(id="text.inspect_words", move="text.count_words",
                   description="Count the words in a selected text.",
                   canonical="Inspect {text}.", reference_slots=(ReferenceSlot("text", "passage"),))],
    )
    context = ReferenceContext(
        tuple(Entity(name, "passage", name, content) for name, content in entities),
        focus=tuple(name for name, _ in entities),
    )
    try:
        catalog.compile(command, context=context)
    except CommandError as error:
        if error.code != "reference_ambiguous":
            raise
        ambiguous = {"compile": error.code, "candidates": error.details["candidates"]}
    else:
        raise ValueError("Expected multiple focused passages")
    yield {"id": f"{split}-ambiguous", "instruction": command, "context": dict(entities),
           "reference": ambiguous}

    composition = Script("hero_fixture", version="1")
    transformed = composition.add_function(uppercase, phrase)
    composition.add_function(count_words, transformed)
    result = composition.run()
    yield {"id": f"{split}-composition", "instruction": f"Uppercase {json.dumps(phrase)}, then count the words.",
           "reference": {"steps": ["text.uppercase", "text.count_words"], "result": result.results["count_words"]}}


def build(destination):
    versions = {name: version(name) for name in ("machine-techniques", "hidden-moves", "function-sequence")}
    if versions != {"machine-techniques": "0.2.0", "hidden-moves": "0.2.2", "function-sequence": "0.2.0"}:
        raise ValueError("Use the pinned fixture generation environment")
    catalog = builtin_catalog()
    outputs = {}
    input_identities = set()
    for split, cases in SPLITS.items():
        rows = []
        for index, (statement, correction) in enumerate(cases, 1):
            if correction:
                catalog.compile(correction)
            answer = label(catalog, statement, correction)
            if statement in input_identities or answer.get("canonical") in input_identities:
                raise ValueError("Duplicate fixture input across the authored examples")
            input_identities.add(statement)
            if answer.get("canonical"):
                input_identities.add(answer["canonical"])
            rows.append({"id": f"{split}-{index:03d}", "instruction": statement, "reference": answer})
        rows.extend(extra_examples(split))
        outputs[f"{split}.jsonl"] = b"".join(map(canonical_bytes, rows))

    manifest = {
        "schema": SCHEMA,
        "packages": versions,
        "split_policy": "Authored disjoint argument values and command-form combinations",
        "source": {"kind": "authored fixtures", "license": "MIT"},
        "files": {f"{split}.jsonl": {
            "examples": outputs[f"{split}.jsonl"].count(b"\n"), "sha256": sha256(outputs[f"{split}.jsonl"]).hexdigest(),
        } for split in SPLITS},
    }
    outputs["manifest.json"] = canonical_bytes(manifest)
    destination.mkdir()
    for name, data in outputs.items():
        (destination / name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
