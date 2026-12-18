"""Measure Nano and experimental Micro shapes under equal CPU budgets."""

import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from time import process_time, monotonic

from .data import load_corpus
from .selection import identity


SHAPES = ("nano", "micro-wide", "micro-deep")
BLOCK_SIZE = 32
SEED = 7


def recipe_for_probe(name):
    from thoughtform.recipes import HERO_BALANCED

    if name == "nano":
        return HERO_BALANCED
    if name == "micro-wide":
        return replace(HERO_BALANCED, version="micro-wide-probe", width=96, hidden=192)
    if name == "micro-deep":
        return replace(HERO_BALANCED, version="micro-deep-probe", layers=3)
    raise ValueError("Unknown benchmark candidate")


def cpu_budget(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 1 <= value <= 60:
        raise ValueError("Select 1–60 CPU seconds per candidate")
    return float(value)


def fixed_pairs(documents, tokenizer, split, limit):
    from thoughtformula import token_sequences

    sample = sorted((doc for doc in documents if doc["split"] == split),
                    key=lambda row: (row["content_sha256"], row["id"]))
    windows = []
    for row in sample:
        try:
            choices = token_sequences(tokenizer, [row["text"]], block_size=BLOCK_SIZE, max_sequences=16)
        except ValueError:
            continue
        index = int(row["content_sha256"][:8], 16) % len(choices)
        windows.append(choices[index])
        if len(windows) == limit:
            return tuple(windows)
    raise ValueError(f"Only {len(windows)} representable {split} windows for the fixed benchmark")


def measure(name, corpus, tokenizer_artifact, seconds):
    import resource

    from thoughtform.artifacts import load_artifact
    from thoughtform.recipes import initialize
    from thoughtformula import TrainingConfig, evaluate, fit, parameter_count

    seconds = cpu_budget(seconds)
    selected = load_artifact(tokenizer_artifact)
    receipt, documents = load_corpus(corpus)
    if receipt["sha256"] != selected.receipt["corpus_sha256"]:
        raise ValueError("Select the tokenizer artifact for this benchmark corpus")
    tokenizer = selected.tokenizer
    # The benchmark initializes all candidates from the same seed.
    del selected
    training = fixed_pairs(documents, tokenizer, "train", 64)
    heldout = fixed_pairs(documents, tokenizer, "validation", 16)
    recipe = recipe_for_probe(name)
    model = initialize(recipe, tokenizer, seed=SEED)
    before = evaluate(model, heldout, block_size=BLOCK_SIZE, max_sequences=len(heldout))
    config = TrainingConfig(
        max_steps=100000, block_size=BLOCK_SIZE, learning_rate=0.0015,
        max_seconds=4 * seconds + 10, seed=SEED, shuffle=False,
    )
    started_cpu, started_wall = process_time(), monotonic()
    result = fit(model, training, config, stop=lambda: process_time() - started_cpu >= seconds)
    cpu, wall = process_time() - started_cpu, monotonic() - started_wall
    if not result.state.tokens or cpu < seconds:
        raise RuntimeError("The optimizer did not use the selected CPU budget")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    after = evaluate(model, heldout, block_size=BLOCK_SIZE, max_sequences=len(heldout))
    return {
        "shape": name, "width": recipe.width, "layers": recipe.layers, "hidden": recipe.hidden,
        "parameters": parameter_count(model), "cpu_seconds": cpu, "wall_seconds": wall,
        "steps": result.state.step, "tokens": result.state.tokens,
        "tokens_per_cpu_second": result.state.tokens / cpu,
        "process_peak_rss_bytes": int(peak if sys.platform == "darwin" else peak * 1024),
        "validation": {"before": before, "after": after},
        "corpus_sha256": receipt["sha256"], "train_windows_sha256": identity(training),
        "validation_windows_sha256": identity(heldout),
    }


def benchmark(corpus, tokenizer_artifact, seconds=10):
    if sys.platform not in ("darwin", "linux"):
        raise ValueError("The process CPU and RSS probe requires macOS or Linux")
    seconds = cpu_budget(seconds)
    cases = []
    for shape in SHAPES:
        result = subprocess.run(
            [sys.executable, "-m", "hypnosis.scale_benchmark", shape, str(Path(corpus).resolve()),
             str(Path(tokenizer_artifact).resolve()), str(seconds)],
            timeout=4 * seconds + 60, check=True, capture_output=True, text=True,
        )
        cases.append(json.loads(result.stdout))
    for field in ("corpus_sha256", "train_windows_sha256", "validation_windows_sha256"):
        if len({case[field] for case in cases}) != 1:
            raise ValueError("A candidate used different token windows")
    return {
        "status": "completed", "schema": "hero-scale/1", "platform": platform.system(),
        "machine": platform.machine(), "python": platform.python_version(),
        "cpu_seconds_per_candidate": seconds, "block_size": BLOCK_SIZE, "candidates": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shape", choices=SHAPES)
    parser.add_argument("corpus")
    parser.add_argument("tokenizer_artifact")
    parser.add_argument("seconds", type=float)
    args = parser.parse_args()
    print(json.dumps(measure(args.shape, args.corpus, args.tokenizer_artifact, args.seconds), allow_nan=False))
