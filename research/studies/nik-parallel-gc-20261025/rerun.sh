#!/usr/bin/env bash
# rerun.sh: the BORDERLINE branch of the rule (README "Rule"): rerun both primary arms once, untimed, same images, same load and limits as probe.sh,
# no rebuild. Writes out/summary-r2.txt and applies verdict.py to it. Launch: setsid nohup bash rerun.sh > out/rerun.out 2>&1 < /dev/null &
# Ends with "NIK-RERUN-DONE rc=N". REMOVE WHEN: the verdict of both runs is in the README.
set -u; A=$(cd "$(dirname "$0")" && pwd); B=$A/../..; QB=$B/tools/quiet_build.sh; H=$A/../native-server-heap-20261023; O=$A/out; S=$O/summary-r2.txt; : > "$S"
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$
GC="-XX:+PrintGC -XX:+VerboseGC"
run() {  # label arm(serial|parallel) item-count [extra native args...]   (same body as probe.sh's run)
  local label=$1 arm=$2 n=$3; shift 3
  REF_NATIVE=arcadedb:nikpgc-$arm N_ITEM=$n EXTRA="$GC $*" OUT=$O NEED_GB=5 JOB_MEM_GB=6 HEAVY_CPUS=4,5 bash "$QB" python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1
  local rc=$? wall; wall=$(awk '/write_wall_s_UNTIMED/{print $3}' "$O/$label.out")
  { echo "== $label rc=$rc (image arcadedb:nikpgc-$arm; extra: $*; untimed, 1 run, replicate 2)"; grep -E "^RESULT|^FAIL|CHECK" "$O/$label.out"
    if [ -n "$wall" ]; then python3 -I "$H/gc_parse.py" N "$O/$label.log" "$wall"; python3 -I "$A/pause_stats.py" "$O/$label.log"; fi; } >> "$S" 2>&1
  return $rc
}
# same labels as probe.sh so verdict.py reads them; the first run's logs stay in out/ under the r1 names
for f in S-serial P-t2; do for e in out log; do [ -f "$O/$f.$e" ] && cp -n "$O/$f.$e" "$O/$f.r1.$e"; done; done
run S-serial serial 3000000
run P-t2 parallel 3000000 -XX:ParallelGCThreads=2
python3 -I "$A/verdict.py" "$S" >> "$S" 2>&1 || true
echo "NIK-RERUN-DONE rc=0" | tee -a "$S"
