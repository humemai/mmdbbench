#!/usr/bin/env bash
# REMOVE WHEN: the export-import-r3-20261112 study is folded into DECISIONS / OPEN-ITEMS or dropped.
# usage: smoke.sh   The 1,000-vertex smoke of both wheels, all six cells (the queue runs this; the marker eixr3-smoke-1k.done gates the 10,000 and 100,000 lines).
# It is the vacuity gate: score.py must return PASS or FAIL (a FAIL is a finding about the engine and is allowed through), never INVALID (a reader that does not
# see the declared schema, a negative control that is not caught, a harness error) or INCOMPLETE. Besides that, the JVM source digests are checked here too for
# a non-empty description (the defect of the eix study). Output dirs out-smoke-native and out-smoke-jvm are cleared first. Exit 0 only when both checks pass.
set -u
H=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$H/logs"
bad=0
for w in native jvm; do
  O=$H/out-smoke-$w; case $O in "$H"/out-smoke-*) rm -rf "$O" ;; *) exit 2 ;; esac
  if [ $w = jvm ]; then HEAP=1g bash "$H/run_all.sh" jvm 1000 "$O" > "$H/logs/smoke-$w.out" 2>&1; else bash "$H/run_all.sh" native 1000 "$O" > "$H/logs/smoke-$w.out" 2>&1; fi
  echo "smoke $w run_all rc=$?"
done
uv run --no-project --python 3.12 python -I "$H/score.py" "$H/out-smoke-native" "$H/out-smoke-jvm" > "$H/out-smoke-score.txt" 2>&1; rc=$?
tail -n 1 "$H/out-smoke-score.txt"; echo "smoke score rc=$rc"
[ $rc = 0 ] || bad=1
uv run --no-project --python 3.12 python -I - "$H/out-smoke-jvm" <<'PY' || bad=1
import glob, json, sys
fs = sorted(glob.glob(sys.argv[1] + "/digests/*-src.json"))
assert fs, "no source digests"
for f in fs:
    best = 0
    for name in ("nested", "flat"):
        d = json.load(open(f))["schema"].get(name)
        if isinstance(d, dict) and "__error__" not in d:
            best = max(best, min(sum(len(t["props"]) for t in d.values()), sum(len(t["indexes"]) for t in d.values())))
    assert best > 0, "EMPTY schema description under every reader in %s" % f
print("jvm source digests non-empty:", len(fs), "cells")
PY
exit $bad
