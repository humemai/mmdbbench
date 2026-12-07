"""prof_import.py --dir D --wheel native|jvm --export FILE --size N [--jfr OUT.jfr]: one IMPORT DATABASE in one fresh process.

The call is the eig study's (cell.py ph_import: decompress control, new database, IMPORT DATABASE, close). Added: user and system CPU time of
the call, and for the JVM wheel the wheel's own jars on a full JDK (the bundled runtime has no jdk.jfr), the collectors' time over the call,
and an optional JFR recording ("profile" settings) around the call. Native collector lines come from -XX:+PrintGC in
ARCADEDB_NATIVE_ISOLATE_ARGS and go to this process's stdout. Prints one line "RESULT_JSON {...}"."""
import argparse
import gzip
import json
import os
import resource
import sys
import time
import traceback
from pathlib import Path

import cell
import common as c

T = time.perf_counter


def use_external_jdk():
    """As in export-profile-20261112/prof.py: run the wheel's jars and flags on the JDK of JAVA_HOME and switch its AOT cache off."""
    import arcadedb.jvm as jv
    lib = Path(os.environ["JAVA_HOME"]) / "lib" / "server" / "libjvm.so"
    if not lib.exists():
        raise FileNotFoundError(str(lib))
    if not hasattr(jv, "get_bundled_jre_lib_path") or not hasattr(jv, "_aot_flags"):
        raise RuntimeError("the wheel's JVM start code is not the expected one")
    jv.get_bundled_jre_lib_path = lambda: str(lib)
    jv._aot_flags = lambda *a, **k: []


def gc_beans():
    import jpype
    beans = jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans()
    return {str(b.getName()): (int(b.getCollectionCount()), int(b.getCollectionTime())) for b in beans}


def run(args, a):
    # control: decompress the export file in Python, before the database exists (no engine call is involved)
    t0 = T()
    plain = 0
    with gzip.open(args.export, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            plain += len(chunk)
    gunzip_s = T() - t0
    os.chdir(args.dir)
    db = cell.open_db(a, os.path.join(args.dir, "imp"), args, create=True)
    ident = cell.identity(db, args)
    rec = None
    extra = {}
    if args.wheel == "jvm":
        import jpype
        extra["java_home"] = str(jpype.JClass("java.lang.System").getProperty("java.home"))
        if args.jfr:
            Recording = jpype.JClass("jdk.jfr.Recording")
            Configuration = jpype.JClass("jdk.jfr.Configuration")
            rec = Recording(Configuration.getConfiguration("profile"))
            rec.setName("eig-prof")
            rec.start()
        g0 = gc_beans()
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    with cell.Timed() as t:
        row = db.command("sql", "IMPORT DATABASE file://%s" % os.path.abspath(args.export)).one().to_dict()
    r1 = resource.getrusage(resource.RUSAGE_SELF)
    if args.wheel == "jvm":
        g1 = gc_beans()
        extra["gc"] = {k: {"count": g1[k][0] - g0.get(k, (0, 0))[0], "ms": g1[k][1] - g0.get(k, (0, 0))[1]} for k in g1}
        if rec is not None:
            import jpype
            rec.stop()
            rec.dump(jpype.JClass("java.nio.file.Path").of(str(args.jfr)))
            rec.close()
            extra["jfr"] = str(args.jfr)
    db.close()
    return dict(t.res, identity=ident, stats=row, gunzip_s=gunzip_s, plain_bytes=plain, db_bytes=c.du(os.path.join(args.dir, "imp")),
                utime_s=r1.ru_utime - r0.ru_utime, stime_s=r1.ru_stime - r0.ru_stime, minflt=r1.ru_minflt - r0.ru_minflt,
                majflt=r1.ru_majflt - r0.ru_majflt, nvcsw=r1.ru_nvcsw - r0.ru_nvcsw, nivcsw=r1.ru_nivcsw - r0.ru_nivcsw, ok=ident["ok"], **extra)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--wheel", choices=["native", "jvm"], required=True)
    ap.add_argument("--export", required=True)
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--jfr", default="")
    args = ap.parse_args()
    args.dir = os.path.abspath(args.dir)
    args.export = os.path.abspath(args.export)
    if args.jfr:
        args.jfr = os.path.abspath(args.jfr)
    os.makedirs(args.dir, exist_ok=True)
    try:
        if args.wheel == "jvm":
            use_external_jdk()
        import arcadedb
        res = run(args, arcadedb)
    except BaseException as e:  # an engine call that fails is a result: record it and exit 1
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:800]), "trace": traceback.format_exc()[-2000:]}
    sys.stdout.write("\nRESULT_JSON " + json.dumps(res, default=str) + "\n")
    sys.stdout.flush()
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
