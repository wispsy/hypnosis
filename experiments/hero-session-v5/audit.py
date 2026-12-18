"""Independently audit the frozen Hero Nano trajectories before continuing."""
from datetime import datetime
import json
from math import isclose
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from convergence import COHORTS, SPLITS, ConvergenceSession, artifact_hash, sha256
from hypnosis.data import load_corpus
from hypnosis.evaluation import thoughtformula_metrics
from hypnosis.selection import is_coding
from hypnosis.training import _read, _write
from thoughtform.artifacts import load_artifact


ROOT = Path("/srv/wispsy/training")
PHASES = {"hero": ("hero", "general_heldout"), "coding": ("hero-coding", "coding_heldout")}
COUNTS = ("tokens", "sequences", "documents_available", "documents_representable",
          "documents_unknown", "documents_selected", "coverage")
VALUES = ("loss", "perplexity")
SAMPLE = (*COUNTS, "selected_ids", "selected_window_indexes", "selected_sources", "sequence_limit")
CONTEXT = ("profile", "corpus_sha256", "recipe_sha256", "pairs_sha256", "tokenizer_sha256", "order")
POLICY = ("block_size", "learning_rate", "seed", "shuffle", "lora_only")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same_scores(current, saved):
    return all(isclose(current[key], saved[key], rel_tol=1e-10, abs_tol=1e-12) for key in VALUES)


def same_windows(current, prior):
    return all(current[key] == prior[key] for key in SAMPLE)


def native(path, identity, model=None):
    artifact = load_artifact(path)
    require(artifact.receipt["corpus_sha256"] == identity["corpus_sha256"], "Corpus mismatch")
    require(artifact.receipt["tokenizer_sha256"] == identity["tokenizer_sha256"], "Tokenizer mismatch")
    require(model is None or artifact.recipe.model_id == model, "Model mismatch")
    manifest = artifact.model.weights
    require(artifact.state.step > 0 and any(getattr(weight, "m", None) is not None
                                          for weight in manifest.values()), "Adam state missing")
    return artifact


def metrics(artifact, groups):
    return {name: thoughtformula_metrics(artifact.model, artifact.tokenizer, groups[name],
                                         block_size=32, max_sequences=16) for name in COHORTS}


def public_metrics(values):
    return {name: {split: {key: values[name][split][key] for key in (*VALUES, *COUNTS)}
                   for split in SPLITS} for name in COHORTS}


def verify_boundary(path, row, identity, model):
    artifact = native(path, identity, model)
    require((artifact_hash(artifact), artifact.state.step, artifact.state.tokens) ==
            (row["sha256"], row["step"], row["tokens"]), "Native boundary differs from session receipt")
    return artifact


def within(directory, path):
    path = path.resolve(strict=True)
    path.relative_to(directory.resolve(strict=True))
    return path


def duration(receipt):
    start, finish, deadline = (datetime.fromisoformat(receipt[key])
                               for key in ("started_utc", "finished_utc", "deadline_utc"))
    require(start < finish <= deadline and (deadline - start).total_seconds() == 36000,
            "Session exceeded its original deadline or receipt time is invalid")
    return (finish - start).total_seconds()


