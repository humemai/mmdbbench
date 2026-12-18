"""The SQLite arms and HumemDB run the same SQLite (humemai/mmdbbench#796): fails when the two versions differ, and when the build differs in an unlisted way."""

import os
import sys


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import humemdb_pin  # noqa: E402
import sqlite_pin  # noqa: E402


def test_both_libraries_are_the_pinned_sqlite_version():
    s, h, p = sqlite_pin.versions()
    assert h == sqlite_pin.VERSION, (
        f"humemdb {humemdb_pin.VERSION} carries SQLite {h}; sqlite_pin.VERSION says {sqlite_pin.VERSION}"
    )
    assert s == h, (
        f"sqlean.py {p} is built on SQLite {s}, humemdb on {h}: the SQLite rows would not measure HumemDB's overhead"
    )
    assert p == sqlite_pin.PACKAGE_VERSION


def test_installed_humemdb_is_the_pinned_release():
    import importlib.metadata as md

    assert md.version("humemdb") == humemdb_pin.VERSION


def test_compile_options_differ_only_as_listed():
    a, b = sqlite_pin.compile_options()
    ka, kb = {sqlite_pin.option_key(x) for x in a}, {sqlite_pin.option_key(x) for x in b}
    sqlean_only = {k for k in ka - kb} | {
        k
        for k in ka & kb
        if set(x for x in a if sqlite_pin.option_key(x) == k) != set(x for x in b if sqlite_pin.option_key(x) == k)
    }
    humemdb_only = kb - ka
    d = sqlite_pin.COMPILE_OPTION_DIFFERENCES
    assert sqlean_only == set(d["sqlean_only"]), sorted(sqlean_only ^ set(d["sqlean_only"]))
    assert humemdb_only == set(d["humemdb_only"]), sorted(humemdb_only ^ set(d["humemdb_only"]))


def test_requirement_is_a_plain_pin():
    assert sqlite_pin.REQUIREMENT == f"sqlean.py=={sqlite_pin.VERSION}.0"
    assert sqlite_pin.VERSION not in ("3.46.1",)


def test_arms_import_the_pinned_module():
    """No SQLite arm of a lane imports the stock `sqlite3` any more: every `import sqlite3` of an engine file is `import sqlean as sqlite3` (dropped arms excepted)."""
    import re

    here = os.path.dirname(os.path.abspath(__file__))
    stock = [
        "l3d_dense.py",
        "durability_audit",
        "l5_lifecycle_embedded.py",
        os.path.join("vector_lane", "engines.py"),
        "audit_cell_cores.py",
    ]  # sqlite-vec, Chroma, the durability audit and the cell-core audit keep the stock module on purpose
    bad = []
    for root, _, files in os.walk(here):
        if any(x in root for x in ("results", "evidence", "fixtures", "pilot164")):
            continue
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), here)
            if not f.endswith(".py") or f.startswith("test_") or any(rel.startswith(x) for x in stock):
                continue
            for n, line in enumerate(open(os.path.join(root, f), encoding="utf-8"), 1):
                if re.match(r"\s*import sqlite3\s*$", line):
                    bad.append(f"{rel}:{n}")
    assert not bad, bad
