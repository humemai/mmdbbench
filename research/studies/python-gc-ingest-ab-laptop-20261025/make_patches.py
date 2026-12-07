#!/usr/bin/env python3
"""REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. make_patches.py [JVM_WHEEL NATIVE_WHEEL]: writes the MINIMAL arm-C patches patch/jvm_core.diff and patch/native_database.diff, read straight from the wheels'
own files (zipfile, no trees needed). Re-pinned 2026-10-29: the first version shipped whole-file overlays of the 2026-10-25 wheels' core.py / database.py, which on a newer wheel would silently revert every later change to those
files (arcadedb-python #82 and after). Now the arm-C tree is the wheel's own file with only this diff applied (prep.sh runs `patch`, and fails when the wheel's file no longer matches), so nothing else of the wheel changes.
The diff: `import gc` before `import itertools`, and insert_many keeps its signature and docstring and becomes a wrapper that pauses the cyclic collector for the call and restores the previous state in finally; the old body moves,
unchanged, into _insert_many_nogc. Marker GCPAUSE-ARM-C."""
import difflib, os, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__))
# 2026-11-03 re-pin: JVM only by default (CI wheel of arcadedb-python main 413f54ffe1); the native diff is written only when a native wheel is given as argv[2]
JVM = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/build-scratch/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl")
NATIVE = sys.argv[2] if len(sys.argv) > 2 else None
WRAP = '''        self._check_not_closed()
        # GCPAUSE-ARM-C (python-gc-ingest-ab-laptop-20261025): the cyclic collector is paused for the duration of the call (the caller's live row list is not
        # re-traversed while this call allocates) and the previous state is restored in finally. Cyclic garbage created during the call is collected after it.
        gc_was_enabled = gc.isenabled()
        gc.disable()
        try:
            return self._insert_many_nogc(type_name, rows, commit_every, parallel)
        finally:
            if gc_was_enabled:
                gc.enable()

    def _insert_many_nogc(self, type_name, rows, commit_every=10_000, parallel=False):
        """insert_many without the collector pause (the body is the unchanged insert_many of the wheel)."""
'''
for whl, src, dst, anchor in ((JVM, "arcadedb/core.py", "jvm_core.diff", "        self._check_not_closed()\n        # Rows are read from the iterable one chunk at a time"),
                              (NATIVE, "arcadedb/_native/database.py", "native_database.diff", "        self._check_not_closed()\n        if parallel:\n            return self._insert_many_parallel(type_name, rows)\n")):
    if whl is None:
        continue
    t = zipfile.ZipFile(whl).read(src).decode()
    i = t.index("    def insert_many("); head, tail = t[:i], t[i:]
    assert tail.count(anchor) >= 1, anchor
    tail = tail.replace(anchor, WRAP + anchor.split("\n", 1)[1], 1)
    assert head.count("\nimport itertools\n") == 1, "import itertools anchor"
    out = head.replace("\nimport itertools\n", "\nimport gc\nimport itertools\n", 1) + tail
    open(os.path.join(H, "patch", dst), "w").write("".join(difflib.unified_diff(t.splitlines(True), out.splitlines(True), "a/" + src, "b/" + src)))
    print("wrote", dst)
