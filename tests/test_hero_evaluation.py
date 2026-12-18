import unittest

from hypnosis.hero_evaluation import CASES, evaluate_cases, score


class HeroEvaluationTests(unittest.TestCase):
    def test_authored_references_cover_all_five_categories(self):
        references = {item.prompt: item.reference for item in CASES}
        result = evaluate_cases(references.__getitem__)
        self.assertEqual(len(result["categories"]), 5)
        self.assertEqual(len({case.id for case in CASES}), 20)
        self.assertTrue(all(row["passed"] for row in result["cases"]))
        self.assertEqual(sum(row["checks"] for row in result["cases"]), 28)

    def test_behavior_checks_refuse_syntactically_valid_wrong_answers(self):
        case = next(item for item in CASES if item.id == "function-div")
        self.assertEqual(score(case, "def solve(a, b):\n    return 0"), (False, 1, 4))
        self.assertEqual(score(case, "def solve(a, b):\n    return a // b if b else 0"), (True, 4, 4))

    def test_candidate_statements_calls_and_unknown_names_never_run(self):
        case = next(item for item in CASES if item.id == "function-max")
        for source in (
            "def solve(a, b):\n    return open('anything')",
            "import os\ndef solve(a, b):\n    return a",
            "def solve(a, b):\n    return unknown",
            "def solve(a, b):\n    return a ** b",
            "def solve(a, b):\n    return",
        ):
            self.assertEqual(score(case, source), (False, 0, 4))
