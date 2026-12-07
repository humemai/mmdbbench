#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(main|oct|path) JDK(25|21) TAG [program args after dbPath and outDir...]
# Copied 2026-10-05 from compaction-20261004/run.sh (unchanged there): lib names main (1addb51950, CI run 37218548248) and oct
# (417314c18d); work dir ~/hunt-work/vector-under-load-20261005; a run killed by its timeout keeps its out.log and err.log in out/
# as <tag>.KILLED.*; every container on cores 6-7 holds the flock ~/hunt-work/vector-under-load-20261005/cores67.lock (shared
# with graphbatch-caller-tx-20261005, so the two never run side by side). Extra JVM options come in through $JOPTS.
# Adapted from perf-sparse-20261004/run.sh. Cores 6-7 only (container --cpuset-cpus 6-7 -m 4g --memory-swap 4g, -Xmx3g),
# databases under ~/hunt-work/vector-under-load-20261005 (ext4, never /tmp). Before the container starts it waits until
# MemAvailable minus 4 GiB is at least 8 GiB AND MemAvailable minus the headroom of every running container (cap minus
# current use) minus 4 GiB is at least 4 GiB (HUNT-PLAN memory section), re-checking every minute.
# The stamp line records: power profile, cpuinfo_avg_freq of cores 6-7 (sampled every 2 s while the JVM runs: mean and
# min), load average, package temperature (x86_pkg_temp) at start and end, core and package throttle-count deltas on cores
# 6-7, host memory PSI and pswpin deltas, and CLOCK_BOOTTIME minus CLOCK_MONOTONIC before and after (a change above 1 s
# means the laptop slept: the run is void). The program itself prints the container's own cgroup memory.pressure.
F=$(readlink -f "$1"); L=$2; JDK=$3; TAG=$4; shift 4; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")")
case $L in
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  main) LD=~/build-scratch/lib-1addb51950 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
MEMG=4g; MEMKB=$(( 4 * 1024 * 1024 ))
headroom_kb() { # sum over running containers of (cap - current use), in KiB
  local tot=0 id cap use
  for id in $(docker ps -q); do
    cap=$(docker inspect -f '{{.HostConfig.Memory}}' $id); [ "$cap" -gt 0 ] 2>/dev/null || continue
    use=$(cat /sys/fs/cgroup/system.slice/docker-$(docker inspect -f '{{.Id}}' $id).scope/memory.current 2>/dev/null || echo $cap)
    tot=$(( tot + (cap - use) / 1024 ))
  done; echo $tot; }
while :; do
  AV=$(awk '/^MemAvailable/{print $2}' /proc/meminfo); HR=$(headroom_kb)
  [ $(( AV - MEMKB )) -ge $(( 8 * 1024 * 1024 )) ] && [ $(( AV - HR - MEMKB )) -ge $(( 4 * 1024 * 1024 )) ] && break
  echo "# $(date -u +%TZ) waiting: MemAvailable $((AV/1024)) MiB, running-container headroom $((HR/1024)) MiB" >&2; sleep 60
done
mkdir -p ~/hunt-work/vector-under-load-20261005/runs "$HUNT/out"
T=$(mktemp -d ~/hunt-work/vector-under-load-20261005/runs/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=vecload-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; kill $CLK 2>/dev/null; cp "$T/out.log" "$HUNT/out/$TAG-$L-jdk$JDK.KILLED.out.log" 2>/dev/null; cp "$T/err.log" "$HUNT/out/$TAG-$L-jdk$JDK.KILLED.err.log" 2>/dev/null; echo "# KILLED $(date -u +%FT%TZ) boottime_minus_monotonic $GAP0 -> $(python3 -c "import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))")"; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 6-7 -m $MEMG --memory-swap $MEMG -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -v $HUNT/out:/out -w /w"; IMG=eclipse-temurin:$JDK-jdk
mp() { echo "memstall_total_us=$(awk '/^some/{sub("total=","",$5); print $5}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat) load=\"$(cut -d' ' -f1-3 /proc/loadavg)\" pkgtemp_mC=$(cat $(grep -l x86_pkg_temp /sys/class/thermal/thermal_zone*/type | sed s/type/temp/))"; }
P0="start $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp)"
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
( while :; do echo "$(cat /sys/devices/system/cpu/cpu6/cpufreq/cpuinfo_avg_freq) $(cat /sys/devices/system/cpu/cpu7/cpufreq/cpuinfo_avg_freq) $(cut -d' ' -f1 /proc/loadavg)"; sleep 2; done ) > "$T/clk.log" 2>/dev/null &
CLK=$!
thr() { for c in 6 7; do echo -n "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count) "; done; }
THR0=$(thr)
GAP0=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
[ "${JFR:-1}" = 1 ] && JOPTS="$JOPTS -XX:FlightRecorderOptions:stackdepth=96 -XX:StartFlightRecording:filename=/out/$TAG-$L-jdk$JDK.jfr,settings=default,jdk.ThreadPark#threshold=1ms,jdk.JavaMonitorEnter#threshold=1ms,jdk.FileForce#threshold=0ms,jdk.FileWrite#threshold=1ms"
$RUN --name $NAME $IMG java -Xms3g -Xmx3g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db /out "$@" "$TAG-$L-jdk$JDK" > "$T/out.log" 2> "$T/err.log" &
wait $!
kill $CLK 2>/dev/null
THR1=$(thr)
GAP1=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
SLEPT=$(awk -v a=$GAP0 -v b=$GAP1 'BEGIN{d=b-a; printf "boottime_minus_monotonic %s -> %s (delta %.3f s)%s", a, b, d, (d>1?" SLEPT-VOID":"")}')
TD=$(echo $THR0 $THR1 | awk '{printf "throttle_delta core6=%d pkg6=%d core7=%d pkg7=%d", $5-$1, $6-$2, $7-$3, $8-$4}')
CK=$(awk '{a+=$1; b+=$2; l+=$3; n++; if(min==""||$1<min)min=$1; if($2<min)min=$2} END{if(n) printf "avgfreq67_mean_mhz=%d/%d avgfreq67_min_mhz=%d load_mean=%.2f samples=%d", a/n/1000, b/n/1000, min/1000, l/n, n}' "$T/clk.log")
echo "# $P0, end $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp) $CK $TD $SLEPT lib=$L ($(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | sed 's/ //g')) jdk=$JDK cpus=6-7 mem=$MEMG xmx=3g jopts=${JOPTS}"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE|WARNING" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-25} | sed 's/^/  [stderr] /'
cp "$T/err.log" "$HUNT/out/$TAG-$L-jdk$JDK.err.log" 2>/dev/null
rm -rf "$T"
