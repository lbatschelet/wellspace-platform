"""Keeps the lists of promises honest: every promise is either tested or listed as open."""

import ast
import re
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parents[2]
PYTHON_TESTS = [REPOSITORY / "server" / "tests", REPOSITORY / "worker" / "tests"]
WEB = REPOSITORY / "web"


def promises() -> dict[str, dict[str, str]]:
    """Between the parts, and between the modules inside the server."""
    groups = yaml.safe_load((REPOSITORY / "contracts" / "promises.yaml").read_text())
    modules = yaml.safe_load((REPOSITORY / "contracts" / "modules.yaml").read_text())
    found = {key: promise for group in groups.values() for key, promise in group.items()}
    for module in modules.values():
        whole = {"open": module["open"]} if "open" in module else {}
        found |= {key: promise | whole for key, promise in module["promises"].items()}
    return found


def test_no_two_promises_have_the_same_id() -> None:
    texts = [REPOSITORY / "contracts" / name for name in ("promises.yaml", "modules.yaml")]
    ids = [key for path in texts for key in re.findall(r"^ +([A-Z]\d+): \{", path.read_text(), re.MULTILINE)]
    assert len(ids) == len(set(ids)) == len(promises())


def _marked(decorator: ast.expr) -> set[str]:
    match decorator:
        case ast.Call(func=ast.Attribute(attr="promise"), args=arguments):
            return {str(a.value) for a in arguments if isinstance(a, ast.Constant)}
    return set()


def named_in_python(source: str) -> set[str]:
    functions = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.FunctionDef)]
    decorators = [d for f in functions if f.name.startswith("test_") for d in f.decorator_list]
    return set().union(*(_marked(d) for d in decorators))


def named_in_typescript(source: str) -> set[str]:
    titles = re.findall(r"""\b(?:it|test)\(\s*(["'`])(.*?)\1""", source)
    return {key for _, title in titles for key in re.findall(r"\[([A-Z]\d+)\]", title)}


def named_in_tests() -> set[str]:
    python = [path for folder in PYTHON_TESTS for path in folder.rglob("test_*.py")]
    typescript = [
        path
        for pattern in ("*.test.ts", "*.test.tsx", "*.spec.ts")
        for path in WEB.rglob(pattern)
        if "node_modules" not in path.parts
    ]
    found = [named_in_python(path.read_text()) for path in python]
    found += [named_in_typescript(path.read_text()) for path in typescript]
    return set().union(*found)


def test_every_promise_is_tested_or_open() -> None:
    open_ones = {key for key, promise in promises().items() if "open" in promise}
    missing = promises().keys() - named_in_tests() - open_ones
    assert not missing, f"No test names these promises: {sorted(missing)}"


def test_every_tested_promise_can_be_broken_on_purpose() -> None:
    """checks/breaks.py makes each break and expects the tests that name the promise to fail."""
    breaks = yaml.safe_load((REPOSITORY / "contracts" / "breaks.yaml").read_text())
    tested = {key for key, promise in promises().items() if "open" not in promise}
    assert breaks.keys() == tested, f"Fix contracts/breaks.yaml: {sorted(breaks.keys() ^ tested)}"


def test_no_tested_promise_is_listed_as_open() -> None:
    stale = {key for key, promise in promises().items() if "open" in promise} & named_in_tests()
    assert not stale, f"Remove `open` from these promises, they have tests: {sorted(stale)}"


def test_tests_name_only_promises_that_exist() -> None:
    unknown = named_in_tests() - promises().keys()
    assert not unknown, f"Not in promises.yaml or modules.yaml: {sorted(unknown)}"


def test_reading_test_names() -> None:
    assert named_in_python('@pytest.mark.promise("A1", "B2")\ndef test_x(): ...') == {"A1", "B2"}
    assert named_in_python('@pytest.mark.promise("A1")\ndef helper(): ...') == set()
    assert named_in_typescript('it("[A7] saves it all", () => {})') == {"A7"}
    assert named_in_typescript("// [A7] is not a test") == set()
