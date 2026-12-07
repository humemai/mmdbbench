#!/usr/bin/env bash
# REMOVE WHEN: native-server-heap verdict posted or dropped. UNTIMED: GC counts/bytes/RSS; the wall time is one observation, never a figure.
# Runs a smoke (aborts if the native GC log has no young GC lines), then arms N-default, N-xms-max, N-xms512m, J-default, Nvmb-default (fresh a9d0dd382e image), each through quiet_build.sh. Writes out/summary.txt; last line "NSH-DONE rc=N".
set -u; A=$(cd "$(dirname "$0")" && pwd); QB=$A/../../tools/quiet_build.sh; O=$A/out; mkdir -p "$O"; S=$O/summary.txt; : > "$S"
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$
export REF_NATIVE=arcadedata/arcadedb@sha256:fa4a4aa353986c5260a293ce1862842ea9a653d53336daed04f04c59b54e5dd1 REF_JVM=arcadedata/arcadedb@sha256:7a498ebbbb9a5f02f7d43487c13b6632f83eb7fff345968baf220ac9266fd791
GC="-XX:+PrintGC -XX:+VerboseGC"
run() {  # label arm extra... (env N_ITEM, REF_NATIVE as set)
  local label=$1 arm=$2; shift 2
  EXTRA="$*" OUT=$O NEED_GB=5 JOB_MEM_GB=6 HEAVY_CPUS=4,5 bash "$QB" python3 -I "$A/heap_run.py" "$arm" "$label" > "$O/$label.out" 2>&1
  local rc=$? wall; wall=$(awk '/write_wall_s_UNTIMED/{print $3}' "$O/$label.out")
  { echo "== $label rc=$rc extra: $*"; grep -E "^RESULT|^FAIL|CHECK" "$O/$label.out"; [ -n "$wall" ] && python3 -I "$A/gc_parse.py" "${arm}" "$O/$label.log" "$wall"; } >> "$S"
  return $rc
}
N_ITEM=100000 run smoke N -Xms512m $GC || { echo "NSH-DONE rc=smoke-failed" >> "$S"; exit 1; }
grep -q "young_gcs" <(tail -3 "$S") || { echo "NSH-DONE rc=no-gc-lines" >> "$S"; exit 1; }
export N_ITEM=3000000
run N-default N $GC
run N-xms-max N -Xms3276m $GC
run N-xms512m N -Xms512m $GC
run J-default J -Xlog:gc:stdout
REF_NATIVE=arcadedb:vmb-a9d0dd382e-native run Nvmb-default N $GC
echo "NSH-DONE rc=0" >> "$S"
