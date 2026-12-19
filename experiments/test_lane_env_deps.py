"""Every lane's `run_ab.sh` environment names the client packages of the engines the lane runs (humemai/mmdbbench issue of the text-load `psycopg` failure).

A claim starts `bash ./run_ab.sh` in `uv run --no-project --with ...`, which has only the packages in that `cli()` line. The text-search lane named `duckdb` only, and its PostgreSQL
engine failed at open with `ModuleNotFoundError: No module named 'psycopg'` after SQLite and DuckDB had loaded. For each lane this test reads the `cli()` line and the default engine
list (`*_BACKENDS`), and checks that every third-party module that an engine class of the registry imports (its own source and its base classes', function-level imports included) is declared.
The engines are the roster of small_pass.py (humemai/mmdbbench#788: the table of the next pass), not the lane's older default: the default list of each `run_ab.sh` must equal the roster's (without the native
embedded ArcadeDB arm, which has its own environment), and every package those engines need must be in the `cli()` line (the kit of 2026-12-19 failed table at `arango` and document at `humemdb` after hours of loading).
It reads source only: no Docker, no engine, no client package needed.
"""

import ast
import inspect
import re
import shlex
import sys
import textwrap
from pathlib import Path

import pytest

import adapter_ci
import small_pass

HERE = Path(__file__).resolve().parent
STDLIB = set(sys.stdlib_module_names)
LOCAL = {f.stem for f in HERE.rglob("*.py")} | {d.name for d in HERE.iterdir() if d.is_dir()}
DIST = {
    "arango": "python-arango",
    "qdrant_client": "qdrant-client",
    "arcadedb": "arcadedb-jvm",
    "sqlean": "sqlean.py",
}  # import name -> package, where they differ
IMPLIED = {"python-arango": {"requests"}}  # a package that installs another one the engines import

# What a class needs: the imports in its own source and its base classes' (function-level ones included), `find_spec("pkg")` guards, the classes and functions of its own module that it uses by name,
# and, from the first-party helper modules it imports, the functions and classes it names there plus the helper's module-level imports (one level: further reaches the shared harness, which imports every client lazily).


def lane_ids():
    return [k for k, v in adapter_ci.LANES.items() if v["cli"]]


def declared(script):
    line = re.search(r"^cli\(\) \{ uv run (.*?) python ", script, re.M).group(1)
    toks = shlex.split(line)
    # a requirement may be `${VAR:-pkg==x}`: the default is the package the line installs when the variable is not set
    have = {
        re.split(r"[=<>\[]", re.sub(r"^\$\{\w+:-", "", toks[i + 1]))[0].lower().replace("_", "-")
        for i, t in enumerate(toks[:-1])
        if t == "--with"
    }
    return have.union(*(IMPLIED.get(h, set()) for h in have))


def _names(tree):
    found = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            found |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            found.add(n.module.split(".")[0])
        elif (
            isinstance(n, ast.Call)
            and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("find_spec", "import_module")
            and n.args
            and isinstance(n.args[0], ast.Constant)
            and isinstance(n.args[0].value, str)
        ):
            found.add(n.args[0].value.split(".")[0])
    return found


def _first_party(path):
    files = list(HERE.rglob(path + ".py")) or list(HERE.glob(path + "/__init__.py"))
    return ast.parse(files[0].read_text(encoding="utf-8")) if files else None


def _used_helpers(module, scope, seen):
    """Third-party names that the first-party helper modules need for what `scope` takes from them: the functions and classes it names (`alias.name` or `from helper import name`) with what those use in their module, and the helper's module-level imports."""
    attrs = {}  # local name -> attributes taken from it
    for n in ast.walk(scope):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            attrs.setdefault(n.value.id, set()).add(n.attr)
    used = {n.id for n in ast.walk(scope) if isinstance(n, ast.Name)}
    out = set()
    for n in module.body:
        if isinstance(n, ast.Import):
            wanted = [
                (a.name.split(".")[0], a.asname or a.name.split(".")[0], attrs.get(a.asname or a.name.split(".")[0]))
                for a in n.names
            ]
        elif isinstance(n, ast.ImportFrom) and not n.level:
            wanted = [
                ((n.module or "").split(".")[0], a.asname or a.name, {a.name})
                for a in n.names
                if (a.asname or a.name) in used
            ]
        else:
            continue
        for root, local, taken in wanted:
            if root in LOCAL and local in used:
                tree = _first_party(root)
                if tree is not None:
                    pick = [
                        d
                        for d in tree.body
                        if isinstance(d, (ast.ClassDef, ast.FunctionDef)) and d.name in (taken or ())
                    ]
                    for d in pick:
                        out |= _names(d)
                        for t in _same_module(tree, d):
                            out |= _names(t)
                    out |= {x for m in tree.body if isinstance(m, (ast.Import, ast.ImportFrom)) for x in _names(m)}
    return out


