"""ArcadeDB server arms of the lane classes follow PROTOCOL section 7: no -Xms (only -Xmx from the cell's budget) and the image's collector default cleared,
so the served and the embedded arm run one JVM configuration (review #520). Read from the parsed source, so it needs no Docker.
Each file is parsed whole: an implicitly concatenated JAVA_OPTS string is one node however many lines it spans, and the collector
variable is checked as the exact `ARCADEDB_OPTS_GC=` argument (or the `"ARCADEDB_OPTS_GC": ""` env entry), value included."""

import ast
import pathlib

HERE = pathlib.Path(__file__).parent
FILES = [
    "arcadedb_server.py",
    "graph_lanes/graph_engine_arcadedb.py",
    "time_series_lane/time_series_engines.py",
    "key_value_lane/key_value_engines.py",
    "lifecycle_lane/lifecycle_engines.py",
]


def _text(node):
    """Literal text of a str Constant or f-string (each placeholder shown as {}), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def _strings(tree):
    """(node, text) of every whole string literal; the pieces inside an f-string are not separate strings."""
    parts = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
    return [(n, t) for n in ast.walk(tree) if id(n) not in parts and (t := _text(n)) is not None]


def test_no_initial_heap_on_the_arcadedb_server_options():
    for f in FILES:
        strings = _strings(ast.parse((HERE / f).read_text()))
        opts = [t for _, t in strings if "rootPassword" in t]
        assert opts, f"{f}: no ArcadeDB server JAVA_OPTS found"
        for t in opts:
            assert t.startswith("-Xmx") and "-Xms" not in t, f"{f}: server options {t!r}"
        assert not [t for _, t in strings if "-Xms" in t], f"{f} sets -Xms on an ArcadeDB server"


def test_the_image_collector_default_is_cleared():
    for f in ("table_lanes/arcadedb_process.py",):  # the one launch of the single-client lanes' servers
        tree = ast.parse((HERE / f).read_text())
        dicts = [n for n in ast.walk(tree) if isinstance(n, ast.Dict)]
        keys = {id(k) for d in dicts for k in d.keys}
        args = [t for n, t in _strings(tree) if id(n) not in keys and t.startswith("ARCADEDB_OPTS_GC")]
        envs = [v for d in dicts for k, v in zip(d.keys, d.values) if _text(k) == "ARCADEDB_OPTS_GC"]
        # the four ArcadeDB versions share one definition of the JVM image's flags (`arcadedb_build.env_args`); a file either sets the variable itself or takes it from there
        shared = any(
            isinstance(n, ast.Attribute) and n.attr == "env_args" or isinstance(n, ast.Name) and n.id == "env_args"
            for n in ast.walk(tree)
        )
        assert args or envs or shared, f"{f}: ARCADEDB_OPTS_GC is not set"
        assert all(a == "ARCADEDB_OPTS_GC=" for a in args), f"{f}: collector argument {args}"
        assert all(_text(v) == "" for v in envs), f"{f}: collector env value"


def test_the_shared_definition_clears_the_collector_on_the_jvm_image():
    """The one place the shared flags come from: the JVM image gets the empty collector option and the same JAVA_OPTS, the native image (no JAVA_OPTS) none of them."""
    import arcadedb_build as ab

    opts = ab.with_limits("-Xmx512m")
    assert ab.env_args("jvm", "-Xmx512m") == ["-e", f"JAVA_OPTS={opts}", "-e", "ARCADEDB_OPTS_GC="]
    assert ab.env_args("native", "-Xmx512m") == []
    tree = ast.parse((HERE / "arcadedb_build.py").read_text())
    assert "ARCADEDB_OPTS_GC=" in [t for _, t in _strings(tree)]
