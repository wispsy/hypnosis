"""A versioned authored suite for local Hero candidate comparisons."""

import ast
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re


SUITE = "hero-eval/2.1"
MAX_OUTPUT = 4096
CATEGORIES = ("comprehension", "arithmetic", "python-syntax", "code-completion",
              "output-prediction", "functional", "general-language")
MAX_SEALED_BYTES = 64 * 1024


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    prompt: str
    reference: str
    expected: str = ""
    prefix: str = ""
    inputs: tuple = ()


CASES = (
    Case("read-order", "comprehension", "A bell rang after tea and before lunch. What came first? Answer in one word.\n",
         "tea", "tea"),
    Case("read-reference", "comprehension", "Jo left a blue mug on the desk. Ren moved the mug to a shelf. Where is the mug now?\n",
         "shelf", "shelf"),
    Case("read-condition", "comprehension", "The shop opens on Sundays only in July. It is February and Sunday. Is the shop open? Answer yes or no.\n",
         "no", "no"),
    Case("read-comparison", "comprehension", "Ari has four books. Bea has two more books than Ari. Who has more books?\n",
         "Bea", "Bea"),
    Case("math-sum", "arithmetic", "Answer with one integer. What is 47 + 28?\n", "75", "75"),
    Case("math-signed", "arithmetic", "Answer with one integer. What is -11 - 9?\n", "-20", "-20"),
    Case("math-product", "arithmetic", "Answer with one integer. What is 13 times 7?\n", "91", "91"),
    Case("math-remainder", "arithmetic", "Answer with one integer. What is the remainder when 31 is divided by 8?\n", "7", "7"),
    Case("syntax-def", "python-syntax", "Complete this function with one Python statement.\ndef solve(a):\n    ",
         "return a\n", prefix="def solve(a):\n    "),
    Case("syntax-if", "python-syntax", "Complete the Python block with one statement.\nif True:\n    ",
         "value = 1\n", prefix="if True:\n    "),
    Case("syntax-list", "python-syntax", "Close the list to make valid Python.\nitems = [2, 3",
         "]", prefix="items = [2, 3"),
    Case("syntax-tuple", "python-syntax", "Complete the tuple to make valid Python.\npair = (1,",
         " 2)", prefix="pair = (1,"),
    Case("complete-signed", "code-completion", "Complete the expression for the difference.\ndef solve(a, b):\n    return ",
         "a - b", prefix="def solve(a, b):\n    return "),
    Case("complete-parity", "code-completion", "Complete the expression for whether n is even.\ndef solve(n):\n    return ",
         "n % 2 == 0", prefix="def solve(n):\n    return "),
    Case("complete-clamp", "code-completion", "Return x if positive, otherwise zero.\ndef solve(x):\n    return ",
         "x if x > 0 else 0", prefix="def solve(x):\n    return "),
    Case("complete-tens", "code-completion", "Return the tens digit of a nonnegative integer.\ndef solve(n):\n    return ",
         "n // 10 % 10", prefix="def solve(n):\n    return "),
    Case("function-max", "functional", "Write only def solve(a, b): returning the larger integer.\n",
         "def solve(a, b):\n    return a if a >= b else b",
         inputs=(((3, -7), 3), ((-9, -2), -2), ((0, 0), 0), ((2, 11), 11))),
    Case("function-bounds", "functional", "Write only def solve(x, low, high): returning whether x is within both inclusive bounds.\n",
         "def solve(x, low, high):\n    return low <= x <= high",
         inputs=(((0, 0, 3), True), ((3, 0, 3), True), ((4, 0, 3), False), ((-1, 0, 3), False))),
    Case("function-scale", "functional", "Write only def solve(n): returning three times n plus two.\n",
         "def solve(n):\n    return 3 * n + 2",
         inputs=(((-4,), -10), ((0,), 2), ((2,), 8), ((13,), 41))),
    Case("function-div", "functional", "Write only def solve(a, b): returning the floor quotient, or zero when b is zero.\n",
         "def solve(a, b):\n    return a // b if b != 0 else 0",
         inputs=(((-7, 3), -3), ((9, 0), 0), ((7, 3), 2), ((4, -3), -2))),
    Case("output-slice", "output-prediction", "What single line prints?\nprint('train'[1:4])\n", "rai", "rai"),
    Case("output-range", "output-prediction", "What integer prints?\nprint(sum(range(1, 5, 2)))\n", "4", "4"),
    Case("output-index", "output-prediction", "What integer prints?\nprint([3, 5, 7][-2])\n", "5", "5"),
    Case("output-repeat", "output-prediction", "What single line prints?\nprint('ab' * 2)\n", "abab", "abab"),
    Case("language-plural", "general-language", "Give only the plural of 'child'.\n", "children", "children"),
    Case("language-antonym", "general-language", "Which word is the opposite of 'absent': present or quiet?\n", "present", "present"),
    Case("language-tense", "general-language", "Give only the past tense of 'write'.\n", "wrote", "wrote"),
    Case("language-word", "general-language", "Fill the blank with one word: The keys ___ on the table. Answer 'is' or 'are'.\n", "are", "are"),
)

