#!/usr/bin/env bash
# Untimed GC-split diagnostic (no speed claims): the native library on the published preview wheel dev1, the full scale workload once per client-thread count,
# with GC logging. Run it inside quiet_build.sh (start_gc_split.sh does). One process per thread count, sequential; out/native-tN.{log,json,rc}, then out/report.md.
# Env: GS_THREADS (default "1 4 8"), GS_HEAP (default 8g), GS_OUT (default ./out), GS_WORK (default ~/build-scratch/gc-split), SP_* (workload size, see scale_probe.py).
# Edit this file only by writing a new file and mv (running bash reads by offset).
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
OUT=${GS_OUT:-$H/out}; mkdir -p "$OUT"
W=${GS_WORK:-$HOME/build-scratch/gc-split}; mkdir -p "$W/db"
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
WHEEL=${GS_WHEEL:-$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl}
WANT=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
HEAP=${GS_HEAP:-8g}
# GC flags (verified 2026-10-23 on this wheel, see README): PrintGC = one "Pause Incremental|Full GC" line; VerboseGC = per-space sizes and the GC settings header;
# PrintGCTimes = per-phase nanoseconds of every collection (needs VerboseGC). PrintGCSummary prints only after main returns, which the driver's os._exit skips.
FLAGS="-Xmx$HEAP -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes"
got=$(sha256sum "$WHEEL" | cut -d' ' -f1); [ "$got" = "$WANT" ] || { echo "wheel hash mismatch: $got"; exit 1; }
[ -d "$W/nat/arcadedb_native" ] || { rm -rf "$W/nat"; mkdir -p "$W/nat"; unzip -q "$WHEEL" -d "$W/nat" || exit 1; }
printf 'wheel %s\nsha256 %s\nflags %s\npython %s\ncpus %s\nkernel %s\n%s\nstarted %s\n' "$WHEEL" "$got" "$FLAGS" "$($PY -V 2>&1)" "$(taskset -pc $$ | sed 's/.*: //')" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date '+%F %T')" > "$OUT/arms.txt"
for T in ${GS_THREADS:-1 4 8}; do
  tag=native-t$T
  [ -f "$OUT/$tag.json" ] && { echo "skip $tag (done)"; continue; }
  echo "$(date +%T) start $tag"
  ( export SP_BACKEND=native SP_T=$T SP_TAG=$tag ARCADEDB_NATIVE_ISOLATE_ARGS="$FLAGS"
    timeout ${GS_RUN_TIMEOUT:-5400} $PY -I -c "import sys,runpy; sys.path.insert(0,'$W/nat'); sys.argv=['x','$OUT/$tag.json','$W/db']; runpy.run_path('$H/scale_probe.py', run_name='__main__')" > "$OUT/$tag.log" 2>&1
    echo "rc=$?" > "$OUT/$tag.rc" )
  echo "$(date +%T) end $tag $(cat "$OUT/$tag.rc")"
done
$PY -I "$H/gc_split.py" "$OUT" > "$OUT/report.md" 2> "$OUT/report.err"
echo "$(date -Is)" > "$OUT/gc-split.done"
echo done
