#!/usr/bin/env bash
# quiet-run.sh JAVA_FILE LIB JDK [args...]: one run of perf-profile-scaling-20261004/run.sh on P cores 2-3 (CPUS=2-3,
# MEM/HEAP/PATCH passed through from the environment), wrapped with what run.sh does not record for that cpuset:
# the suspend offset (CLOCK_BOOTTIME - CLOCK_MONOTONIC) before and after, cores 2-3 cpuinfo_avg_freq and the package
# temperature sampled once a second, the throttle counters of cores 2 and 3, load average, and every running
# container whose cpuset is not 2-3 (a foreign job) at the start and the end. run.sh's own THERMAL line reads cores
# 10-11 (its default cpuset) and is superseded by QTHERMAL here.
RUNSH=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-profile-scaling-20261004/run.sh
TZ_PKG=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type 2>/dev/null)" = x86_pkg_temp ] && echo $z && break; done)
slp() { python3 -c 'import time; print("%.3f" % (time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()))'; }
thr() { for c in 2 3; do printf "%s %s " "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_count)" "$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/package_throttle_count)"; done; }
foreign() { for n in $(docker ps --format '{{.Names}}'); do c=$(docker inspect --format '{{.HostConfig.CpusetCpus}}' "$n" 2>/dev/null); [ "$c" = 2-3 ] || printf "%s@%s " "$n" "$c"; done; }
F0=$(foreign); SL0=$(slp); LOAD0=$(cut -d' ' -f1-3 /proc/loadavg); T0=$(date +%s.%N)
TEMP0=$(cat $TZ_PKG/temp); read -r C2A P2A C3A P3A <<< "$(thr)"
SAMP=$(mktemp); ( while :; do echo "$(cat /sys/devices/system/cpu/cpu2/cpufreq/cpuinfo_avg_freq) $(cat /sys/devices/system/cpu/cpu3/cpufreq/cpuinfo_avg_freq) $(cat $TZ_PKG/temp)"; sleep 1; done > "$SAMP" ) &
SPID=$!
trap 'kill $SPID 2>/dev/null; rm -f "$SAMP"' EXIT
OUT=$(CPUS=2-3 "$RUNSH" "$@" 2>&1)
kill $SPID 2>/dev/null; wait $SPID 2>/dev/null
T1=$(date +%s.%N); SL1=$(slp); LOAD1=$(cut -d' ' -f1-3 /proc/loadavg); read -r C2B P2B C3B P3B <<< "$(thr)"; F1=$(foreign)
echo "QSLEEP boottime_minus_monotonic_s before=$SL0 after=$SL1 delta=$(python3 -c "print('%.3f' % ($SL1 - $SL0))")"
echo "QWALL wall_s=$(python3 -c "print('%.2f' % ($T1 - $T0))")"
echo "QFREQ $(awk '{a+=$1; b+=$2; n++; if(min1==""||$1<min1)min1=$1; if(min2==""||$2<min2)min2=$2} END {if(n) printf "cpu2_avg_mhz=%.0f cpu3_avg_mhz=%.0f cpu2_min_mhz=%.0f cpu3_min_mhz=%.0f samples=%d", a/n/1000, b/n/1000, min1/1000, min2/1000, n}' "$SAMP")"
echo "QTHERMAL pkg_temp_mC before=$TEMP0 after=$(cat $TZ_PKG/temp) $(awk '{if($3>m)m=$3} END {printf "max_during=%d", m}' "$SAMP") cpu2_core_throttle_delta=$((C2B - C2A)) cpu2_package_throttle_delta=$((P2B - P2A)) cpu3_core_throttle_delta=$((C3B - C3A)) cpu3_package_throttle_delta=$((P3B - P3A))"
echo "QLOAD before=$LOAD0 after=$LOAD1"
echo "QFOREIGN start=[${F0}] end=[${F1}]"
echo "$OUT"
