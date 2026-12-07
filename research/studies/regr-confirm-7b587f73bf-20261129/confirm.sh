#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. confirm.sh OUT PROG.java JDK ROUNDS label=LIBDIR [label=LIBDIR ...]
# Targeted confirmation / bisect with the sweep's machinery: the shared timed lock and gates of night_lib.sh, run1.sh containers on
# cores 6,7 at nice 0 (-Xmx2g, cap 3g), rounds 0..ROUNDS (round 0 is warm-up for the page cache), arm order reversed on odd rounds.
# Each run leaves OUT/<label>.<round>.{txt,raw,stderr,meta}; a finished run is skipped, nothing is deleted. Score with score_confirm.py.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H")
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 4 * 3600 ))}
. "$R/laptop-night-queue-20261022/night_lib.sh"
SW=$R/regression-sweep-66e6cadca0-20261021
O=$1; PROG=$(readlink -f "$2"); JDK=$3; ROUNDS=$4; shift 4
ARMS=("$@")
mkdir -p "$O"
for a in "${ARMS[@]}"; do [ -d "${a#*=}" ] || { echo "no library dir for $a"; exit 2; }; done
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu6/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu7/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat "$NIGHT_THERMAL") / 1000 )); }
fails=0
for k in $(seq 0 "$ROUNDS"); do
  night_take || { echo "deadline reached before round $k"; exit 75; }
  order=("${ARMS[@]}")
  if [ $((k % 2)) = 1 ]; then order=(); for a in "${ARMS[@]}"; do order=("$a" "${order[@]}"); done; fi
  for a in "${order[@]}"; do
    label=${a%%=*}; lib=${a#*=}; f=$O/$label.$k
    [ -s "$f.meta" ] && continue
    night_gate || { echo "gate gave up: $label round $k"; continue; }
    t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
    # shellcheck disable=SC2086
    CORES=6-7 NICE=0 XMX=2g MEM=3g TMO=${TMO:-900} GATE_WAIT=1800 "$SW/run1.sh" "$PROG" "$lib" "$JDK" "$f" ${PARGS:-} > /dev/null 2>&1
    rc=$?
    if [ $rc = 0 ]; then
      echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
      echo "$(date +%T) $label round $k done"
    else
      fails=$((fails + 1)); echo "$(date +%T) $label round $k FAILED rc=$rc (see $f.raw)"
      [ $fails -ge 3 ] && { night_release; echo "3 failed runs: stop"; exit 1; }
    fi
  done
  night_release
done
echo "ALLDONE $O"
