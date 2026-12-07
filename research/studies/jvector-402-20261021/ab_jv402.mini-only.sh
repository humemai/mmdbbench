#!/usr/bin/env bash
# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
# ab_jv402.sh: interleaved A/B of INDEX BUILD seconds, fresh JVM per run, arms u401 / u402 (Highway default) / u402off (-Djvector.enable_native_vectorization=false), all
# three per round in a rotating order (6 permutations, so every pair meets both orders equally in 12 rounds), round 0 = warm-up (dropped by ab.py), cores 6-7, sidecar
# t0/t1/pkg_c/throttle_ms, 65 C start gate, 6 GB memory gate, containers jv402ab-*. Setups: arcade-NONE, arcade-INT8 (JvBuild, ArcadeDB LSM_VECTOR) and jvonly (JvOnly, jvector's
# own GraphIndexBuilder, no ArcadeDB code). Rounds 1..12, then top-up one round at a time until every figure has 12 clean pairs or round 20. Resumable (skips finished runs).
# High-dimension set (where native should win, hypothesis H4 in MECHANISM.md): hd768 and hd1536 (JvHD: ArcadeDB LSM_VECTOR FLAT on synthetic clustered vectors, seeds fixed, 90000 x 768-d and 50000 x 1536-d, sized from one untimed sizing run for
# about 1-2 minutes per run on 2 cpus, 3g heap) give TWO figures each, index build seconds and search p50 ms (ef 100), same 3 arms, same 12-round / top-up rule. Their size is fixed per setup (hdn), not taken from NS.
# (run1 greps with -o and no ^ anchor: ArcadeDB can print a progress fragment without a newline just before a RESULT line, which an anchored grep silently drops.)
# Env: NS="100000" (add 1000000 for the 1M set: 5 GB heap, hours per setup), SETUPS, DRY=1 (cores 12,13, N=20000, round 1 only, arms u401+u402, no gates).
# Output in ab/ (ab-dry/ for DRY). Verdicts: ab/<setup>-<N>.verdict.txt and printed at the end.
H=$(cd "$(dirname "$0")" && pwd); NS=${NS:-100000}
if [ -n "$DRY" ]; then CORES=12,13; CPUS="12 13"; NS=20000; O=$H/ab-dry; ARMS3="u401 u402"; MAXR=1; MINR=1; else CORES=6-7; CPUS="6 7"; O=$H/ab; ARMS3="u401 u402 u402off"; MAXR=20; MINR=12; fi
SETUPS=${SETUPS:-"arcade-NONE arcade-INT8 jvonly hd768 hd1536"}; mkdir -p "$O"
declare -A LIB=( [u401]=$HOME/build-scratch/jars-7691ae7571/arcadedb-lib [u402]=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib [u402off]=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib )
declare -A OPT=( [u401]="" [u402]="" [u402off]="-Djvector.enable_native_vectorization=false" )
hdn() { if [ -n "$DRY" ]; then echo 2000; else case $1 in hd768) echo 90000;; hd1536) echo 50000;; esac; fi; }
PERMS=("u401 u402 u402off" "u402 u402off u401" "u402off u401 u402" "u402off u402 u401" "u401 u402off u402" "u402 u401 u402off")
cleanup() { for c in $(docker ps -q --filter name=jv402ab-); do docker stop "$c" >/dev/null; done; }; trap cleanup EXIT INT TERM
thr() { local s=0 c; for c in $CPUS; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms) )); done; echo $s; }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
waitmem() { while [ "$(free -m | awk '/Mem:/{print $7}')" -lt "$1" ]; do echo "waiting for memory"; sleep 30; done; }
busy_cores() { python3 - "$@" <<'PY'
import subprocess, sys
want = {6, 7}
def expand(s):
    r = set()
    for p in s.split(","):
        if "-" in p: a, b = p.split("-"); r |= set(range(int(a), int(b) + 1))
        elif p.strip(): r.add(int(p))
    return r
ids = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True).stdout.split()
for i in ids:
    o = subprocess.run(["docker", "inspect", "--format", "{{.Name}} {{.HostConfig.CpusetCpus}}", i], capture_output=True, text=True).stdout.split()
    if len(o) == 2 and expand(o[1]) & want: print(o[0]); sys.exit(0)
