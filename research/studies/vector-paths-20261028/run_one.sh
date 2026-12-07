#!/usr/bin/env bash
# REMOVE WHEN: the vector-paths-20261028 study is reported or dropped. run_one.sh UNIT SHAPE: ONE fresh JVM (docker, JDK 25) running PathsBench run for one shape of one unit against the prebuilt $PREP, pinned to $CPUS (default 6,7).
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller on 6,7 and exports CS_FROM_RUN_AB=1; on 6,7 this script refuses without it (exit 4). Env: CPUS, NQ, WARM, WARMS, EF, JVMFLAGS (env.sh), NAME (container name).
# stdout = FIG / RESULT / CHECK / INFO lines.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; UNIT=$1; SHAPE=$2; RSHAPE=${SHAPE%-z}; CPUS=${CPUS:-6,7}   # SHAPE java-api-z / java-allow-z = the A/A arm (README 2026-11-06): the JVM runs RSHAPE, the output lines CHECK ok and INFO are renamed back to SHAPE below
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock, night_take): refusing" >&2; exit 4; }
[ -s "$PREP/prep.txt" ] && [ -d "$CLS" ] || { echo "run_one.sh: $PREP is not prepared (prep.sh)" >&2; exit 3; }
T=$(tval "$UNIT"); [ -n "$T" ] || { echo "bad unit $UNIT" >&2; exit 2; }
NAME=${NAME:-nightq-vpaths-$$}; cur=$NAME; trap 'docker kill "$cur" > /dev/null 2>&1; exit 143' TERM INT
docker run --rm --name "$NAME" --cpuset-cpus "$CPUS" -m 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$JARS:/jars:ro" -v "$DATA:/data:ro" -v "$PREP:/prep" -v "$CLS:/cls:ro" "$IMG" nice -n 0 \
  java $JVMFLAGS -cp '/jars/*:/cls' PathsBench run /prep /data "$UNIT" "$RSHAPE" "$T" "$NQ" "$WARM" "$WARMS" "$EF" < /dev/null 2>&1 \
  | tr '\r' '\n' | grep -a -E "^(FIG|RESULT|CHECK|INFO )|^Exception|^[A-Za-z.]*(Error|Exception)|^\sat " | sed -E -e "s/^(CHECK ok |INFO )$UNIT\.$RSHAPE( |\$)/\1$UNIT.$SHAPE\2/" -e "s/^(RESULT unit $UNIT shape )$RSHAPE /\1$SHAPE /" | cut -c1-900
exit "${PIPESTATUS[0]}"