def _same_module(module, scope):
    """The classes and functions of the same module that `scope` uses by name, and those they use, as trees."""
    defs = {n.name: n for n in module.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    done, todo = set(), [scope]
    while todo:
        for n in ast.walk(todo.pop()):
            if isinstance(n, ast.Name) and n.id in defs and n.id not in done:
                done.add(n.id)
                todo.append(defs[n.id])
    return [defs[k] for k in done]


def imported(cls):
    """Third-party top-level modules a class needs (see the comment above)."""
    found, seen = set(), set()
    for c in cls.__mro__:
        if c is object:
            continue
        try:  # only a class without Python source (built in, or made at run time) is skipped: an error in the scan itself fails the test
            scope = ast.parse(textwrap.dedent(inspect.getsource(c)))
            module = ast.parse(inspect.getsource(sys.modules[c.__module__]))
        except (OSError, TypeError, KeyError):
            continue
        for t in [scope, *_same_module(module, scope)]:
            found |= _names(t)
        found |= _used_helpers(module, scope, seen)
    return {m for m in found if m not in STDLIB and m not in LOCAL}


def missing(lane):
    cfg = adapter_ci.LANES[lane]
    script = (HERE / cfg["dir"] / "run_ab.sh").read_text(encoding="utf-8")
    have = declared(script)
    backends = small_pass.driver_backends(lane).split(",")
    engines = adapter_ci.registry(lane)
    need = {m for b in backends if b in engines for m in imported(engines[b])}
    return {m for m in need if DIST.get(m, m).replace("_", "-").lower() not in have}


@pytest.mark.parametrize("lane", lane_ids())
def test_run_ab_declares_the_clients_of_its_default_engines(lane):
    assert not missing(lane), f"{lane}: run_ab.sh cli() lacks --with for {sorted(missing(lane))}"


# wheels that share one import name, so one environment holds one of them (`run_ab.sh` names which through a variable and runs the other row set in a pass of its own)
EXCLUSIVE = {"arcadedb", "arcadedb-jvm"}


def d_name(d):
    return re.split(r"[=<>\[]", d)[0].lower().replace("_", "-")


def missing_extra(lane):
    """The `EXTRA_DEPS` packages (an in-process engine's own wheel, such as `arcadedb-jvm`) of the lane's default engines that the `cli()` line does not declare: the load and qualify phases
    open these engines in that environment, and an import made inside a method (`import _arcadedb_import`) is out of reach of the source scan above."""
    script = (HERE / adapter_ci.LANES[lane]["dir"] / "run_ab.sh").read_text(encoding="utf-8")
    have = declared(script)
    backends = small_pass.driver_backends(lane).split(",")
    engines = adapter_ci.registry(lane)
    return {
        d
        for b in backends
        if b in engines
        for d in getattr(engines[b], "EXTRA_DEPS", [])
        if re.split(r"[=<>\[]", d)[0].lower().replace("_", "-") not in have
        and not (
            d_name(d) in EXCLUSIVE and have & EXCLUSIVE
        )  # one wheel of the group is in the line: the other runs in a pass of its own
    }


@pytest.mark.parametrize("lane", lane_ids())
def test_run_ab_declares_the_extra_deps_of_its_default_engines(lane):
    assert not missing_extra(lane), f"{lane}: run_ab.sh cli() lacks --with for {sorted(missing_extra(lane))}"


@pytest.mark.parametrize("lane", lane_ids())
def test_run_ab_default_engines_are_the_roster(lane):
    """One place holds the engines of a lane (small_pass.ROSTER); the default `BACKENDS=` of the lane's `run_ab.sh` is that list, in the roster's order."""
    script = (HERE / adapter_ci.LANES[lane]["dir"] / "run_ab.sh").read_text(encoding="utf-8")
    default = re.search(r"^BACKENDS=\$\{\w+:-([^}]+)\}", script, re.M).group(1)
    assert default == small_pass.driver_backends(lane), f"{lane}: the default list differs from the roster"
