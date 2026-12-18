"""A versioned authored suite for local Hero candidate comparisons."""

import ast
from dataclasses import dataclass
import re


SUITE = "hero-eval/2"
MAX_OUTPUT = 4096
ALLOWED_EXPRESSION = (
    ast.Expression, ast.Constant, ast.Name, ast.Load, ast.BinOp, ast.UnaryOp,
    ast.Compare, ast.IfExp, ast.BoolOp, ast.Add, ast.Sub, ast.Mult,
    ast.FloorDiv, ast.Mod, ast.UAdd, ast.USub, ast.Not, ast.And, ast.Or,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
)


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
         "a - b", prefix="def solve(a, b):\n    return ", inputs=(((8, 3), 5), ((0, 4), -4), ((-2, -3), 1))),
    Case("complete-parity", "code-completion", "Complete the expression for whether n is even.\ndef solve(n):\n    return ",
         "n % 2 == 0", prefix="def solve(n):\n    return ", inputs=(((0,), True), ((-3,), False), ((8,), True))),
    Case("complete-clamp", "code-completion", "Return x if positive, otherwise zero.\ndef solve(x):\n    return ",
         "x if x > 0 else 0", prefix="def solve(x):\n    return ", inputs=(((-7,), 0), ((0,), 0), ((5,), 5))),
    Case("complete-tens", "code-completion", "Return the tens digit of a nonnegative integer.\ndef solve(n):\n    return ",
         "n // 10 % 10", prefix="def solve(n):\n    return ", inputs=(((7,), 0), ((42,), 4), ((173,), 7))),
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
)


def scalar_function(source):
    """Extract one bounded pure integer expression and reject executable statements."""
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError("Expected one scalar function")
    function = tree.body[0]
    args = function.args
    if (function.name != "solve" or function.decorator_list or function.returns or function.type_params
            or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg or args.defaults
            or any(arg.annotation for arg in args.args)
            or len(function.body) != 1 or not isinstance(function.body[0], ast.Return)
            or function.body[0].value is None):
        raise ValueError("Expected solve with plain arguments and one return expression")
    names = [arg.arg for arg in args.args]
    expression = ast.Expression(function.body[0].value)
    nodes = tuple(ast.walk(expression))
    if len(nodes) > 64 or any(not isinstance(node, ALLOWED_EXPRESSION) for node in nodes):
        raise ValueError("Expression is outside the scalar fixture policy")
    for node in nodes:
        if isinstance(node, ast.Name) and node.id not in names:
            raise ValueError("Expression uses an undeclared name")
        if isinstance(node, ast.Constant) and (type(node.value) not in (bool, int) or abs(node.value) > 10000):
            raise ValueError("Expression contains an unsupported constant")
    return names, compile(expression, "<hero-scalar-fixture>", "eval")


def score(case, response):
    if not isinstance(response, str) or not response.strip() or len(response) > MAX_OUTPUT:
        return False, 0, len(case.inputs)
    if case.category == "comprehension":
        clean = " ".join(response.strip().rstrip(".").casefold().split())
        return clean == case.expected.casefold(), 0, 0
    if case.category == "arithmetic":
        clean = response.strip().rstrip(".")
        return bool(re.fullmatch(r"[+-]?[0-9]{1,12}", clean) and int(clean) == int(case.expected)), 0, 0
    try:
        if case.category == "python-syntax":
            return bool(ast.parse(case.prefix + response).body), 0, 0
        names, code = scalar_function(case.prefix + response)
        passed = 0
        for inputs, expected in case.inputs:
            try:
                value = eval(code, {"__builtins__": {}}, dict(zip(names, inputs, strict=True)))
            except (ValueError, ArithmeticError):
                continue
            passed += type(value) is type(expected) and value == expected
        return passed == len(case.inputs), passed, len(case.inputs)
    except (ValueError, SyntaxError, RecursionError):
        return False, 0, len(case.inputs)


def evaluate_cases(generate):
    """Score each authored case, returning all denominators and no generated text."""
    categories = {}
    rows = []
    for case in CASES:
        if not score(case, case.reference)[0]:
            raise ValueError(f"Reference fixture failed: {case.id}")
        passed, checks_passed, checks = score(case, generate(case.prompt))
        totals = categories.setdefault(case.category, {"passed": 0, "cases": 0, "checks_passed": 0, "checks": 0})
        totals["passed"] += passed
        totals["cases"] += 1
        totals["checks_passed"] += checks_passed
        totals["checks"] += checks
        rows.append({"id": case.id, "passed": passed, "checks_passed": checks_passed, "checks": checks})
    return {"status": "completed", "suite": SUITE, "categories": categories, "cases": rows}


def evaluate_artifact(path):
    from thoughtform.artifacts import load_artifact

    artifact = load_artifact(path)
    adapter = artifact.adapter()
    result = evaluate_cases(lambda prompt: "".join(delta.text for delta in adapter.stream(prompt)))
    return {**result, "artifact_sha256": artifact.receipt["checkpoint"]["sha256"]}
