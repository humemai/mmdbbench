"""The arms (cells) of the Python API fitness study: what is installed, which documentation, how the store is described to the model.

A cell is one library in one build. Seven cells: sqlite3, duckdb, ladybug (baselines) and arcadedb, arcadedb-jvm each as `-before` (the CI wheels of
`main` of 2026-11-24, strict transaction default) and `-after` (the wheels of a named commit that carries the open pull requests). The `-after`
wheels are a parameter: pyapi_wheels.json, written by `pyapi_run.py wheels`.
"""
import json
import os

import pyapi_ops as O

HERE = os.path.dirname(os.path.abspath(__file__))
WORK_ROOT = os.path.expanduser("~/build-scratch/pyapi-fitness")
PYTHON = "3.12"  # uv picks the newest installed 3.12 patch release; the exact one is recorded in pyapi_env.json
BASELINE_CELLS = ["sqlite3", "duckdb", "ladybug", "arcadedb-before", "arcadedb-jvm-before"]
AFTER_CELLS = ["arcadedb-after", "arcadedb-jvm-after"]
ALL_CELLS = BASELINE_CELLS + AFTER_CELLS
WAVES = {"base": BASELINE_CELLS, "after": AFTER_CELLS}
JPYPE = "jpype1==1.7.1"  # latest release of 2026-11-25; the only dependency of the arcadedb-jvm wheel is jpype1>=1.5.0

SPEC = {
    "sqlite3": {"lib": "sqlite3", "kind": "sqlite3", "family": "rel", "store": "memory.db", "doc": "sqlite3", "pins": [], "label": "sqlite3 from the Python standard library"},
    "duckdb": {"lib": "duckdb", "kind": "duckdb", "family": "rel", "store": "memory.duckdb", "doc": "duckdb", "pins": ["duckdb==2.0.1"], "label": "DuckDB 2.0.1 (`import duckdb`)"},
    "ladybug": {"lib": "ladybug", "kind": "ladybug", "family": "lbug", "store": "memory.lbug", "doc": "ladybug", "pins": ["ladybug==0.22.3"], "label": "LadybugDB 0.22.3 (`import ladybug`)"},
    "arcadedb-before": {"lib": "arcadedb", "kind": "arcadedb", "family": "adb", "store": "memory", "doc": "arcadedb-before", "wheel": ("before", "native"), "pins": [],
                        "label": "the `arcadedb` package (native build, `import arcadedb`)"},
    "arcadedb-jvm-before": {"lib": "arcadedb-jvm", "kind": "arcadedb", "family": "adb", "store": "memory", "doc": "arcadedb-before", "wheel": ("before", "jvm"), "pins": [JPYPE],
                            "label": "the `arcadedb-jvm` package (JVM build, `import arcadedb`)"},
    "arcadedb-after": {"lib": "arcadedb", "kind": "arcadedb", "family": "adb", "store": "memory", "doc": "arcadedb-after", "wheel": ("after", "native"), "pins": [],
                       "label": "the `arcadedb` package (native build, `import arcadedb`)"},
    "arcadedb-jvm-after": {"lib": "arcadedb-jvm", "kind": "arcadedb", "family": "adb", "store": "memory", "doc": "arcadedb-after", "wheel": ("after", "jvm"), "pins": [JPYPE],
                           "label": "the `arcadedb-jvm` package (JVM build, `import arcadedb`)"},
}


STAND_IN = bool(os.environ.get("PYAPI_AFTER_STAND_IN"))  # dry run only: the `-after` cells run on the `-before` wheels, store templates and environments


