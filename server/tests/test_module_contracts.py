"""Keeps contracts/modules.yaml honest: a module offers exactly what its contract lists."""

import ast
import importlib
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import grimp
import pytest
import yaml

from wellspace.common.errors import Problem

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACTS: dict[str, Any] = yaml.safe_load((REPOSITORY / "contracts" / "modules.yaml").read_text())
SOURCE = REPOSITORY / "server" / "src" / "wellspace"
WORKER = REPOSITORY / "worker" / "src" / "wellspace_worker"


def members(name: str, value: object) -> set[str]:
    """What a class of ours offers itself, apart from what it inherits. Read from its source."""
    if not isinstance(value, type) or not value.__module__.startswith("wellspace."):
        return set()
    path = SOURCE.parent / f"{value.__module__.replace('.', '/')}.py"
    return written_in(path.read_text(), value.__name__, name)


def written_in(source: str, original: str, name: str) -> set[str]:
    """The fields and methods of a class, as `name.field`. Nothing if the class is not in this source."""
    classes = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ClassDef) and n.name == original]
    body = [node for each in classes for node in each.body]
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


def offered_by_worker(file: Path) -> set[str]:
    """What stands in the file's `__all__`. Only read, because the server never loads code of the worker."""
    if not file.exists():
        return set()
    names = listed(file.read_text())
    # A folder's contract.py passes on classes from the files beside it.
    files = file.parent.glob("*.py") if file.name == "contract.py" else [file]
    sources = [path.read_text() for path in files]
    return names.union(*(written_in(source, name, name) for source in sources for name in names))


def listed(source: str) -> set[str]:
    for node in ast.parse(source).body:
        match node:
            case ast.Assign(targets=[ast.Name(id="__all__")], value=value):
                return set(ast.literal_eval(value))
    return set()


def worker_file(module: str) -> Path:
    path = WORKER / module.removeprefix("worker/")
    return path / "contract.py" if path.is_dir() else path.with_suffix(".py")


def offered(module: str) -> set[str]:
    if module.startswith("worker/"):
        return offered_by_worker(worker_file(module))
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


def around_the_entrance(imports: Iterable[tuple[str, str]]) -> set[str]:
    """Where a file takes something from inside another module of the server."""
    found = set()
    for user, used in imports:
        mine, other = user.split(".")[1], used.split(".")[1]
        # `common` is open to all, and `config` puts the pages of `web` together.
        free = other in {mine, "common"} or (mine, other) == ("config", "web")
        if not free and used != f"wellspace.{other}.contract":
            found.add(f"{user} uses {used}")
    return found


def test_a_module_of_the_server_is_used_only_through_its_contract() -> None:
    graph = grimp.build_graph("wellspace", cache_dir=None)
    files = graph.modules - {"wellspace"}
    imports = {(file, used) for file in files for used in graph.find_modules_directly_imported_by(file)}
    assert ("wellspace.web.guard", "wellspace.accounts.contract") in imports
    assert around_the_entrance(imports) == set()


def test_a_way_around_the_entrance_is_noticed() -> None:
    def used(user: str, other: str) -> bool:
        return bool(around_the_entrance([(f"wellspace.{user}", f"wellspace.{other}")]))

    assert used("answers.services", "projects.models")
    assert used("export.table", "questiontypes.steps")
    assert used("config.maintenance", "answers.services")
    assert used("answers.services", "projects")
    assert not used("answers.services", "projects.contract")
    assert not used("answers.services", "answers.models")
    assert not used("answers.services", "common.lock")
    assert not used("config.urls", "web.pages")


def imported(source: str) -> set[tuple[str, str]]:
    """What a file of the worker takes from others: the module, and the name."""
    found = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)]
    return {
        (node.module.removeprefix("wellspace_worker").lstrip(".").replace(".", "/"), alias.name)
        for node in found
        if node.module and node.module.startswith("wellspace_worker")
        for alias in node.names
    }


def not_allowed(folder: Path, source: str) -> set[str]:
    """What a file in this folder of the worker takes although the other module does not offer it."""
    found = set()
    for module, name in imported(source):
        whole = f"worker/{module.split('/')[0]}"
        if whole not in CONTRACTS or folder == WORKER / module.split("/")[0]:
            continue
        ready = "open" not in CONTRACTS[whole]
        entrance = "/" not in module or module.endswith("/contract")
        offers = {"contract", *CONTRACTS[whole]["offers"]}
        if ready and not (entrance and name in offers):
            found.add(f"{module}.{name}")
    return found


@pytest.mark.parametrize("path", sorted(WORKER.rglob("*.py")), ids=lambda path: str(path.relative_to(WORKER)))
def test_the_worker_uses_only_what_a_module_offers(path: Path) -> None:
    assert not_allowed(path.parent, path.read_text()) == set()


def test_what_a_module_of_the_worker_keeps_to_itself_is_noticed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONTRACTS, "worker/area", {"offers": {"import_area": {}}})
    entrance = "from wellspace_worker.area.contract import import_area"
    assert not_allowed(WORKER, entrance) == set()
    assert not_allowed(WORKER, "from wellspace_worker.area import contract as area") == set()
    assert not_allowed(WORKER, entrance.replace("import_area", "photo")) == {"area/contract.photo"}
    around = "def f():\n    from wellspace_worker.area.photo import read_photo"
    assert not_allowed(WORKER, around) == {"area/photo.read_photo"}
    assert not_allowed(WORKER / "area", around) == set()
    monkeypatch.setitem(CONTRACTS["worker/area"], "open", "comes next")
    assert not_allowed(WORKER, around) == set()


def test_the_list_of_a_worker_file_is_read_without_running_it(tmp_path: Path) -> None:
    file = tmp_path / "part.py"
    assert offered_by_worker(file) == set()
    file.write_text("raise SystemExit\n")
    assert offered_by_worker(file) == set()
    file.write_text(
        'import never\n__all__ = ["A", "f"]\nclass A:\n    b: int\n    _c: int\nclass B:\n    d: int'
    )
    assert offered_by_worker(file) == {"A", "A.b", "f"}
    entrance = tmp_path / "contract.py"
    entrance.write_text('from part import A\n__all__ = ["A"]\n')
    assert offered_by_worker(entrance) == {"A", "A.b"}
