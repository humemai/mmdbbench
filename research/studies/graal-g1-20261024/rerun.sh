#!/usr/bin/env bash
# rerun.sh: replicate of the two primary arms (S-serial, G-g1) before any number leaves this folder (2026-10-25, as the NIK probe's rule did).
# Same images, load and limits as probe.sh, no rebuild. Writes out/summary-r2.txt. Ends with G1-RERUN-DONE. REMOVE WHEN: both runs are in the README.
# Launch: setsid nohup bash rerun.sh > out/rerun.out 2>&1 < /dev/null &
# Stage 2+3 (plain driver, run by chain.sh after build.sh succeeded): builds the ArcadeDB native server twice (serial control, G1) via quiet_build.sh,
# then runs the 3M-vertex write load (heap_run.py of native-server-heap-20261023) once per arm, UNTIMED, each through quiet_build.sh. Same load and
# container limits as that study (MEM=4g, cores 10,11), default heap, GC logging on. Ends with "G1-PROBE-DONE rc=N" in out/summary.txt (and on stdout).
set -u; A=$(cd "$(dirname "$0")" && pwd); B=$A/../..; QB=$B/tools/quiet_build.sh; H=$A/../native-server-heap-20261023; O=$A/out; mkdir -p "$O"; S=$O/summary-r2.txt; : > "$S"
W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}
done_() { echo "G1-PROBE-DONE rc=$1" | tee -a "$S"; exit "$1"; }
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$
GC="-XX:+PrintGC -XX:+VerboseGC"
{ echo "toolchain: labs-openjdk $(cat "$W/out/labs-openjdk.sha"), graal $(cat "$W/out/graal.sha"), $(cat "$W/out/native-image.version" | head -2 | tr '\n' ' ')"; echo "arcadedb source: $(cat "$W/out/arcadedb-src.sha")"; echo "polyglot mode: ${G1_POLYGLOT:-$(cat "$W/out/polyglot-mode" 2>/dev/null)} (truffle = Truffle SVM macro tflsm + truffle-api 25.0.2; exclude = both arms without Truffle/JS)"; cat "$W/out/trufflepre.txt" 2>/dev/null | head -1; } >> "$S"
run() {  # label arm(serial|g1) item-count
  local label=$1 arm=$2
  REF_NATIVE=arcadedb:g1probe-$arm N_ITEM=$3 EXTRA="$GC" OUT=$O NEED_GB=5 JOB_MEM_GB=6 HEAVY_CPUS=4,5 bash "$QB" python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1
  local rc=$? wall; wall=$(awk '/write_wall_s_UNTIMED/{print $3}' "$O/$label.out")
  { echo "== $label rc=$rc (image arcadedb:g1probe-$arm, untimed, 1 run)"; grep -E "^RESULT|^FAIL|CHECK" "$O/$label.out"
    if [ -n "$wall" ]; then if [ "$arm" = g1 ]; then python3 -I "$A/g1_parse.py" "$O/$label.log" "$wall"; else python3 -I "$H/gc_parse.py" N "$O/$label.log" "$wall"; fi; fi; } >> "$S" 2>&1
  return $rc
}
for f in S-serial G-g1; do for e in out log; do [ -f "$O/$f.$e" ] && cp -n "$O/$f.$e" "$O/$f.r1.$e"; done; done
run S-serial serial 3000000
run G-g1 g1 3000000
echo "G1-RERUN-DONE" | tee -a "$S"
