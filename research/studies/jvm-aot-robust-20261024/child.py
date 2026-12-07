"""REMOVE WHEN: the jvm-aot-cache PR (humemai/arcadedb-embedded-python, branch jvm/aot-cache-opt-in) is merged and its matrix is in the PR body.
child.py: ONE fresh process = one run. Starts the JVM through the branch's start_jvm (ARCADEDB_AOT / ARCADEDB_AOT_CACHE / XDG_CACHE_HOME come from the driver's environment), then creates a database,
a type, one insert, one select. Prints INFO lines (JVM input arguments), RESULT start_jvm_ms, and `CHECK ok` only when the select returned the row. Test hooks (env, for probes 4 and 6 only):
PROBE_FAKE_VERSION=<str> sets arcadedb_embedded.__version__; PROBE_FAKE_JRE_MAJOR=<n|none> patches aot.jre_identity; PROBE_BAD_AOT_FLAG=1 makes aot.jvm_flags_for return a flag the JVM rejects."""
import os, shutil, sys, tempfile, time
import arcadedb_embedded as adb
import arcadedb_embedded.aot as aot
if os.environ.get("PROBE_FAKE_VERSION"): adb.__version__ = os.environ["PROBE_FAKE_VERSION"]
fj = os.environ.get("PROBE_FAKE_JRE_MAJOR")
if fj: aot.jre_identity = lambda d, _f=fj: None if _f == "none" else (int(_f), "fake+0")
if os.environ.get("PROBE_BAD_AOT_FLAG") == "1": aot.jvm_flags_for = lambda *a, **k: ["-XX:AOTMode=bogus"]
from arcadedb_embedded.jvm import start_jvm
t = time.perf_counter(); start_jvm(); ms = (time.perf_counter() - t) * 1000
import jpype
args = [str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments()]
print("INFO aot_args " + " ".join(a for a in args if "AOT" in a), flush=True)
d = tempfile.mkdtemp(dir=os.environ.get("PROBE_WORK"))
try:
    with adb.create_database(os.path.join(d, "db")) as db:
        db.command("sql", "create document type T")
        with db.transaction(): db.command("sql", "insert into T set a=1")
        assert len(list(db.query("sql", "select from T"))) == 1
    print("CHECK ok", flush=True); print(f"RESULT start_jvm_ms {ms:.3f}", flush=True)
finally:
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
# normal interpreter exit: the JVM writes a training cache only on a clean exit
