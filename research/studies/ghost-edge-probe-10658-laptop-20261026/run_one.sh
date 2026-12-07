#!/usr/bin/env bash
# REMOVE WHEN: the ghost-edge-probe-10658-laptop study is finished (README in this folder).
# run_one.sh ARM WL: ONE fresh JVM (docker eclipse-temurin:25-jdk through the sweeps' run1.sh: javac + java, container -m 3g, -Xmx2g, G1 default, cores $CORES) of GhostProbe.java on the library of ARM
# (A and Z: gp-lib/A, B: gp-lib/B; env.sh). Prints the program's INFO/RESULT/ANSWER/REF/FAIL/CHECK lines and run1.sh's '#' header lines on stdout.
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6-7 this script refuses to start without it (exit 4).
# Env: CORES (default 6-7; dry runs 14-15), NICE (0 timed; dry runs 19), AM_N / DN_N / WARM_S / TIME_S (dry runs: smaller shapes, see env.sh), XMX / MEM (default 2g / 3g).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; CORES=${CORES:-6-7}
[ "$CORES" = 6-7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6-7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
LIB=$(lib_of_arm "$ARM"); [ -d "$LIB" ] || { echo "no library for arm $ARM ($LIB): run build.sh" >&2; exit 2; }
mkdir -p "$WORK/out"; OB=$WORK/out/$WL.$ARM.$$; s=$SECONDS
# shellcheck disable=SC2046
( export CORES NICE=${NICE:-0} XMX=${XMX:-2g} MEM=${MEM:-3g} TMO=${TMO:-3000} GATE_WAIT=${GATE_WAIT:-1800} JVMFLAGS=""
  "$RUN1" "$PROG" "$LIB" "$JAVA_IMAGE_JDK" "$OB" $(args_of "$WL") > /dev/null 2>&1 )
grep -a -E '^(#|INFO|RESULT|CHECK|ANSWER|REF|FAIL)' "$OB.txt" 2> /dev/null
echo "# run_seconds $((SECONDS - s)) arm $ARM wl $WL"
grep -a -q "^CHECK ok $WL" "$OB.txt" 2> /dev/null || { echo "# raw tail:"; tail -n 25 "$OB.raw" 2> /dev/null | cut -c1-300 | sed 's/^/# /'; }
rm -f "$OB".txt "$OB".raw "$OB".stderr
