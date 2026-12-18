import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hypnosis.hero_evaluation import CASES, CATEGORIES, SUITE, evaluate_cases, score


class HeroEvaluationTests(unittest.TestCase):
    def test_authored_references_and_scoring_denominators(self):
        expected = {case.prompt: case.reference for case in CASES if case.category != "functional"}
        development = evaluate_cases(expected.__getitem__)
        validation = evaluate_cases(expected.__getitem__, cohort="validation")
        for report in (development, validation):
            self.assertEqual(set(report["categories"]), set(CATEGORIES))
            self.assertEqual(len(report["cases"]), 14)
            self.assertEqual(report["categories"]["functional"],
                             {"passed": 0, "cases": 2, "scored": 0, "checks_run": 0, "checks_available": 8})
            self.assertEqual(sum(row["passed"] is True for row in report["cases"]), 12)
        self.assertFalse({row["id"] for row in development["cases"]} &
                         {row["id"] for row in validation["cases"]})

    def test_coding_completion_compares_structure_without_execution(self):
        case = next(item for item in CASES if item.id == "complete-signed")
        self.assertIs(score(case, "(a - b)"), True)
        self.assertIs(score(case, 'open("not-a-fixture")'), False)
        self.assertIs(score(case, "a + b"), False)
        functional = next(item for item in CASES if item.id == "function-max")
        self.assertIsNone(score(functional, functional.reference))

    def test_authored_functional_vectors_match_independent_oracles(self):
        oracles = {
            "function-max": max,
            "function-bounds": lambda x, low, high: x in range(low, high + 1),
            "function-scale": lambda n: sum([n, n, n], 2),
            "function-div": lambda a, b: divmod(a, b)[0] if b else 0,
        }
        for case in CASES:
            if case.id in oracles:
                for arguments, expected in case.inputs:
                    self.assertEqual(oracles[case.id](*arguments), expected)

    def test_sealed_cohort_requires_an_exact_digest_and_disjoint_prompts(self):
        with TemporaryDirectory() as directory:
            fixture = Path(directory) / "sealed.json"
            case = dict(id="test-math", category="arithmetic", prompt="Only a number: 9 + 5?",
                        reference="14", expected="14")

            def write():
                fixture.write_text(json.dumps({"schema": "hero-sealed-cohort/1", "suite": SUITE, "cases": [case]}))
                return hashlib.sha256(fixture.read_bytes()).hexdigest()

            digest = write()
            result = evaluate_cases(lambda _: "14", cohort="sealed-test", sealed_path=fixture, sealed_sha256=digest)
            self.assertEqual(result["categories"]["arithmetic"]["passed"], 1)
            with self.assertRaises(ValueError):
                evaluate_cases(lambda _: "", cohort="sealed-test", sealed_path=fixture, sealed_sha256="0" * 64)
            case["prompt"] = CASES[0].prompt
            with self.assertRaises(ValueError):
                evaluate_cases(lambda _: "", cohort="sealed-test", sealed_path=fixture, sealed_sha256=write())
