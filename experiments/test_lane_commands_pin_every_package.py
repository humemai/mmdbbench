"""A timed pass cannot change packages in the middle: every package a lane command resolves carries `==version` (humemai/mmdbbench#873).

`uv run --with numpy` resolves the newest numpy at the moment the command starts, so a pass that lasts days can run its first cells on one numpy and its last on another
(the pass of 26.12.1 started on pyarrow 26.0.1 and 27.0.0 came out in the middle). The test reads what the lanes start: the `--with` of every `run_ab.sh` (a shell default
`${VAR:-pkg==1}` counts as the pin), the client packages of the adapter smoke, the packages of every vector arm, the `EXTRA_DEPS` of every engine class of every lane registry,
and the `deps` union that `mixed_pass.py deps` prints. A package named without a version fails here and the message names where.

The versions of the harness libraries are also compared with the ones `build_images.sh` pins for the images, so a lane and an image cannot disagree.
"""

import glob
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adapter_ci as ci  # noqa: E402
import humemdb_pin  # noqa: E402
import mixed_pass  # noqa: E402

WITH = re.compile(r"--with[ =]+(?:'([^']+)'|\"([^\"]+)\"|(\S+))")
SHELL_DEFAULT = re.compile(r"^\$\{[A-Za-z_][A-Za-z0-9_]*:?-([^}]*)\}$")
PINNED = re.compile(r"^[A-Za-z0-9_.-]+(\[[A-Za-z0-9_,-]+\])?==[0-9][0-9A-Za-z.]*$")
BUILD = open(os.path.join(HERE, "build_images.sh"), encoding="utf-8").read()


def unpinned(spec):
    """None when `spec` is `name==version` (a `${VAR:-name==version}` default counts), else the reason."""
    m = SHELL_DEFAULT.match(spec)
    inner = m.group(1) if m else spec
    if m and not inner:
        return "an empty shell default"
    if PINNED.match(inner):
        return None
    if re.match(r"^\$", inner):
        return "a variable with no default"
    return "no `==version`"


def run_ab_specs():
    out = []
    for path in sorted(
        glob.glob(os.path.join(HERE, "*", "run_ab.sh")) + glob.glob(os.path.join(HERE, "*", "*", "run_ab.sh"))
    ):
        rel = os.path.relpath(path, HERE)
        text = open(path, encoding="utf-8").read()
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            for m in WITH.finditer(line):
                spec = next(g for g in m.groups() if g).rstrip(
                    ")"
                )  # `deps=(--with numpy==2.6.0)`: the bracket of the shell array is not the package
                spec = spec.replace("$HUMEMDB_VERSION", humemdb_pin.VERSION)  # the lane scripts source humemdb.env
                var = re.match(r"^[A-Za-z0-9_.-]+==\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?$", spec)
                if var and re.search(rf'^{var.group(1)}="\$\{{[A-Za-z_]+:-[0-9][0-9A-Za-z.]*\}}"', text, re.M):
                    spec = (
                        spec.split("==")[0] + "==0"
                    )  # a version the script itself defaults (`AVER="${{ARCADEDB_VERSION:-26.12.1.post1}}"`)
                out.append((f"{rel}:{n}", spec))
    return out


def lane_specs():
    out = list(run_ab_specs())
    for lane, cfg in ci.LANES.items():
        for d in cfg["deps"] or []:
            out.append((f"adapter_ci.LANES[{lane}]", d))
    for arm, cfg in ci.VECTOR_ARMS.items():
        for d in cfg["deps"]:
            out.append((f"adapter_ci.VECTOR_ARMS[{arm}]", d))
    import vector_lane.__main__ as vl

    for arm, deps in vl.ARM_DEPS.items():
        for d in deps:
            out.append((f"vector_lane.ARM_DEPS[{arm}]", d.format(spec=ci.ARCADEDB_SPEC)))
    for d in mixed_pass.VECTOR_DEPS:
        out.append(("mixed_pass.VECTOR_DEPS", d))
    for lane, cfg in ci.LANES.items():
        if cfg["registry"]:
            for name, cls in ci.registry(lane).items():
                for d in getattr(cls, "EXTRA_DEPS", []) or []:
                    out.append((f"{cfg['registry']}.ENGINES[{name}].EXTRA_DEPS", d))
    return out