def wheels():
    p = os.path.join(HERE, "pyapi_wheels.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    if STAND_IN and "before" in d:
        d["after"] = d["before"]
    return d


def cell_spec(cell):
    s = dict(SPEC[cell])
    if "wheel" in s:
        which, pk = s["wheel"]
        w = wheels().get(which, {}).get(pk)
        s["wheel_record"] = w
        s["wheel_path"] = w["path"] if w else None
    return s


def available(cell):
    s = SPEC[cell]
    if "wheel" not in s:
        return True
    return wheels().get(s["wheel"][0], {}).get(s["wheel"][1]) is not None


def with_args(cell):
    """The `uv run` arguments that install the cell's library: the exact pins, or the fixed wheel file."""
    s = cell_spec(cell)
    out = []
    if s.get("wheel_path"):
        out += ["--with", s["wheel_path"]]
    for p in s["pins"]:
        out += ["--with", p]
    return out


def uv_prefix(cell):
    return ["uv", "run", "--no-project", "--python", PYTHON] + with_args(cell)


# ------------------------------------------------------------------------------------------------ what the model is told about the store
def cols_text(t, family):
    ty = {"rel": {"int": "INTEGER", "str": "TEXT"}, "lbug": {"int": "INT64", "str": "STRING"}, "adb": {"int": "INTEGER", "str": "STRING"}}[family]
    out = []
    for c, k in O.VERTS[t]:
        out.append(f"{c} {'LONG' if (family == 'adb' and c == 'id') else ty[k]}")
    return ", ".join(out)


def catalog(cell):
    s = SPEC[cell]
    fam, store = s["family"], s["store"]
    note = ("Ids are integers, unique within their table. `created`, `valid_from` and `valid_to` are text in the form YYYY-MM-DD "
            "(`valid_to` is null while a fact is still valid).")
    if fam == "rel":
        what = "an SQLite database file" if cell == "sqlite3" else "a DuckDB database file"
        lines = [f"The store is {what}, `{store}`, in the current directory. Its tables:"]
        lines += [f"  {t}({cols_text(t, fam)})" for t in O.VERTS]
        lines.append("Link tables, one row per link, each with the columns source_id and target_id (both INTEGER):")
        lines += [f"  {e}: source_id is a {s_} id, target_id is a {d_} id" for e, (s_, d_) in O.EDGES.items()]
        lines[-1] += " (source_id is the newer fact, target_id the older fact it replaces)"
    elif fam == "lbug":
        lines = [f"The store is a LadybugDB database, `{store}`, in the current directory. Node tables (id is the primary key):"]
        lines += [f"  {t}({cols_text(t, fam)})" for t in O.VERTS]
        lines.append("Relationship tables:")
        lines += [f"  {e}: from a {s_} node to a {d_} node" for e, (s_, d_) in O.EDGES.items()]
        lines[-1] += " (from the newer fact to the older fact it replaces)"
    else:
        lines = [f"The store is an ArcadeDB database, the directory `{store}`, in the current directory. Vertex types (each has a unique index on id):"]
        lines += [f"  {t}({cols_text(t, fam)})" for t in O.VERTS]
        lines.append("Edge types:")
        lines += [f"  {e}: from a {s_} vertex to a {d_} vertex" for e, (s_, d_) in O.EDGES.items()]
        lines[-1] += " (from the newer fact to the older fact it replaces)"
    lines.append(note)
    return "\n".join(lines)


def fills(cell):
    """The arm's words for the placeholders of the setup tasks."""
    s = SPEC[cell]
    fam, store = s["family"], s["store"]
    where = f"`{store}` (a directory)" if fam == "adb" else f"`{store}`"
    if fam == "rel":
        topic = "a table Topic with the columns id (INTEGER, unique) and name (text)"
        schema = ("create the tables Person(id, name, role) and Memory(id, content, kind, importance, created), and a link table MENTIONS(source_id, target_id) "
                  "whose source_id is a Memory id and whose target_id is a Person id. id and importance are integers, source_id and target_id are integers, "
                  "everything else is text. The id of Person and the id of Memory are unique.")
    elif fam == "lbug":
        topic = "a node table Topic with the columns id (INT64, the primary key) and name (STRING)"
        schema = ("create the node tables Person(id, name, role) and Memory(id, content, kind, importance, created), and a relationship table MENTIONS from Memory "
                  "to Person. id and importance are integers (INT64), everything else is STRING. The id of Person and the id of Memory are unique (the primary key).")
    else:
        topic = "a vertex type Topic with the properties id (integer, unique) and name (string)"
        schema = ("create the vertex types Person(id, name, role) and Memory(id, content, kind, importance, created), and an edge type MENTIONS that links a Memory "
                  "vertex to a Person vertex. id and importance are integers, everything else is a string. The id of Person and the id of Memory are unique.")
    return {"STORE": where, "KIND_TOPIC": topic, "SCHEMA_SPEC": schema}


def task_text(cell, task):
    t = task["text"]
    for k, v in fills(cell).items():
        t = t.replace("{" + k + "}", v)
    return t
