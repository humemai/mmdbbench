"""P-07 bindings repro: rows returned vs expected for the list-as-parameter shapes, on whichever wheel imports.

JVM:    PYTHONPATH=<overlay> uv run --no-project --python 3.12 --with <wheel> python bindings_repro.py
native: ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=<libarcadedb.so> PYTHONPATH=<bindings/python/src> uv run ... python bindings_repro.py
"""
import tempfile

import arcadedb_embedded as arcadedb


def rows(label, expected, fn):
    try:
        got = len(fn().to_list())
        print(f"{label:62s} expected {expected}, returned {got}{'' if got == expected else '   <-- WRONG, no error'}")
    except Exception as e:
        print(f"{label:62s} expected {expected}, raised {type(e).__name__}: {str(e)[:70]}")


with tempfile.TemporaryDirectory() as tmp:
    with arcadedb.create_database(tmp + "/db") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        with db.transaction():
            for k in range(4):
                db.command("sql", "INSERT INTO T SET k = ?", k)
        a, b = [r.get_rid() for r in db.query("sql", "SELECT FROM T ORDER BY k")][:2]
        rows("@rid IN ?      [rid_a, rid_b]        (the P-07 shape)", 2, lambda: db.query("sql", "SELECT FROM T WHERE @rid IN ?", [a, b]))
        rows("@rid IN ?      (rid_a, rid_b) tuple", 2, lambda: db.query("sql", "SELECT FROM T WHERE @rid IN ?", (a, b)))
        rows("@rid IN ?      rid_a, rid_b  (two arguments)", 2, lambda: db.query("sql", "SELECT FROM T WHERE @rid IN ?", a, b))
        rows("k IN ?         [0, 1]", 2, lambda: db.query("sql", "SELECT FROM T WHERE k IN ?", [0, 1]))
        rows("k IN ?         [0, 1, 2]", 3, lambda: db.query("sql", "SELECT FROM T WHERE k IN ?", [0, 1, 2]))
        rows("k IN ?         [[0, 1]]   (wrapped: one list parameter)", 2, lambda: db.query("sql", "SELECT FROM T WHERE k IN ?", [[0, 1]]))
        rows("@rid IN ?      [[rid_a, rid_b]]", 2, lambda: db.query("sql", "SELECT FROM T WHERE @rid IN ?", [[a, b]]))
        rows("k IN :ids      {'ids': [0, 1]}  (the workaround)", 2, lambda: db.query("sql", "SELECT FROM T WHERE k IN :ids", {"ids": [0, 1]}))
        rows("k = ? OR k = ? [0, 3]               (two ?, two values: valid)", 2, lambda: db.query("sql", "SELECT FROM T WHERE k = ? OR k = ?", [0, 3]))
        with db.transaction():
            n = db.command("sql", "UPDATE T SET hit = true WHERE k = ?", [0, 1]).to_list()
        print(f"{'UPDATE ... WHERE k = ?  [0, 1] (two rows meant? one ?)':62s} updated {n}")
