#!/usr/bin/env bash
echo "ab_native.sh is retired: it timed without the laptop lock (2026-10-23 collision). Use repros/native-compat-ab-laptop-20261023/run_ab.sh via the night queue." >&2; exit 1
# ab_native.sh: what does -march=compatibility cost against the x86-64-v3 image? tools/ab.py --noise, ABBA, round 0 dropped.
# A = v3 image (reference), B = compatibility image (the shipped one): ratio B vs A > 1 means compatibility is slower (the cost).
# Also an A/A (compatibility vs compatibility) as the control. Workloads (each one is its own timed run, own gate and sidecar):
#   vec  = vc7.py row mode, 100k x 128-d: vec_load_s, vec_build_s, vec_search_s     oltp = nv.py oltp: oltp_insert_100k_s, lookup, update     sql = nv.py sql: sql_load_1M_s, sql_query_total_s ...
# usage: ab_native.sh ROUNDS_AB ROUNDS_AA    (idempotent: finished rounds are skipped, so a rerun with larger counts continues)
# Cores 6-7 (the timed pair), quiet gate before every run, 65 C start gate, sidecar with t0/t1/pkg_c/throttle_ms as ab_gav.sh. Timed runs do NOT go through quiet_build.
H=$(cd "$(dirname "$0")" && pwd); cd $H
S=$H/../native-spike-20261021; TOOLS=$H/../../tools
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
C=$HOME/build-scratch/native-lib/preview/libarcadedb.so; V=$HOME/build-scratch/native-lib/preview-v3/libarcadedb.so
export PYTHONPATH=$HOME/build-scratch/wt-native-preview/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_SKIP_CPU_CHECK=1
RAB=${1:-18}; RAA=${2:-12}; O=$H/ab; mkdir -p $O
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_total_time_ms) )); }
one() { # set arm lib round wl
  local set=$1 arm=$2 lib=$3 k=$4 wl=$5 f=$O/$1/$5.$2.$4; mkdir -p $O/$set; [ -s "$f.meta" ] && return 0
  python3 -I "$TOOLS/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out, running anyway" >&2
  local g0=$SECONDS; while [ $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )) -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  local t0 p0 m0 W=$HOME/build-scratch/native-lib/ab-native-$set-$arm; mkdir -p $W
  t0=$(date +%s.%N); p0=$(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); m0=$(thr)
  case $wl in
    vec) ARCADEDB_NATIVE_LIB=$lib taskset -c 6,7 nice -n 10 $PY $S/vc7.py $W > $f.log 2>&1 ;;
    oltp|sql) ARCADEDB_NATIVE_LIB=$lib taskset -c 6,7 nice -n 10 $PY $S/nonvec/nv.py $wl $W > $f.log 2>&1 ;;
  esac
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > $f.meta; echo "$(date +%T) $set $wl $arm $k done"
}
round() { # set libA libB k
  for wl in vec oltp sql; do
    if [ $(( $4 % 2 )) = 0 ]; then one $1 A $2 $4 $wl; one $1 B $3 $4 $wl; else one $1 B $3 $4 $wl; one $1 A $2 $4 $wl; fi
  done
}
for k in $(seq 0 $RAB); do round ab $V $C $k; done
for k in $(seq 0 $RAA); do round aa $C $C $k; done
$PY $H/ab_native_score.py > ab-score.out 2>&1; echo "score rc=$?" >> ab-score.out
