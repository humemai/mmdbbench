#!/usr/bin/env bash
# run.sh SRC_DIR MAIN_CLASS LIB(3360p|path) JDK(25|21) [args...]
# Compiles every *.java in SRC_DIR against LIB + client jars, runs MAIN_CLASS; the ArcadeDB server runs in-process.
# Cores 4-5 ONLY, -m 4g, -Xmx2g. Databases under ~/build-scratch/hunt-acl (real disk). Container names huntacl-*.
S=$(readlink -f "$1"); C=$2; L=$3; JDK=$4; shift 4
case $L in
  3360p) LD=~/build-scratch/hunt-schema/lib-3360p ;;
  9c4e) LD=~/build-scratch/hunt-schema/lib-9c4e ;;
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  b22b) LD=~/build-scratch/hunt-schema/lib-b22b ;;
  *) LD=$L ;;
esac
ls "$LD" | grep -qi 'ha-raft' && { echo "refusing: ha-raft jar in $LD"; exit 2; }
CD=~/build-scratch/hunt-acl/clib
R=~/build-scratch/hunt-acl
T=$(mktemp -d $R/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$S"/*.java "$T/"
NAME=huntacl-run-$$-$RANDOM
cleanup() { docker kill $NAME $NAME-c >/dev/null 2>&1; rm -rf "$T"; }
trap 'cleanup; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-5 -m 4g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG sh -c "javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls /w/*.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout ${TMO:-600} $RUN --network host --name $NAME $IMG java -Xmx2g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/clib/*:/w/cls' "$C" /w/disk "$@" > "$T/out.log" 2> "$T/err.log"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
cleanup