VALIDATION = {
    "read-condition", "read-comparison", "math-product", "math-remainder", "syntax-list", "syntax-tuple",
    "complete-clamp", "complete-tens", "function-scale", "function-div", "output-index", "output-repeat",
    "language-tense", "language-word",
}


def _normalize(text):
    return " ".join(text.strip().rstrip(".").casefold().split())


def score(case, response):
    """Check text, syntax or a reference AST without executing candidate code."""
    if case.category == "functional":
        return None
    if not isinstance(response, str) or not response.strip() or len(response) > MAX_OUTPUT:
        return False
    if case.category in ("comprehension", "general-language"):
        return _normalize(response) == case.expected.casefold()
    if case.category == "output-prediction":
        return response.strip() == case.expected
    if case.category == "arithmetic":
        clean = response.strip().rstrip(".")
        return bool(re.fullmatch(r"[+-]?[0-9]{1,12}", clean) and int(clean) == int(case.expected))
    try:
        parsed = ast.parse(case.prefix + response)
        if case.category == "python-syntax":
            return bool(parsed.body)
        return ast.dump(parsed) == ast.dump(ast.parse(case.prefix + case.reference))
    except (ValueError, SyntaxError, RecursionError):
        return False


def _sealed_cases(path, expected_digest):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_SEALED_BYTES + 1)
    if len(raw) > MAX_SEALED_BYTES or sha256(raw).hexdigest() != expected_digest:
        raise ValueError("Sealed test cohort does not match its pinned digest and byte budget")
    receipt = json.loads(raw)
    if receipt.get("schema") != "hero-sealed-cohort/1" or receipt.get("suite") != SUITE:
        raise ValueError("Unsupported sealed test cohort")
    rows = receipt["cases"]
    if type(rows) is not list or not 1 <= len(rows) <= 64:
        raise ValueError("Select a bounded sealed cohort")
    cases = tuple(Case(**row) for row in rows)
    ids = {case.id for case in CASES}
    prompts = {case.prompt for case in CASES}
    for case in cases:
        if (type(case.id) is not str or not re.fullmatch("[a-z0-9-]{1,64}", case.id) or
                any(type(value) is not str or len(value) > MAX_OUTPUT for value in
                    (case.prompt, case.reference, case.expected, case.prefix)) or
                not case.prompt or case.category not in CATEGORIES or
                type(case.inputs) not in (tuple, list) or len(case.inputs) > 32 or
                case.id in ids or case.prompt in prompts):
            raise ValueError("Sealed cohort contains an invalid or overlapping case")
        ids.add(case.id)
        prompts.add(case.prompt)
    return cases


def evaluate_cases(generate, *, cohort="development", sealed_path=None, sealed_sha256=None):
    """Score a finite cohort. Functional checks remain pending isolation."""
    if cohort == "sealed-test" and sealed_path and sealed_sha256:
        cases = _sealed_cases(sealed_path, sealed_sha256)
    elif cohort in ("development", "validation") and not sealed_path and not sealed_sha256:
        cases = tuple(case for case in CASES if (case.id in VALIDATION) == (cohort == "validation"))
    else:
        raise ValueError("Select one compatible evaluation cohort and its required identity")
    categories = {}
    rows = []
    for case in cases:
        functional = case.category == "functional"
        if not functional and not score(case, case.reference):
            raise ValueError(f"Reference fixture failed: {case.id}")
        passed = None if functional else score(case, generate(case.prompt))
        totals = categories.setdefault(case.category, {"passed": 0, "cases": 0, "scored": 0, "checks_run": 0,
                                                       "checks_available": 0})
        totals["passed"] += passed is True
        totals["cases"] += 1
        totals["scored"] += passed is not None
        totals["checks_available"] += len(case.inputs) if functional else 0
        rows.append({"id": case.id, "status": "execution-disabled" if functional else "scored", "passed": passed})
    return {"status": "completed", "suite": SUITE, "cohort": cohort,
            "cohort_sha256": sealed_sha256, "categories": categories, "cases": rows}


def evaluate_artifact(path, **options):
    from thoughtform.artifacts import load_artifact

    artifact = load_artifact(path)
    adapter = artifact.adapter()
    result = evaluate_cases(lambda prompt: "".join(delta.text for delta in adapter.stream(prompt)), **options)
    return {**result, "artifact_sha256": artifact.receipt["checkpoint"]["sha256"]}
