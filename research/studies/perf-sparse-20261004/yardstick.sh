#!/usr/bin/env bash
# yardstick.sh REPS: the l3s tiny cell (BigANN base_small, 100k; sparse_multipass_driver.py: 5 warm-up queries, one
# cold pass over queries 0-499, five warm passes over 500-999) for four arms, one after another, order rotated per rep:
#   arc-pin   refresh-arcadedb:pin (wheel at 417314c18, the October pin), lane code archived from HEAD
#   arc-new   refresh-arcadedb:new (wheel at 98a1fd8134, newest upstream main), same lane code
#   milvus    runner.py from the worktree ~/wt-sparse (origin/main), milvus_sparse at its pinned digest
#   qdrant    runner.py, qdrant_sparse at its pinned digest
# Everything on cores 4-5. ArcadeDB arms: one container, -m 4g, heap 2g (the published tiny cell ran heap 4g in 8g).
# Comparators: --mem 4g for the server container, BENCH_CLIENT_MEM=2g for the driver container, both on 4-5 (as the
# published cells share one cpuset). Laptop numbers are ratios only and are never published.
# Each arm's log line records the package temperature at start and end and the core and package throttle-count deltas
# of cores 4-5, and the growth of CLOCK_BOOTTIME minus CLOCK_MONOTONIC (above 1 s: the laptop slept, the arm is void;
# coordinator, 09:21Z) (coordinator, 08:10Z: the laptop throttles at 98 C; a ratio between runs whose deltas differ a lot is weak).
# Before each arm: MemAvailable minus the arm's limits must be at least 8 GiB, else wait and re-check every minute.
REPS=${1:-3}
HUNT=$(dirname "$(readlink -f "$0")")
OUT=$HUNT/out/yardstick; mkdir -p $OUT
EXP=~/hunt-work/sparse-20261004/exp/benchmarks/experiments
WT=~/wt-sparse/benchmarks/experiments
LOG=$OUT/yardstick.log
mp() { echo "memstall_total_us=$(awk '/^some/{sub("total=","",$5); print $5}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat) load=\"$(cut -d' ' -f1-3 /proc/loadavg)\" mhz4=$(( $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) / 1000 )) mhz5=$(( $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq) / 1000 )) profile=$(powerprofilesctl get) pkgtemp_mC=$(cat $(grep -l x86_pkg_temp /sys/class/thermal/thermal_zone*/type | sed s/type/temp/))"; }
memwait() { local need_kb=$(( $1 * 1024 * 1024 )); while :; do AV=$(awk '/^MemAvailable/{print $2}' /proc/meminfo); [ $(( AV - need_kb )) -ge $(( 8 * 1024 * 1024 )) ] && break; echo "# $(date -u +%TZ) waiting: MemAvailable $((AV/1024)) MiB minus ${1}g below 8 GiB" >> $LOG; sleep 60; done; }
thr() { for c in 4 5; do echo -n "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count) "; done; }
td() { echo $1 $2 $3 $4 $5 $6 $7 $8 | awk '{printf "throttle_delta core4=%d pkg4=%d core5=%d pkg5=%d", $5-$1, $6-$2, $7-$3, $8-$4}'; }
chk() { p=$(powerprofilesctl get); [ "$p" = balanced ] || { echo "PROFILE $p, stopping" >> $LOG; exit 3; }; }
clk_start() { ( while :; do echo "$(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq)"; sleep 5; done ) > $OUT/clk-$1.log 2>/dev/null & CLK=$!; }
clk_stop() { kill $CLK 2>/dev/null; awk '{a+=$1; b+=$2; n++} END{if(n) printf "clk45_mean_mhz=%d/%d n=%d", a/n/1000, b/n/1000, n}' $OUT/clk-$1.log; }
arc() { # arm image commit rep
  local id=ys_$1_r$4; chk; memwait 4; clk_start $id
  local s0="$(mp)"; local t0=$(date -u +%FT%TZ); local h0="$(thr)" g0=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
  docker run --rm --name ys-$1-r$4 --cpuset-cpus 4-5 --memory 4g --memory-swap 4g \
    -e ARCADEDB_ENGINE_COMMIT=$3 -e BENCH_DURABILITY=relaxed -e ARCADEDB_HEAP=2g -e RUN_LABEL=$id -e BENCH_IMAGE=$2 \
    -e BENCH_SPARSE_SOURCE=bigann -e BENCH_SPARSE_DATA=/data/bigann -e BENCH_MP_BACKEND=arcadedb_sparse_embedded \
    -e BENCH_MP_SCALE=tiny -e PROBE_OUT=/out/$id.json -v $EXP:/work -w /work -v ~/bench-data:/data:ro -v $OUT:/out \
    $2 python -u sparse_multipass_driver.py > $OUT/$id.log 2>&1
  local rc=$?; echo "$id rc=$rc start $t0 $s0 end $(date -u +%FT%TZ) $(mp) $(clk_stop $id) $(td $h0 $(thr)) $(awk -v a=$g0 -v b=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))') 'BEGIN{d=b-a; printf "suspend_gap_delta_s=%.3f%s", d, (d>1?" SLEPT-VOID":"")}')" >> $LOG
}
cmp() { # backend rep
  local id=ys_$1_r$2; chk; memwait 6; clk_start $id
  local s0="$(mp)"; local t0=$(date -u +%FT%TZ); local h0="$(thr)" g0=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
  ( cd $WT && BENCH_CPUSET=4-5 BENCH_CLIENT_MEM=2g BENCH_DATA=$HOME/bench-data BENCH_SPARSE_SOURCE=bigann \
      BENCH_SPARSE_DATA=/data/bigann BENCH_DRIVER_OUT_FMT="ys_{label}_r{rep}.json" \
      python3 runner.py --lanes l3s --backends $1 --scale tiny --reps $REPS --only-reps $2 --tier sweep --workers 1 \
      --mem 4g --driver sparse_multipass_driver.py --driver-out-dir ys_sparse --results-file ys_sparse.jsonl ) > $OUT/$id.log 2>&1
  local rc=$?; echo "$id rc=$rc start $t0 $s0 end $(date -u +%FT%TZ) $(mp) $(clk_stop $id) $(td $h0 $(thr)) $(awk -v a=$g0 -v b=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))') 'BEGIN{d=b-a; printf "suspend_gap_delta_s=%.3f%s", d, (d>1?" SLEPT-VOID":"")}')" >> $LOG
}
PIN=417314c18da782620463bc7c09ac6bd34ac6fbda; NEW=98a1fd8134cebadca0df54a3db025d2fc2fe6f76
for r in $(seq 1 $REPS); do
  case $(( r % 4 )) in
    1) arc arc-pin refresh-arcadedb:pin $PIN $r; cmp milvus_sparse $r; arc arc-new refresh-arcadedb:new $NEW $r; cmp qdrant_sparse $r ;;
    2) cmp qdrant_sparse $r; arc arc-new refresh-arcadedb:new $NEW $r; cmp milvus_sparse $r; arc arc-pin refresh-arcadedb:pin $PIN $r ;;
    3) arc arc-new refresh-arcadedb:new $NEW $r; cmp qdrant_sparse $r; arc arc-pin refresh-arcadedb:pin $PIN $r; cmp milvus_sparse $r ;;
    0) cmp milvus_sparse $r; arc arc-pin refresh-arcadedb:pin $PIN $r; cmp qdrant_sparse $r; arc arc-new refresh-arcadedb:new $NEW $r ;;
  esac
done
cp $WT/results/ys_sparse/ys_* $OUT/ 2>/dev/null; cp $WT/results/ys_sparse.jsonl $OUT/ 2>/dev/null
echo ALL-DONE >> $LOG
