#!/usr/bin/env bash
# Second queue (2026-10-04), after runall.sh: cores 4-5, one container at a time, balanced profile only, each container
# started only when MemAvailable minus its limit is at least 8 GiB. Every output line records the profile, clocks of
# cores 4-5, package temperature, and the core and package throttle-count deltas of cores 4-5.
# P: the Python boundary (src/py_boundary.py) in the refresh arm images, pin and main alternating, two passes each.
# R: the upstream repro (src/SparseScorerCost.java through src/run-repro.sh) on main, JDK 25 (with JFR) and 21, then
#    the pin on JDK 25 for reference.
# W: JFR of the decode-only walk on main (where the 19.7 ns per posting goes).
# X: see below.
cd "$(dirname "$0")"
HUNT=$PWD
chk() { p=$(powerprofilesctl get); [ "$p" = balanced ] || { echo "PROFILE $p, stopping"; exit 3; }; }
memwait() { while :; do AV=$(awk '/^MemAvailable/{print $2}' /proc/meminfo); [ $(( AV - 4194304 )) -ge 8388608 ] && break; sleep 60; done; }
thr() { for c in 4 5; do echo -n "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count) "; done; }
stamp() { echo "profile=$(powerprofilesctl get) load=\"$(cut -d' ' -f1-3 /proc/loadavg)\" mhz4=$(( $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) / 1000 )) mhz5=$(( $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq) / 1000 )) pkgtemp_mC=$(cat $(grep -l x86_pkg_temp /sys/class/thermal/thermal_zone*/type | sed s/type/temp/)) memstall_total_us=$(awk '/^some/{sub("total=","",$5); print $5}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat)"; }
wrap() { # out cmd...
  local out=$1; shift; chk; memwait
  local h0="$(thr)" s0="$(stamp)" t0=$(date -u +%FT%TZ)
  ( "$@" ) > "out/$out" 2>&1; local rc=$?
  local h1="$(thr)"
  echo "# start $t0 $s0, end $(date -u +%FT%TZ) $(stamp) $(echo $h0 $h1 | awk '{printf "throttle_delta core4=%d pkg4=%d core5=%d pkg5=%d", $5-$1, $6-$2, $7-$3, $8-$4}')" >> "out/$out"
  echo "[$(date -u +%TZ)] $out rc=$rc"
}
EXP=~/hunt-work/sparse-20261004/exp/benchmarks/experiments
py() { # image
  docker run --rm --name ps-py-$$-$RANDOM --cpuset-cpus 4-5 --memory 4g --memory-swap 4g -e ARCADEDB_HEAP=2g \
    -e BENCH_SPARSE_SOURCE=bigann -e BENCH_SPARSE_DATA=/data/bigann -v $EXP:/work -w /work -v ~/bench-data:/data:ro \
    -v $HUNT/src:/probe:ro "$1" python -u /probe/py_boundary.py 5
}
for pass in 1 2; do
  if [ $pass = 1 ]; then ORDER="pin new"; else ORDER="new pin"; fi
  for arm in $ORDER; do wrap P$pass-$arm.txt py refresh-arcadedb:$arm; done
done
wrap R-98a1-jdk25.txt src/run-repro.sh ~/build-scratch/hunt-schema/lib-98a1 25 ~/bench-data/bigann 6 $HUNT/out/jfr/R-98a1-jdk25-serial.jfr
wrap R-98a1-jdk21.txt src/run-repro.sh ~/build-scratch/hunt-schema/lib-98a1 21 ~/bench-data/bigann 6
wrap R-oct-jdk25.txt src/run-repro.sh ~/build-scratch/hunt-schema/lib-oct 25 ~/bench-data/bigann 6
OUT_TAG=W-98a1-jdk25 wrap W-98a1-walk-jdk25.txt ./run.sh src/SparseHunt.java 98a1 25 100000 2 fixed walk 3
# X: the window-based MaxScore prototype (src/SparseWindow.java, op wmax) against the bare scorer, the term-at-a-time
#    pass, and the engine paths, in one JVM; main, both JDKs, and a smaller window on JDK 25.
OUT_TAG=X-98a1-jdk25 wrap X-98a1-jdk25.txt ./run.sh src/SparseWindow.java 98a1 25 100000 6 bmw,taatcur,wmax,serial,idx
OUT_TAG=X-98a1-jdk21 wrap X-98a1-jdk21.txt ./run.sh src/SparseWindow.java 98a1 21 100000 6 bmw,taatcur,wmax,serial,idx
JOPTS=-Dwmax.window=8192 OUT_TAG=X-98a1-w8k-jdk25 wrap X-98a1-w8k-jdk25.txt ./run.sh src/SparseWindow.java 98a1 25 100000 6 bmw,taatcur,wmax,serial,idx
echo ALL-DONE
