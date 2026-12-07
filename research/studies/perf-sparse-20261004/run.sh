#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(oct|98a1|path) JDK(25|21) [args after dbPath and dataDir...]
# Copied from perf-docs-ingest-20261004/run.sh. Changed: container prefix perfsparse-, scratch under
# ~/hunt-work/sparse-20261004 (ext4, never /tmp), the BigANN data mounted read-only at /data, the per-run stamp
# also records the clocks of cores 4-5, the load average, the package temperature, and the core and package
# throttle-count deltas of cores 4-5 over the JVM (added 08:10Z at the coordinator's request), the growth of
# CLOCK_BOOTTIME minus CLOCK_MONOTONIC over the JVM (above 1 s means the laptop slept: the run is void; added 09:21Z), and the run waits until MemAvailable minus the
# container limit is at least 8 GB (re-checks every minute).
# Compiles one Java file against LIB and runs its class with /w/disk/db and /data as its first two args.
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")")
case $L in
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  98a1) LD=~/build-scratch/hunt-schema/lib-98a1 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
MEMG=${MEM:-4g}; MEMKB=$(( ${MEMG%g} * 1024 * 1024 ))
while :; do
  AV=$(awk '/^MemAvailable/{print $2}' /proc/meminfo)
  [ $(( AV - MEMKB )) -ge $(( 8 * 1024 * 1024 )) ] && break
  echo "# $(date -u +%TZ) waiting: MemAvailable $((AV/1024)) MiB minus $MEMG is below 8 GiB" >&2; sleep 60
done
mkdir -p ~/hunt-work/sparse-20261004/runs "$HUNT/out/jfr"
T=$(mktemp -d ~/hunt-work/sparse-20261004/runs/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=perfsparse-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-5} -m $MEMG --memory-swap $MEMG -e HOME=/w -e TZ=UTC -e OUT_TAG -e SPARSE_META -v $T:/w -v $LD:/alib:ro -v $HOME/bench-data/bigann:/data:ro -v $HUNT/out/jfr:/out -w /w ${DOCKER_EXTRA}"; IMG=eclipse-temurin:$JDK-jdk
mp() { echo "memstall_total_us=$(awk '/^some/{sub("total=","",$5); print $5}' /proc/pressure/memory) pswpin=$(awk '/^pswpin/{print $2}' /proc/vmstat) load=\"$(cut -d' ' -f1-3 /proc/loadavg)\" mhz4=$(( $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) / 1000 )) mhz5=$(( $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq) / 1000 )) pkgtemp_mC=$(cat $(grep -l x86_pkg_temp /sys/class/thermal/thermal_zone*/type | sed s/type/temp/))"; }
P0="start $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp)"
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
# a clock sample of cores 4-5 every 5 s while the JVM runs, summarized in the stamp
( while :; do echo "$(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu5/cpufreq/scaling_cur_freq)"; sleep 5; done ) > "$T/clk.log" 2>/dev/null &
CLK=$!
thr() { for c in 4 5; do echo -n "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count) "; done; }
THR0=$(thr)
GAP0=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
$RUN --name $NAME $IMG java -Xms${XMX:-2g} -Xmx${XMX:-2g} $EXTRA -XX:FlightRecorderOptions:stackdepth=64 ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db /data "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
kill $CLK 2>/dev/null
THR1=$(thr)
GAP1=$(python3 -c 'import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME)-time.monotonic(),3))')
SLEPT=$(awk -v a=$GAP0 -v b=$GAP1 'BEGIN{d=b-a; printf "suspend_gap_delta_s=%.3f%s", d, (d>1?" SLEPT-VOID":"")}')
TD=$(echo $THR0 $THR1 | awk '{printf "throttle_delta core4=%d pkg4=%d core5=%d pkg5=%d", $5-$1, $6-$2, $7-$3, $8-$4}')
CK=$(awk '{a+=$1; b+=$2; n++; if(min==""||$1<min)min=$1; if($2<min)min=$2} END{if(n) printf "clk45_mean_mhz=%d/%d clk45_min_mhz=%d n=%d", a/n/1000, b/n/1000, min/1000, n}' "$T/clk.log")
echo "# $P0, end $(date -u +%FT%TZ) powerprofile=$(powerprofilesctl get 2>/dev/null) $(mp) $CK $TD $SLEPT lib=$L ($(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | sed 's/ //g')) jdk=$JDK cpus=${CPUS:-4-5} mem=$MEMG xmx=${XMX:-2g} jopts=${JOPTS} meta=${SPARSE_META}"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
rm -rf "$T"
