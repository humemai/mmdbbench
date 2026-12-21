"""vector_lane: the study wrapper declares every dependency a phase imports (humemai/mmdbbench#265).

The benchmark host has no numpy in its Python and the study folder is no project, so `uv run --no-project` must name every package that the
`vector_lane` package imports at module level. A phase that forgot one (the `plan` phase did, and failed with ModuleNotFoundError before it read
any data) is caught here without data, Docker or a host.
"""

import ast
import re
import shlex
import sys
from pathlib import Path

from vector_lane import __main__ as vmain
from vector_lane import engines

PKG = Path(__file__).resolve().parent / "vector_lane"
SCRIPT = PKG / "study" / "run_ab.sh"
STDLIB = set(sys.stdlib_module_names)
# Modules of the experiments folder itself (`bounded_class`): the package puts that folder on sys.path, so they are not packages to name in --with.
LOCAL = {f.stem for f in PKG.parent.glob("*.py")} | {
    f.stem for f in (PKG.parent / "table_lanes").glob("*.py")
}  # and the shared table_core (`limits.py`, #866)


def top_level_third_party():
    """Third-party top-level imports of every module in the package, by importing module."""
    found = {}
    for f in sorted(PKG.glob("*.py")):
        for node in ast.parse(f.read_text(encoding="utf-8"), f.name).body:
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module]
                if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module
                else []
            )
            for n in names:
                root = n.split(".")[0]
                if root not in STDLIB and root != "vector_lane" and root not in LOCAL:
                    found.setdefault(root, []).append(f.name)
    return found


def withs(command):
    """The package names after each `--with` in one shell command, version specifiers removed."""
    toks = shlex.split(command.replace("\\\n", " "))
    return {re.split(r"[=<>\[]", toks[i + 1])[0] for i, t in enumerate(toks[:-1]) if t == "--with"}


def script_lines():
    return SCRIPT.read_text(encoding="utf-8").splitlines()


def test_vl_declares_every_module_level_import():
    line = next(x for x in script_lines() if x.startswith("vl()"))
    declared = withs(line)
    missing = {k: v for k, v in top_level_third_party().items() if k not in declared}
    assert not missing, f"vl() in run_ab.sh lacks --with for {missing}"


def test_no_phase_runs_vector_lane_without_dependencies():
    assert "uv run --no-project python -m vector_lane" not in SCRIPT.read_text(encoding="utf-8"), (
        "a phase runs vector_lane with no --with"
    )


def test_smoke_deps_match_arm_deps():
    text = SCRIPT.read_text(encoding="utf-8")
    for arm, deps in (
        (a, vmain.ARM_DEPS[a]) for a in engines.SCHEDULED
    ):  # the arms of the study; the unscheduled ones are run by the adapter smoke
        m = re.search(rf"^\s*{arm}\) deps=\((.*)\) ;;$", text, re.M)
        assert m, f"smoke loop has no deps line for {arm}"
        want = {re.split(r"[=<>\[{]", d)[0] for d in deps}
        assert withs("uv run " + m.group(1)) == want, arm
        assert set(top_level_third_party()) <= want, f"smoke deps of {arm} lack a module-level import"
