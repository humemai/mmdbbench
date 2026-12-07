#!/usr/bin/env bash
# rr_run.sh JAVA_FILE JDK(25|21) TAG [args...]   -> out/rerun-422a5f6e9c/TAG.txt
# run.sh for the re-run of draft 1 on the CI jars of 422a5f6e9c. Changes from run.sh: cores 4-5 only (run.sh used 0-3),
# compile once per JDK on cores 4-5 (gated like a run), lib fixed to ~/hunt-work/drafts-rerun/lib-422a5f6e9c, deadline
# 15:05Z (no container starts after it), freq and throttle of cpu4-5. Same heap (HEAP, run.sh default 3g; the drafts ran 2g),
# -m 4g --memory-swap 4g, the memory gate memgate.py re-checked every 30 s, and the same per-run record: power profile,
# loadavg, cpuinfo_avg_freq sampled every 2 s while the JVM runs, package temperature, throttle deltas, the container's own
# memory.pressure, host memory pressure and pswpin, and CLOCK_BOOTTIME - CLOCK_MONOTONIC before and after.
set -u
F=$(readlink -f "$1"); JDK=$2; TAG=$3; shift 3; C=$(basename "$F" .java)
HUNT=$(dirname "$(readlink -f "$0")"); LD=~/hunt-work/drafts-rerun/lib-422a5f6e9c
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
OD=$HUNT/out/rerun-422a5f6e9c; OUT=$OD/$TAG.txt; mkdir -p "$OD"
DEADLINE=$(date -u -d '2026-10-04 15:05' +%s)
gate() {
  while ! G=$(python3 $HUNT/memgate.py); do
    echo "$(date -u +%TZ) $G" >> $OD/gate.log
    if [ $(date -u +%s) -ge $DEADLINE ]; then echo "GATE-DEADLINE $TAG not started" | tee -a $OD/gate.log; exit 3; fi
    sleep 30
  done
  if [ $(date -u +%s) -ge $DEADLINE ]; then echo "DEADLINE $TAG not started" | tee -a $OD/gate.log; exit 3; fi
  echo "GATE $(date -u +%TZ) $TAG $G" >> $OD/gate.log
}
CLS=~/hunt-work/drafts-rerun/cls-$C-jdk$JDK; mkdir -p "$CLS"
NAME=conc-$$-$RANDOM
T=$(mktemp -d ~/hunt-work/drafts-rerun/run-XXXXXX); mkdir -p "$T/disk"
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
if [ ! -f "$CLS/$C.class" ] || [ "$F" -nt "$CLS/$C.class" ]; then
  gate
  docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-5 -m 1g --memory-swap 1g -v $(dirname $F):/src:ro -v $CLS:/cls -v $LD:/alib:ro --name $NAME-c eclipse-temurin:$JDK-jdk javac -nowarn -cp '/alib/*' -d /cls /src/$C.java 2>&1 | grep -v '^Note' || true
fi
gate
boot() { python3 -c 'import time; print("%.3f" % (time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()))'; }
TZ_PKG=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type 2>/dev/null)" = x86_pkg_temp ] && echo $z && break; done)
thr() { local s=""; for c in 4 5; do s="$s $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count) $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count)"; done; echo $s; }
P0="$(powerprofilesctl get 2>/dev/null)"; D0="$(date -u +%FT%TZ)"; B0=$(boot); LA0="$(cut -d' ' -f1-3 /proc/loadavg)"
M0=$(awk '/^some/ {sub("total=","",$5); print $5}' /proc/pressure/memory); S0=$(awk '$1=="pswpin" {print $2}' /proc/vmstat)
TEMP0=$(cat $TZ_PKG/temp); THR0=($(thr))
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-5 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v $T:/w -v $CLS:/cls:ro -v $LD:/alib:ro -w /w --name $NAME \
  eclipse-temurin:$JDK-jdk java -Xms${HEAP:-3g} -Xmx${HEAP:-3g} $([ "$JDK" = 25 ] && echo -XX:+UseCompactObjectHeaders) ${JOPTS:-} \
  --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/cls" "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
JPID=$!
( for i in $(seq 1 40); do CID=$(docker ps -q --no-trunc --filter name="^$NAME$" 2>/dev/null); [ -n "$CID" ] && break; sleep 0.25; done
  CG=/sys/fs/cgroup/system.slice/docker-$CID.scope
  while [ -n "$CID" ] && [ -r "$CG/memory.pressure" ]; do
    echo "$(awk '/^some/ {sub("total=","",$5); print $5}' $CG/memory.pressure) $(cat $CG/memory.peak 2>/dev/null)" > "$T/cgp"
    echo "$(date +%s) $(for c in 4 5; do cat /sys/devices/system/cpu/cpu$c/cpufreq/cpuinfo_avg_freq; done | tr '\n' ' ') $(cut -d' ' -f1 /proc/loadavg)" >> "$T/freq"
    sleep 2; done ) &
SPID=$!
wait $JPID; RC=$?
kill $SPID 2>/dev/null; wait $SPID 2>/dev/null
B1=$(boot); TEMP1=$(cat $TZ_PKG/temp); THR1=($(thr)); LA1="$(cut -d' ' -f1-3 /proc/loadavg)"
M1=$(awk '/^some/ {sub("total=","",$5); print $5}' /proc/pressure/memory); S1=$(awk '$1=="pswpin" {print $2}' /proc/vmstat)
{
echo "RUN tag=$TAG class=$C lib=422a5f6e9c-ci jdk=$JDK heap=${HEAP:-3g} jopts=${JOPTS:-} args=$* rc=$RC cpuset=4-5"
echo "POWER start=$P0 at $D0 end=$(powerprofilesctl get 2>/dev/null) at $(date -u +%FT%TZ)"
echo "SLEEPCHECK boottime_minus_monotonic before=$B0 after=$B1 $(python3 -c "print('SLEPT' if abs($B1-$B0)>0.5 else 'no-sleep')")"
echo "LOAD before=$LA0 after=$LA1"
awk 'BEGIN{n=0} {for(i=2;i<=3;i++){s[i]+=$i}; l+=$4; n++} END{if(n) printf "FREQ cpuinfo_avg_freq MHz mean over %d samples (2 s): cpu4=%.0f cpu5=%.0f load1_mean=%.2f\n", n, s[2]/n/1000, s[3]/n/1000, l/n}' "$T/freq" 2>/dev/null
D=""; for k in 0 1; do c=$((4+k)); D="$D cpu$c core+$((THR1[2*k]-THR0[2*k])) pkg+$((THR1[2*k+1]-THR0[2*k+1]))"; done
echo "THERMAL pkg_temp_C before=$((TEMP0/1000)) after=$((TEMP1/1000)) throttle_deltas:$D"
echo "CGPRESS container memory.pressure some_total_us(last 2 s reading) and memory.peak bytes: $(cat $T/cgp 2>/dev/null || echo unread)"
echo "MEMPRESS host some_total_us delta=$((M1 - M0)) pswpin delta=$((S1 - S0))"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
} > "$OUT"
cp "$T/freq" "$OD/$TAG.freq" 2>/dev/null
rm -rf "$T"
echo "done $TAG rc=$RC"
