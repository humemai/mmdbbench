"""Shared helpers of the paper-ingest probes (UNTIMED, orientation only). Loaded BY PATH from probe_*.py: `python -I` does not put the script folder on sys.path.

Output contract (one fact per line, grep-able, read by run.sh):
  ENV     wheel/backend/version/python/numpy/isolate args
  PATH    which internal branch a load took (per probe, shape, variant)
  RESULT  untimed wall per row/vertex, GC collections inside the load
  BYTES   text/matrix sizes (vertices probe only)
  CHECK   <name> ok=1|0 (a correctness check; a missing or failed CHECK makes the probe exit 1)
  DONE    final line with the counts
"""
import gc
import os
import platform
import shutil
import tempfile
import time


class Run:
    def __init__(self, probe):
        self.probe = probe
        self.expected = []
        self.seen = {}
        self.base = tempfile.mkdtemp(prefix=f"{probe}-", dir=os.environ.get("TMPDIR") or None)
        self.gc_n = 0
        self.gc_s = 0.0
        self._gc_t = 0.0
        gc.callbacks.append(self._gc_cb)

    def _gc_cb(self, phase, info):
        if phase == "start":
            self._gc_t = time.perf_counter()
        else:
            self.gc_n += 1
            self.gc_s += time.perf_counter() - self._gc_t

    def gc_reset(self):
        self.gc_n, self.gc_s = 0, 0.0

    def env_line(self, arcadedb):
        import importlib.metadata as md
        import numpy as np

        dist, ver = "?", "?"
        for d in ("arcadedb", "arcadedb-jvm"):
            try:
                ver, dist = md.version(d), d
                break
            except md.PackageNotFoundError:
                continue
        print(
            f"ENV probe={self.probe} backend={arcadedb.__backend__} dist={dist} version={ver} "
            f"python={platform.python_version()} numpy={np.__version__} "
            f"isolate_args={os.environ.get('ARCADEDB_NATIVE_ISOLATE_ARGS', '')!r} "
            f"jvm_args={os.environ.get('ARCADEDB_JVM_ARGS', '')!r} cpus={sorted(os.sched_getaffinity(0))}",
            flush=True,
        )

    def expect(self, *names):
        self.expected.extend(names)

    def check(self, name, ok, detail=""):
        self.seen[name] = bool(ok)
        print(f"CHECK {name} ok={1 if ok else 0} {detail}".rstrip(), flush=True)

    def new_db(self, arcadedb, tag):
        d = tempfile.mkdtemp(prefix=f"{tag}-", dir=self.base)
        return arcadedb.create_database(os.path.join(d, "db")), d

    def drop(self, db, d):
        try:
            db.close()
        finally:
            if d.startswith(self.base + os.sep):  # only a folder this run made
                shutil.rmtree(d, ignore_errors=True)

    def finish(self):
        gc.callbacks.remove(self._gc_cb)
        missing = [n for n in self.expected if n not in self.seen]
        failed = [n for n, ok in self.seen.items() if not ok and n in self.expected]
        shutil.rmtree(self.base, ignore_errors=True)
        print(
            f"DONE probe={self.probe} expected={len(self.expected)} checks={len(self.seen)} "
            f"failed={len(failed)} missing={len(missing)}"
            + (f" FAILED={failed}" if failed else "")
            + (f" MISSING={missing}" if missing else ""),
            flush=True,
        )
        return 0 if self.expected and not missing and not failed else 1


def now():
    return time.perf_counter()