PY
}
run1() { local setup=$1 N=$2 arm=$3 k=$4 f=$O/$setup-$N.$3.$4; [ -s "$f.txt" ] && grep -q "RESULT done" "$f.txt" && return 0
  local heap=2g mem=3g need=6144; case $setup in hd*) heap=3g mem=4g;; esac; [ "$N" -ge 1000000 ] && heap=5g mem=7g need=10240
  waitmem $need
  if [ -z "$DRY" ]; then local g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done; fi
  local t0 p0 m0 D prog; t0=$(date +%s.%N); p0=$(temp); m0=$(thr); D=$(mktemp -d ~/build-scratch/jv402ab-XXXX)
  case $setup in arcade-NONE) prog="/src/JvBuild.java /d/db NONE $N";; arcade-INT8) prog="/src/JvBuild.java /d/db INT8 $N";; jvonly) prog="/src/JvOnly.java $N";; hd768) prog="/src/JvHD.java /d/db 768 $N";; hd1536) prog="/src/JvHD.java /d/db 1536 $N";; esac
  python3 -I "$H/../../tools/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2  # 2026-10-21
  docker run --rm --name "jv402ab-$setup-$N-$arm-$k" --cpuset-cpus $CORES -m $mem --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ${LIB[$arm]}:/al:ro -v "$H:/src:ro" \
    -v $HOME/bench-data/dense1m:/data/dense1m:ro eclipse-temurin:25-jdk nice -n 10 java -Xmx$heap -XX:+UseCompactObjectHeaders ${OPT[$arm]} \
    --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' $prog 2>&1 | grep -a -o -E "RESULT .*|^Exception.*|^Error.*" > "$f.txt"
  rm -rf "${D:?}"; echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $setup $N $arm r$k: $(grep -a -o 'index_s=[0-9.]*' "$f.txt" | head -1)"; }
round() { local setup=$1 N=$2 k=$3 order; if [ -n "$DRY" ]; then order=$ARMS3; else order=${PERMS[$((k % 6))]}; fi; for arm in $order; do run1 $setup $N $arm $k; done; }
analyze() { local m=index_s; case $1 in hd*) m=index_s,p50;; esac; python3 "$H/to_jsonl_jv402.py" "$O" "$1-$2" --clean --metrics $m; }
# queue gate: wait for the follow-up sweep and for cores 6-7 to be free
if [ -z "$DRY" ]; then
  until grep -q FU-DONE $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/regression-sweep-66e6cadca0-20261021/ab-followup-7691.log 2>/dev/null; do sleep 60; done
  while [ -n "$(busy_cores)" ]; do echo "$(date +%T) cores 6-7 in use by $(busy_cores)"; sleep 60; done
fi
for N0 in $NS; do for setup in $SETUPS; do
  N=$N0; case $setup in hd*) [ "$N0" = "${NS%% *}" ] || continue; N=$(hdn $setup);; esac
  k=$([ -n "$DRY" ] && echo 1 || echo 0); last=$([ -n "$DRY" ] && echo 1 || echo 12)
  for ((k; k<=last; k++)); do round $setup $N $k; done
  while :; do res=$(analyze $setup $N); mc=$(echo "$res" | sed -n 's/^MINCLEAN //p'); [ -n "$DRY" ] && break; [ "${mc:-0}" -ge $MINR ] && break; [ $k -gt $MAXR ] && break; round $setup $N $k; k=$((k+1)); done
  echo "$res" > "$O/$setup-$N.verdict.txt"; echo "##### $setup N=$N"; echo "$res"
done; done
echo ALLDONE > "$O/ALLDONE"
