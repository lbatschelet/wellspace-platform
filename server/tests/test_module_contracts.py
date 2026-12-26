"""Keeps contracts/modules.yaml honest: a module offers exactly what its contract lists."""

import ast
import importlib
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from wellspace.common.errors import Problem

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACTS: dict[str, Any] = yaml.safe_load((REPOSITORY / "contracts" / "modules.yaml").read_text())
SOURCE = REPOSITORY / "server" / "src" / "wellspace"


def members(name: str, value: object) -> set[str]:
    """What a class of ours offers itself, apart from what it inherits. Read from its source."""
    if not isinstance(value, type) or not value.__module__.startswith("wellspace."):
        return set()
    path = SOURCE.parent / f"{value.__module__.replace('.', '/')}.py"
    classes = [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.ClassDef)]
    body = next(c for c in classes if c.name == value.__name__).body
    names = {n.name for n in body if isinstance(n, ast.FunctionDef)}
    names |= {n.target.id for n in body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)}
    return {f"{name}.{member}" for member in names if not member.startswith("_")}


def exported(source: str) -> set[str]:
    """What a TypeScript file passes on: `export { a, type B } from './c'`."""
    groups = re.findall(r"^export (?:type )?\{([^}]*)\}", source, re.MULTILINE)
    return {
        name.strip().removeprefix("type ") for group in groups for name in group.split(",") if name.strip()
    }


def offered_by_package(package: Path) -> set[str]:
    """`editors.` stands before what `@wellspace/<package>/editors` offers."""
    folder = package / "src"
    below = {path.parent.name: exported(path.read_text()) for path in folder.glob("*/index.ts")}
    names = exported((folder / "index.ts").read_text())
    return names.union(*({f"{part}.{name}" for name in found} for part, found in below.items()))


def offered(module: str) -> set[str]:
    if module.startswith("web/"):
        return offered_by_package(REPOSITORY / module)
    if not (SOURCE / module / "contract.py").exists():
        return set()
    contract = importlib.import_module(f"wellspace.{module}.contract")
    names = set(contract.__all__)
    return names.union(*(members(name, getattr(contract, name)) for name in names))


@pytest.mark.parametrize("module", CONTRACTS)
def test_a_module_offers_what_its_contract_lists(module: str) -> None:
    listed = CONTRACTS[module]["offers"]
    ready = {name for name in listed if "open" not in listed[name] | CONTRACTS[module]}
    now = offered(module)
    assert not now - listed.keys(), f"Not in contracts/modules.yaml: {sorted(now - listed.keys())}"
    assert not ready - now, f"Promised in contracts/modules.yaml, but missing: {sorted(ready - now)}"
    assert not now - ready, f"Remove `open`, {module} offers these already: {sorted(now - ready)}"


def test_members_are_read_from_the_class_itself() -> None:
    assert "P.code" in members("P", Problem)
    assert members("P", int) == set()


def test_exports_are_read_from_typescript() -> None:
    source = "export { a, type B } from './c'\nexport type { D } from './d'\nexport {\n  e,\n} from './e'\n"
    assert exported(source) == {"a", "B", "D", "e"}