def test_the_scan_finds_the_lane_commands():
    where = {w.split(":")[0] for w, _ in lane_specs()}
    assert sum(1 for w in where if w.endswith("run_ab.sh")) >= 8
    assert any(w.startswith("adapter_ci.LANES") for w in where) and any(
        w.startswith("vector_lane.ARM_DEPS") for w in where
    )
    assert any(".EXTRA_DEPS" in w for w in where)


def test_every_package_a_lane_command_resolves_has_a_version():
    bad = [f"{w}: {spec} ({unpinned(spec)})" for w, spec in lane_specs() if unpinned(spec)]
    assert not bad, "a package without a version changes in the middle of a pass:\n" + "\n".join(bad)


def test_the_check_refuses_what_it_should():
    for spec in ("numpy", "pyarrow", "psycopg[binary]", "'x'", "${V}", "${V:-}", "${V:-numpy}"):
        assert unpinned(spec), spec
    for spec in ("numpy==2.6.0", "psycopg[binary]==3.3.11", "${V:-arcadedb==26.12.1.post1}", "sqlean.py==3.55.0"):
        assert unpinned(spec) is None, spec


def test_every_typed_humemdb_version_is_the_pin():
    """The workflows, the run instructions and the usage lines type the version out: each one is the pin's. The lane scripts read it from humemdb.env."""
    root = os.path.dirname(HERE)
    files = glob.glob(os.path.join(root, ".github", "workflows", "*.yml")) + glob.glob(os.path.join(HERE, "*.py"))
    files.append(os.path.join(root, "docs", "reproduce-next.md"))
    files += glob.glob(os.path.join(HERE, "**", "run_ab.sh"), recursive=True)
    bad = []
    for path in files:
        for spec in re.findall(r"humemdb==[0-9][0-9A-Za-z.]*[0-9A-Za-z]", open(path, encoding="utf-8").read()):
            snb = path.endswith("test-experiments.yml") and spec == humemdb_pin.SNB_REQUIREMENT  # its SNB step (#1301)
            if spec != humemdb_pin.REQUIREMENT and not snb:
                bad.append(f"{os.path.relpath(path, root)}: {spec}")
    assert not bad, "\n".join(bad)


def test_the_harness_libraries_are_the_ones_of_the_images():
    seen = {}
    for pkg, ver in re.findall(
        r"\b(numpy|pandas|pyarrow|requests|redis|psycopg|pgvector)(?:\[[a-z]+\])?==([0-9][0-9.]*)", BUILD
    ):
        seen.setdefault(pkg, set()).add(ver)
    assert {"numpy", "pandas", "pyarrow", "requests"} <= set(seen), seen
    split = {k: sorted(v) for k, v in seen.items() if len(v) > 1}
    assert not split, f"build_images.sh pins one package at two versions: {split}"
    pinned = {k: next(iter(v)) for k, v in seen.items()}
    bad = []
    for w, spec in lane_specs():
        m = re.match(r"^(?:\$\{[A-Za-z_]+:?-)?([A-Za-z0-9_.-]+)(?:\[[a-z]+\])?==([0-9][0-9.]*)", spec)
        if m and m.group(1) in pinned and m.group(2) != pinned[m.group(1)]:
            bad.append(f"{w}: {spec}, build_images.sh pins {m.group(1)}=={pinned[m.group(1)]}")
    assert not bad, "\n".join(bad)


def test_the_union_of_a_pass_refuses_a_package_without_a_version():
    with pytest.raises(mixed_pass.sq.QueueError, match="without a version"):
        mixed_pass.union_deps({"graph": ["numpy"], "table": ["numpy==2.6.0"]})
    with pytest.raises(mixed_pass.sq.QueueError, match="without a version"):
        mixed_pass.union_deps({"graph": ["pyarrow"]})
    assert mixed_pass.union_deps({"a": ["numpy==2.6.0"], "b": ["numpy==2.6.0", "duckdb==2.0.1"]}) == [
        "duckdb==2.0.1",
        "numpy==2.6.0",
    ]