def main():
    current = ROOT / "state/session-04"
    prior = ROOT / "state/session-03"
    state, previous = (_read(directory / "session.json") for directory in (current, prior))
    require(state["session"] == "HERO-SESSION-04" and state["status"] == "completed" and not state["active"],
            "Session 04 did not complete")
    elapsed = duration(state)
    identity = state["identity"]
    require(all(identity[key] == previous["identity"][key] for key in
                ("runtime", "tokenizer_sha256", "corpus_sha256")), "Prior frozen identity differs")
    require(_read(ROOT / "runtime/identity.json") == identity["runtime"], "Runtime identity mismatch")
    for operation in ("launch.py", "controller.py"):
        require(sha256(ROOT / "runtime/session-04" / operation) == identity["operations"][operation],
                "Installed Session 04 operation differs from its recorded bytes")
    require(sha256(prior / "post-experiment-verification.json") == identity["baseline_audit_sha256"],
            "Session 03 audit changed")
    corpus, documents = load_corpus(ROOT / "inputs/corpus")
    require(corpus["sha256"] == identity["corpus_sha256"], "Frozen corpus digest mismatch")
    groups = {name: [doc for doc in documents if is_coding(doc) == (name == "coding_heldout")]
              for name in COHORTS}
    probe = ConvergenceSession(ROOT)
    probe.documents = documents
    curves = _read(current / "curves.json")["phases"]
    comparison = _read(current / "comparison.json")
    require(comparison == _read(ROOT / "backups/session-04/comparison.json"), "Backup comparison differs")
    selected = {}
    published = {}
    for phase, (model, primary) in PHASES.items():
        old = previous["phases"][phase]
        old_path = within(prior, prior / old["artifact"])
        old_artifact = verify_boundary(old_path, old, identity, model)
        require(old["sha256"] == identity["prior_checkpoint_sha256"][phase], "Wrong continuation base")
        old_context = _read(old_path.with_name("context.json"))
        old_metrics = metrics(old_artifact, groups)
        end = state["phases"][phase]
        final_path = within(current, current / end["artifact"])
        final_artifact = verify_boundary(final_path, end, identity, model)
        for session, original in (("session-03", old_artifact), ("session-04", final_artifact)):
            backup = ROOT / "backups" / session / phase / "artifact.json"
            copy = native(backup, identity, model)
            require(copy.receipt == original.receipt and copy.state == original.state,
                    "Native staged backup differs")
        paths = {old["sha256"]: old_path, end["sha256"]: final_path}
        missing = {point["checkpoint_sha256"] for point in curves[phase]} - paths.keys()
        for path in (*current.glob(f"session-04-{phase}-*/artifact.json"),
                     *current.glob(f"session-04-{phase}-*/checkpoints/step-*/artifact.json")):
            if not missing:
                break
            digest = _read(path, 65536)["checkpoint"]["sha256"]
            if digest in missing:
                paths[digest] = within(current, path)
                missing.remove(digest)
        require(not missing, "A recorded convergence point is missing its native artifact")

        public_curve = []
        private_candidates = []
        previous_hash = None
        prior_step = -1
        prior_tokens = -1
        for point in curves[phase]:
            digest = point["checkpoint_sha256"]
            path = paths[digest]
            artifact = native(path, identity, model)
            context = _read(path.with_name("context.json"))
            require(all(context[key] == old_context[key] for key in CONTEXT), "Continuation windows changed")
            require(all(getattr(artifact.training_config, key) == getattr(old_artifact.training_config, key)
                        for key in POLICY), "Native optimizer policy changed")
            require(artifact.receipt["parent_sha256"] == old_artifact.receipt["parent_sha256"],
                    "Specialization parent changed")
            require((artifact.state.step, artifact.state.tokens, artifact.state.elapsed_seconds) ==
                    (point["step"], point["tokens"], point["optimizer_seconds"]), "Curve counters differ")
            require(prior_step < point["step"] and prior_tokens < point["tokens"], "Counters did not advance")
            prior_step, prior_tokens = point["step"], point["tokens"]
            if previous_hash is None:
                require(digest == old["sha256"], "Curve must begin at the audited Session 03 boundary")
            else:
                require(context["continued_from_sha256"] == previous_hash, "Exact continuation link changed")
            previous_hash = digest

            values = old_metrics if digest == old["sha256"] else metrics(artifact, groups)
            for cohort in COHORTS:
                for split in SPLITS:
                    row, original = values[cohort][split], old_metrics[cohort][split]
                    saved = point["heldout"][cohort][split]
                    require(same_windows(row, original) and same_scores(row, saved) and
                            all(row[key] == saved[key] for key in ("tokens", "sequences")),
                            "Fixed cohort measurements did not reproduce")
            training = probe.fixed_training_probe(phase, artifact)
            recorded = point["training_probe"]
            require(same_windows(training, recorded) and same_scores(training, recorded),
                    "Fixed training probe did not reproduce")
            public_curve.append({
                "step": artifact.state.step, "tokens": artifact.state.tokens,
                "optimizer_seconds": artifact.state.elapsed_seconds,
                "training_probe": {key: training[key] for key in (*VALUES, *COUNTS)},
                "heldout": public_metrics(values),
            })
            private_candidates.append((values[primary]["validation"]["loss"], -artifact.state.step,
                                       path, digest, values))

        require(previous_hash == end["sha256"], "Final checkpoint is absent from the verified curve")
        for cohort in COHORTS:
            for split in SPLITS:
                for side, observed in (("prior", public_curve[0]), ("current", public_curve[-1])):
                    reported = comparison[phase][cohort][split][side]
                    measured = observed["heldout"][cohort][split]
                    require(same_scores(reported, measured) and all(reported[key] == measured[key]
                            for key in ("tokens", "sequences", "coverage")), "Published comparison differs")

        baseline_02 = ROOT / "priors" / ("hero-continued" if phase == "hero" else "hero-coding") / "artifact.json"
        candidate_02 = load_artifact(baseline_02)
        values_02 = metrics(candidate_02, groups)
        public_02 = public_metrics(values_02)
        match_02 = {
            cohort: {split: public_02[cohort][split] if
                     candidate_02.receipt["tokenizer_sha256"] == identity["tokenizer_sha256"] and
                     same_windows(values_02[cohort][split], old_metrics[cohort][split]) else None
                     for split in SPLITS} for cohort in COHORTS
        }
        _, neg_step, path, digest, values = min(private_candidates, key=lambda item: item[:2])
        selected[phase] = {"artifact": str(path.relative_to(ROOT)), "sha256": digest, "metrics": values}
        published[phase] = {
            "model": model, "criterion": f"{primary} validation loss",
            "parameters": final_artifact.recipe.configuration(len(final_artifact.tokenizer.vocab)),
            "prior_step": old["step"], "prior_tokens": old["tokens"],
            "final_step": end["step"], "final_tokens": end["tokens"],
            "session_steps": end["step"] - old["step"], "session_tokens": end["tokens"] - old["tokens"],
            "best_step": -neg_step,
            "best_origin": "session-03" if digest == old["sha256"] else
                           "session-04-final" if digest == end["sha256"] else "session-04-earlier",
            "session_02_matched": match_02, "curve": public_curve,
        }

    public = {"status": "verified", "elapsed_seconds": elapsed, "starts": state["starts"],
              **{key: state[key] for key in ("started_utc", "finished_utc", "deadline_utc")},
              "models": published}
    _write(current / "session-05-selection.json",
           {"session": state["session"], "session_sha256": sha256(current / "session.json"),
            "identity": identity, "selection": selected})
    print(json.dumps(public, allow_nan=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
