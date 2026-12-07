"""jvm_smoke.py WANT_ENGINE WHEEL_VER: run inside `uv run --no-project --with <arcadedb-jvm wheel> python -I`. Starts the JVM, reports the engine build, runs one SQL and one openCypher query."""
import os
import sys
import tempfile

import arcadedb

want_engine, want_ver = sys.argv[1:3]
print("package", arcadedb.__version__, "backend", arcadedb.__backend__)
assert arcadedb.__backend__ == "jvm", arcadedb.__backend__
assert arcadedb.__version__ == want_ver, arcadedb.__version__
with tempfile.TemporaryDirectory() as d:
    with arcadedb.create_database(os.path.join(d, "smoke")) as db:
        assert db.query("sql", "SELECT 1 AS one").first().get("one") == 1
        with db.transaction():
            db.command("sql", "CREATE VERTEX TYPE P")
            db.command("sql", "CREATE VERTEX P SET name = 'Ada'")
        assert db.query("opencypher", "MATCH (n:P) RETURN n.name AS name").to_list()[0]["name"] == "Ada"
    import jpype

    constants = jpype.JClass("com.arcadedb.Constants")
    build = str(constants.getBuildNumber())
    print("engine", str(constants.getRawVersion()), "build", build)
    assert build == want_engine, build
print("VERIFY python ok: JVM engine build", want_engine[:10])
