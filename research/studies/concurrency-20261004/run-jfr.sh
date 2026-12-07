#!/usr/bin/env bash
# run-jfr.sh: run.sh plus a copy of any /w/*.jfr into out/jfr/ (for the stall probe).
# run.sh JAVA_FILE LIB(98a1|0bb7|path) JDK(25|21) TAG [args...]   -> out/TAG.txt
# Adapted from perf-profile-scaling-20261004/run.sh. Changes: cpuset 0-3 (the P cores), -m 4g --memory-swap 4g,
# heap ${HEAP:-3g}; databases under ~/hunt-work/concurrency-20261004; a memory gate (memgate.py) re-checked every
# minute before the container starts, with a deadline (14:45Z, the quiet window); compile on cores 12-15 before the
# gate; per-run record: power profile, loadavg, cpuinfo_avg_freq of cpu0-3 sampled every 2 s while the JVM runs,
# package temperature, core/package throttle deltas of cpu0-3, the container's own memory.pressure, host memory
# pressure and pswpin, and CLOCK_BOOTTIME - CLOCK_MONOTONIC before and after (a change = the laptop slept).
set -u
F=$(readlink -f "$1"); L=$2; JDK=$3; TAG=$4; shift 4; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")")
case $L in
  98a1) LD=~/build-scratch/hunt-schema/lib-98a1 ;;
  0bb7) LD=~/hunt-work/verify-8992-8995/lib-0bb737d458 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
OUT=$HUNT/out/$TAG.txt
DEADLINE=$(date -u -d '14:45' +%s)
# compile (cores 12-15, outside the gate's timed window)
T=$(mktemp -d ~/hunt-work/concurrency-20261004/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=conc-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 0-3   -m 1g --memory-swap 1g -v $T:/w -v $LD:/alib:ro -w /w --name $NAME-c eclipse-temurin:$JDK-jdk javac -nowarn -cp '/alib/*' -d /w/cls $C.java 2>&1 | grep -v '^Note' || true
# memory gate
while ! G=$(python3 $HUNT/memgate.py); do
  echo "$(date -u +%TZ) $G" >> $HUNT/out/gate.log
  if [ $(date -u +%s) -ge $DEADLINE ]; then echo "GATE-DEADLINE $TAG not started" | tee -a $HUNT/out/gate.log; rm -rf "$T"; exit 3; fi
  sleep 60
done
if [ $(date -u +%s) -ge $DEADLINE ]; then echo "DEADLINE $TAG not started" | tee -a $HUNT/out/gate.log; rm -rf "$T"; exit 3; fi
boot() { python3 -c 'import time; print("%.3f" % (time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()))'; }
TZ_PKG=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type 2>/dev/null)" = x86_pkg_temp ] && echo $z && break; done)
thr() { local s=""; for c in 0 1 2 3; do s="$s $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count)"; done; echo $s; }
P0="$(powerprofilesctl get 2>/dev/null)"; D0="$(date -u +%FT%TZ)"; B0=$(boot); LA0="$(cut -d' ' -f1-3 /proc/loadavg)"
M0=$(awk '/^some/ {sub("total=","",$5); print $5}' /proc/pressure/memory); S0=$(awk '$1=="pswpin" {print $2}' /proc/vmstat)
TEMP0=$(cat $TZ_PKG/temp); THR0=($(thr))
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 0-3 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -w /w --name $NAME \
  eclipse-temurin:$JDK-jdk java -Xms${HEAP:-3g} -Xmx${HEAP:-3g} $([ "$JDK" = 25 ] && echo -XX:+UseCompactObjectHeaders) ${JOPTS:-} \
  --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
JPID=$!
( for i in $(seq 1 40); do CID=$(docker ps -q --no-trunc --filter name="^$NAME$" 2>/dev/null); [ -n "$CID" ] && break; sleep 0.25; done
  CG=/sys/fs/cgroup/system.slice/docker-$CID.scope
  while [ -n "$CID" ] && [ -r "$CG/memory.pressure" ]; do
    echo "$(awk '/^some/ {sub("total=","",$5); print $5}' $CG/memory.pressure) $(cat $CG/memory.peak 2>/dev/null)" > "$T/cgp"
    echo "$(date +%s) $(for c in 0 1 2 3; do cat /sys/devices/system/cpu/cpu$c/cpufreq/cpuinfo_avg_freq; done | tr '\n' ' ') $(cut -d' ' -f1 /proc/loadavg)" >> "$T/freq"
    sleep 2; done ) &
SPID=$!
wait $JPID; RC=$?
kill $SPID 2>/dev/null; wait $SPID 2>/dev/null
B1=$(boot); TEMP1=$(cat $TZ_PKG/temp); THR1=($(thr)); LA1="$(cut -d' ' -f1-3 /proc/loadavg)"
M1=$(awk '/^some/ {sub("total=","",$5); print $5}' /proc/pressure/memory); S1=$(awk '$1=="pswpin" {print $2}' /proc/vmstat)
{
echo "RUN tag=$TAG class=$C lib=$L jdk=$JDK heap=${HEAP:-3g} jopts=${JOPTS:-} args=$* rc=$RC cpuset=0-3"
echo "POWER start=$P0 at $D0 end=$(powerprofilesctl get 2>/dev/null) at $(date -u +%FT%TZ)"
echo "SLEEPCHECK boottime_minus_monotonic before=$B0 after=$B1 $(python3 -c "print('SLEPT' if abs($B1-$B0)>0.5 else 'no-sleep')")"
echo "LOAD before=$LA0 after=$LA1"
awk 'BEGIN{n=0} {for(i=2;i<=5;i++){s[i]+=$i}; l+=$6; n++} END{if(n) printf "FREQ cpuinfo_avg_freq MHz mean over %d samples (2 s): cpu0=%.0f cpu1=%.0f cpu2=%.0f cpu3=%.0f load1_mean=%.2f\n", n, s[2]/n/1000, s[3]/n/1000, s[4]/n/1000, s[5]/n/1000, l/n}' "$T/freq" 2>/dev/null
D=""; for c in 0 1 2 3; do D="$D cpu$c core+$((THR1[2*c]-THR0[2*c])) pkg+$((THR1[2*c+1]-THR0[2*c+1]))"; done
echo "THERMAL pkg_temp_C before=$((TEMP0/1000)) after=$((TEMP1/1000)) throttle_deltas:$D"
echo "CGPRESS container memory.pressure some_total_us(last 2 s reading) and memory.peak bytes: $(cat $T/cgp 2>/dev/null || echo unread)"
echo "MEMPRESS host some_total_us delta=$((M1 - M0)) pswpin delta=$((S1 - S0))"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
} > "$OUT"
cp "$T/freq" "$HUNT/out/$TAG.freq" 2>/dev/null
cp "$T"/*.jfr "$HUNT/out/jfr/" 2>/dev/null; rm -rf "$T"
echo "done $TAG rc=$RC"
