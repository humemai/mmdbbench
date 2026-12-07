"""P-07 engine probe: does the ArcadeDB engine silently ignore EXTRA positional parameters?

Calls the Java Database API directly (db.query(language, sql, Object...)) through JPype, with an explicit Object[], so the
bindings' own parameter handling is not in the path. Prints the rows each call returns.

    uv run --no-project --python 3.12 --with <arcadedb_embedded wheel> python engine_probe.py
"""
import sys
import tempfile

import arcadedb_embedded as arcadedb
import jpype



def attempt(label, fn):
    try:
        rows = list(fn())
        print(f"{label}: {len(rows)} row(s)")
    except Exception as e:  # engine errors are the interesting outcome
        print(f"{label}: ERROR {type(e).__name__}: {str(e).splitlines()[0][:110]}")


with tempfile.TemporaryDirectory() as tmp:
    with arcadedb.create_database(tmp + "/db") as db:
        db.command("sql", "CREATE VERTEX TYPE V")
        with db.transaction():
            for k in range(3):
                db.command("sql", "CREATE VERTEX V SET k = ?", k)
        jdb = db.get_java_database()
        ObjArr = jpype.JArray(jpype.JObject)
        ArrayList = jpype.JClass("java.util.ArrayList")
        rids = [str(r.get_rid()) for r in db.query("sql", "SELECT FROM V ORDER BY k")]
        print("rids:", rids)
        a, b = rids[0], rids[1]
        # one RID object per value, as a user holds them
        RID = jpype.JClass("com.arcadedb.database.RID")
        ra, rb = RID(a), RID(b)

        q = lambda sql, *vals: jdb.query("sql", sql, ObjArr(list(vals)))
        print("--- one ?, two positional values")
        attempt("k = ?          with [0, 1]      (expect 1 if extras ignored, error if checked)", lambda: q("SELECT FROM V WHERE k = ?", 0, 1))
        attempt("k = ?          with [1, 0]      (first value wins?)", lambda: q("SELECT FROM V WHERE k = ?", 1, 0))
        attempt("@rid IN ?      with [ra, rb]    (the P-07 shape: 2 expected, 1 if rb dropped)", lambda: q("SELECT FROM V WHERE @rid IN ?", ra, rb))
        print("--- the list as ONE parameter")
        lst = ArrayList()
        lst.add(ra)
        lst.add(rb)
        attempt("@rid IN ?      with [[ra, rb]]  (2 expected)", lambda: q("SELECT FROM V WHERE @rid IN ?", lst))
        print("--- fewer values than ?")
        attempt("k = ? AND k < ? with [1]        (missing value)", lambda: q("SELECT FROM V WHERE k = ? AND k < ?", 1))
        attempt("k = ? OR k = ?  with [1]        (missing value)", lambda: q("SELECT FROM V WHERE k = ? OR k = ?", 1))
        print("--- the same through command()")
        with db.transaction():
            n = list(jdb.command("sql", "UPDATE V SET hit = true WHERE k = ?", ObjArr([0, 1])))
            print("UPDATE ... WHERE k = ? with [0, 1]:", [str(r) for r in n])
