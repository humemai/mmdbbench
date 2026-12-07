import os, tempfile, gzip
import arcadedb_embedded as adb, jpype
d = tempfile.mkdtemp(prefix="p6_", dir=os.environ["AUD"])
db = adb.create_database(os.path.join(d,"db"))
for lang, body in [("js","return a+b;"),("sql","select :a + :b")]:
    try:
        db.command("sql", f'DEFINE FUNCTION m.add_{lang} "{body}" PARAMETERS [a,b] LANGUAGE {lang}')
        print("FUNC", lang, db.query("sql", f"select m.add_{lang}(1,2) as r").to_list()[0].get("r"))
    except BaseException as e: print("FUNC", lang, "FAIL", str(e)[:250])
# jar-dependent paths
for name, cls in [("snappy","org.xerial.snappy.Snappy"),("jackson","com.fasterxml.jackson.databind.ObjectMapper"),("math3","org.apache.commons.math3.stat.StatUtils"),("lz4","net.jpountz.lz4.LZ4Factory"),("jline","org.jline.terminal.Terminal")]:
    try: jpype.JClass(cls); print("CLASS", name, "present")
    except BaseException as e: print("CLASS", name, "MISSING")
try:
    T = jpype.JClass("io.github.jbellis.jvector.graph.ScoreTracker$TwoPhaseTracker")
    t = T(0.0)
    for i in range(500): t.track(float(i))
    print("TWOPHASE shouldStop", t.shouldStop())
except BaseException as e: print("TWOPHASE FAIL", type(e).__name__, str(e)[:200])
db.close()
