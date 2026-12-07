#!/usr/bin/env bash
# rerun4.sh: follow-up named in the README (not part of the 2-core rule): the same images and load on FOUR cores (10-13, never 6,7), serial vs parallel with -XX:ParallelGCThreads=4, one run each, untimed. 2026-10-25, after two BORDERLINE 2-core runs (0.78x, 0.69x GC share).
# Writes out/summary-4c.txt. Starts after the G1 probe (waits for G1-CHAIN-DONE as the last line of ../graal-g1-20261024/out/chain.out), then runs.
# Ends with "NIK-4C-DONE rc=N". REMOVE WHEN: its numbers are in the README.
set -u; A=$(cd "$(dirname "$0")" && pwd); B=$A/../..; QB=$B/tools/quiet_build.sh; H=$A/../native-server-heap-20261023; O=$A/out; S=$O/summary-4c.txt; : > "$S"
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11,12,13 SRVAB_OWNER=$$
GC="-XX:+PrintGC -XX:+VerboseGC"
run() {  # label arm(serial|parallel) item-count [extra native args...]   (same body as probe.sh's run)
  local label=$1 arm=$2 n=$3; shift 3
  REF_NATIVE=arcadedb:nikpgc-$arm N_ITEM=$n EXTRA="$GC $*" OUT=$O NEED_GB=5 JOB_MEM_GB=6 HEAVY_CPUS=4,5 bash "$QB" python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1
  local rc=$? wall; wall=$(awk '/write_wall_s_UNTIMED/{print $3}' "$O/$label.out")
  { echo "== $label rc=$rc (image arcadedb:nikpgc-$arm; extra: $*; untimed, 1 run, 4 cores)"; grep -E "^RESULT|^FAIL|CHECK" "$O/$label.out"
    if [ -n "$wall" ]; then python3 -I "$H/gc_parse.py" N "$O/$label.log" "$wall"; python3 -I "$A/pause_stats.py" "$O/$label.log"; fi; } >> "$S" 2>&1
  return $rc
}
# same labels as probe.sh so verdict.py reads them; the first run's logs stay in out/ under the r1 names
G=$A/../graal-g1-20261024/out/chain.out; until [ -s "$G" ] && tail -n 1 "$G" | grep -q "^G1-CHAIN-DONE"; do sleep 300; done
run S4-serial serial 3000000
run P4-t4 parallel 3000000 -XX:ParallelGCThreads=4
python3 -I "$A/verdict.py" "$S" >> "$S" 2>&1 || true
echo "NIK-4C-DONE rc=0" | tee -a "$S"
