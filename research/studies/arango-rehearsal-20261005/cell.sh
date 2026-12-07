#!/usr/bin/env bash
# cell.sh LABEL IMAGE NLISTS FLOOR [SCALE=small]: one ArangoDB dense cell of OUR lane (runner.py -> l3d_dense.py ->
# arango_common.py), from the scratch copy ~/hunt-work/arango-rehearsal/exp (repo c6d2d3a153 plus src/rehearsal.patch),
# on E cores 4-5 (server and client share the cpuset, as the runner always does), server -m 6g, client -m ${CLIENT_MEM:-4g}.
#   IMAGE   the server image by digest (arangodb@sha256:...)
#   NLISTS  "default" (the lane's round(4*sqrt(n))) or a number forced through BENCH_ARANGO_NLISTS
#   FLOOR   the calibration fail-fast: "target" (the gate's floor is the calibration target), "off", or a number
# Laptop smoke settings as in oct_repin_smoke.sh (BENCH_ALLOW_DEV=1, BENCH_HOST=laptop, --tier sweep --workers 1),
# SIFT 1M from ~/bench-data/dense1m (BENCH_DENSE_DATA=/data/dense1m in the container), rows to
# exp/results/rehearsal.jsonl. The host-side runner runs on cores 12-15. Records per cell, like run1.sh of part A:
# the memory gate (memgate.py 6 CLIENT+6), COND before/after (profile, cores 4-5 cpuinfo_avg_freq, load, package temp,
# throttle counters, host memory stall, pswpin, MemAvailable, CLOCK_BOOTTIME - CLOCK_MONOTONIC), FOREIGN containers,
# FREQ sampled every second, and a VERDICT (void when the machine slept more than 1 s).
set -uo pipefail
H=$(dirname "$(readlink -f "$0")"); S=~/hunt-work/arango-rehearsal/exp
LABEL=$1; IMAGE=$2; NL=$3; FLOOR=$4; SCALE=${5:-small}
CM=${CLIENT_MEM:-4g}; CMG=${CM%g}
OUT=$H/out/cell-$LABEL.txt; mkdir -p "$H/out"
[ -e "$OUT" ] && { echo "exists: $OUT"; exit 2; }
PY=$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python
cond() {
  local tz; tz=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && cat $z/temp; done; true)
  echo "COND $1 $(date -u +%FT%TZ) profile=$(powerprofilesctl get) freq4=$(cat /sys/devices/system/cpu/cpu4/cpufreq/cpuinfo_avg_freq) freq5=$(cat /sys/devices/system/cpu/cpu5/cpufreq/cpuinfo_avg_freq) load=$(cut -d' ' -f1-3 /proc/loadavg | tr ' ' ,) pkgC=$((tz/1000)) core_thr4=$(cat /sys/devices/system/cpu/cpu4/thermal_throttle/core_throttle_count) core_thr5=$(cat /sys/devices/system/cpu/cpu5/thermal_throttle/core_throttle_count) pkg_thr4=$(cat /sys/devices/system/cpu/cpu4/thermal_throttle/package_throttle_count) pkg_thr5=$(cat /sys/devices/system/cpu/cpu5/thermal_throttle/package_throttle_count) host_mem_some_us=$(awk '/^some/{split($5,a,"=");print a[2]}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat) memavail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) sleep_offset=$(python3 -c 'import time;print("%.3f" % (time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic()))')"
}
foreign() { for n in $(docker ps --format '{{.Names}}'); do printf "%s@%s " "$n" "$(docker inspect --format '{{.HostConfig.CpusetCpus}}' "$n" 2>/dev/null)"; done; }
t0=$(date +%s)
while ! G=$(python3 "$H/memgate.py" 6 $((6 + CMG))); do
  echo "GATE-WAIT $(date -u +%FT%TZ) $LABEL $G" >> "$H/out/gate.log"
  [ $(( $(date +%s) - t0 )) -ge 5400 ] && { echo "GATE gave up after 90 min: $G" | tee "$OUT"; exit 3; }
  sleep 60
done
ENVS=(BENCH_ALLOW_DEV=1 BENCH_HOST=laptop BENCH_DATA=$HOME/bench-data BENCH_DENSE_DATA=/data/dense1m BENCH_CPUSET=4-5
      BENCH_CLIENT_MEM=$CM BENCH_ARANGO_SERVER_IMAGE=$IMAGE)
[ "$NL" != default ] && ENVS+=(BENCH_ARANGO_NLISTS=$NL)
[ "$FLOOR" != target ] && ENVS+=(BENCH_ARANGO_FAILFAST_FLOOR=$FLOOR)
{
  echo "GATE $(date -u +%FT%TZ) $G"
  echo "== $(date -u +%FT%TZ) label=$LABEL image=$IMAGE ($(docker image inspect "$IMAGE" --format '{{range .Config.Env}}{{println .}}{{end}}' | grep ARANGO_VERSION)) nlists=$NL floor=$FLOOR scale=$SCALE server_mem=6g client_mem=$CM cpuset=4-5 scratch=$S repo_head=c6d2d3a153"
  echo "ENV ${ENVS[*]}"
  echo "FOREIGN start=[$(foreign)]"
  cond before
} > "$OUT"
FQ=$(mktemp ~/hunt-work/arango-rehearsal/freq-XXXXXX)
TZP=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && echo $z; done | head -1)
( while :; do echo "$(cat /sys/devices/system/cpu/cpu4/cpufreq/cpuinfo_avg_freq) $(cat /sys/devices/system/cpu/cpu5/cpufreq/cpuinfo_avg_freq) $(cat $TZP/temp)" >> "$FQ"; sleep 1; done ) &
SP=$!
T0=$(date +%s.%N)
( cd "$S" && env "${ENVS[@]}" taskset -c 12-15 "$PY" -u runner.py --lanes l3d --backends arangodb_dense --workloads search \
    --scale "$SCALE" --reps 1 --tier sweep --workers 1 --mem 6g --results-file rehearsal.jsonl ) >> "$OUT" 2>&1
RC=$?
T1=$(date +%s.%N)
kill $SP 2>/dev/null; wait $SP 2>/dev/null
{
  echo "RUNNER-EXIT $RC"
  awk '{a+=$1; b+=$2; n++; if($3>t)t=$3} END{printf "FREQ cpuinfo_avg_freq MHz over %d samples (1 s): cpu4 mean %.0f, cpu5 mean %.0f, pair mean %.0f; pkg temp max %.0f C\n", n, a/n/1000, b/n/1000, (a+b)/2/n/1000, t/1000}' "$FQ"
  echo "WALL $(python3 -c "print('%.1f' % ($T1 - $T0))") s"
  cond after
  echo "FOREIGN end=[$(foreign)]"
} >> "$OUT"
rm -f "$FQ"
python3 - "$OUT" >> "$OUT" <<'EOF'
import re, sys
t = open(sys.argv[1]).read()
c = {k: dict(kv.split("=", 1) for kv in re.search(rf"^COND {k} \S+ (.*)$", t, re.M)[1].split()) for k in ("before", "after")}
sl = float(c["after"]["sleep_offset"]) - float(c["before"]["sleep_offset"])
swp = int(c["after"]["pswpin"]) - int(c["before"]["pswpin"])
hm = int(c["after"]["host_mem_some_us"]) - int(c["before"]["host_mem_some_us"])
print(f"VERDICT {'void' if sl > 1.0 else 'ok'} sleep_delta={sl:.3f} host_mem_stall_us={hm} pswpin={swp}")
EOF
tail -1 "$OUT"
