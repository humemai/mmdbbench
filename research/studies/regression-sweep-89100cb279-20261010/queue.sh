#!/usr/bin/env bash
# queue.sh LISTFILE LIBDIR ARM JDK...: one ./run1.sh per list line per JDK (cores 4-5), output
# out/<dir>/<Class>[.<variant>].<ARM>-<jdk>.{txt,raw,stderr}; existing outputs are skipped. Run under taskset -c 10-11.
# List line: dir | source (relative to repros/) | variant | env assignments (space separated; a comma in JVMFLAGS
# stands for a space) | program args. $MC $BC $TG $A $B $BD in a line are expanded.
set -u
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
LF=$1; LD=$2; ARM=$3; shift 3
MC=$HOME/build-scratch/hunt-plugins/mongo-clib; BC=$HOME/build-scratch/hunt-proto/clientdeps/lib; TG=$HOME/build-scratch/hunt-gremlin/lib-tg
A=verify-9218-20261005; B=verify-9219-9223-20261005; BD=$HOME/bench-data/bigann
mapfile -t LIST < <(grep -v -E '^\s*(#|$)' "$LF")
for JDK in "$@"; do
  for raw in "${LIST[@]}"; do
    eval "e=\"$raw\""
    IFS='|' read -r D SRC VAR ENVS ARGS <<< "$e"
    C=$(basename "$SRC" .java); OD=$S/out/$D; mkdir -p "$OD"
    OB=$OD/$C${VAR:+.$VAR}.$ARM-$JDK
    [ -s "$OB.txt" ] && continue
    # shellcheck disable=SC2086
    env ${ENVS//,/__C__} sh -c 'export JVMFLAGS="$(echo "${JVMFLAGS:-}" | sed "s/__C__/ /g")"; exec "$0" "$@"' "${RUN1:-$S/run1.sh}" "$( [ "${SRC#/}" != "$SRC" ] && echo "$SRC" || echo "$R/$SRC")" "$LD" "$JDK" "$OB" $ARGS
    echo "$(date +%T) $D $C${VAR:+.$VAR} $ARM $JDK rc=$?"
  done
done
echo ALLDONE
