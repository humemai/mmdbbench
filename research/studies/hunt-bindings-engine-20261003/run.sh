#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(cecb|oct|2691|path) JDK(25|21) [args...]
# Compiles one Java file against LIB and runs its class in one container; first arg to main is the db path /w/disk/db.
# Adapted from hunt-schema-20261003/run.sh: cores 12-15, 6g container, -Xmx3g, containers named huntbj-*, databases under
# ~/build-scratch/hunt-bindings-java (real disk). Refuses a classpath with an ha-raft jar (it carries its own engine). TZ=UTC.
# stdout of the program goes to stdout of this script; stderr goes to $ERRFILE if set (else it is dropped).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  cecb) LD=~/build-scratch/hunt-schema/lib-cecb ;;
  oct) LD=~/build-scratch/hunt-schema/lib-oct ;;
  fix) LD=~/build-scratch/hunt-bindings-java/lib-fix ;;
  2691) LD=~/build-scratch/hunt-schema/lib-2691 ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
T=$(mktemp -d ~/build-scratch/hunt-bindings-java/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntbj-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; docker kill $NAME-c >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 6g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN --name $NAME $IMG java -Xmx3g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" > "$T/out.log" 2> "$T/err.log" &
wait $!
cat "$T/out.log"
[ -n "$ERRFILE" ] && cp "$T/err.log" "$ERRFILE"
rm -rf "$T"
