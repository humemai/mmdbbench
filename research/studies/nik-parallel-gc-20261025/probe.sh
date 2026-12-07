#!/usr/bin/env bash
# Stage 2+3 (plain driver, run by chain.sh after build.sh succeeded): builds the ArcadeDB native server twice (serial control, parallel) via quiet_build.sh, runs a
# 100k smoke of the parallel image (stops if its log has no pause lines or no ParallelGC thread line), then the 3M-vertex write load (heap_run.py of
# native-server-heap-20261023) once per arm, UNTIMED, each through quiet_build.sh. Same load and container limits as that study (MEM=4g, cores 10,11), default heap,
# GC logging on. Arms: S-serial; P-t2 (parallel, -XX:ParallelGCThreads=2 = the two cores) = primary; P-tdef (parallel, default thread count: max 8, container-unaware).
# Ends with "NIK-PROBE-DONE rc=N" in out/summary.txt (and on stdout), after the verdict lines from verdict.py.
set -u; A=$(cd "$(dirname "$0")" && pwd); B=$A/../..; QB=$B/tools/quiet_build.sh; H=$A/../native-server-heap-20261023; O=$A/out; mkdir -p "$O"; S=$O/summary.txt; : > "$S"
W=${NIK_WORK:-$HOME/build-scratch/nik/work-pgc-20261025}
done_() { python3 -I "$A/verdict.py" "$S" >> "$S" 2>&1 || true; echo "NIK-PROBE-DONE rc=$1" | tee -a "$S"; exit "$1"; }
NEED_GB=19 JOB_MEM_GB=19 bash "$QB" bash "$A/probe_build.sh" > "$O/probe_build.out" 2>&1
tail -1 "$O/probe_build.out" | grep -q 'NIK-PROBE-BUILD-DONE rc=0' || done_ 1
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$
GC="-XX:+PrintGC -XX:+VerboseGC"
{ echo "toolchain: $(cat "$W/out/native-image.version" | head -2 | tr '\n' ' ') | $(head -1 "$W/out/nik-java.version")"; echo "NIK tarball sha1 84d00a3ce6e3990af631d7a94a2f7887b41849ce (bellsoft-liberica-vm-openjdk25.0.2+13-25.0.2+1-linux-amd64.tar.gz)"
  echo "arcadedb source: $(cat "$W/out/arcadedb-src.sha")"; for a in serial parallel; do echo "build log $a: $(cat "$W/out/gc-line-$a.txt" 2>/dev/null || echo 'no Garbage collector line')"; done; } >> "$S"
run() {  # label arm(serial|parallel) item-count [extra native args...]
  local label=$1 arm=$2 n=$3; shift 3
  REF_NATIVE=arcadedb:nikpgc-$arm N_ITEM=$n EXTRA="$GC $*" OUT=$O NEED_GB=5 JOB_MEM_GB=6 HEAVY_CPUS=4,5 bash "$QB" python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1
  local rc=$? wall; wall=$(awk '/write_wall_s_UNTIMED/{print $3}' "$O/$label.out")
  { echo "== $label rc=$rc (image arcadedb:nikpgc-$arm; extra: $*; untimed, 1 run)"; grep -E "^RESULT|^FAIL|CHECK" "$O/$label.out"
    if [ -n "$wall" ]; then python3 -I "$H/gc_parse.py" N "$O/$label.log" "$wall"; python3 -I "$A/pause_stats.py" "$O/$label.log"; fi; } >> "$S" 2>&1
  return $rc
}
run smoke-par parallel 100000 || done_ 2
tail -4 "$S" | grep -q 'young_gcs' || done_ 3                       # no young GC lines parsed from the parallel smoke: stop and look at out/smoke-par.log
tail -2 "$S" | grep -q 'parallel_gc_threads [0-9]' || done_ 4       # the image is not running the Parallel GC (or VerboseGC does not print the thread line)
run S-serial serial 3000000
run P-t2 parallel 3000000 -XX:ParallelGCThreads=2
run P-tdef parallel 3000000
done_ 0
