#!/usr/bin/env bash
# run.sh JAVA_FILE LIB(b22b|cecb|2691|path) JDK(25|21) [args...]
# Compiles one Java file against LIB + client jars and runs it; the ArcadeDB server runs in-process.
# SIDE=redis|mongo starts a real redis:7 / mongo:7 container (huntplug-side-*) on a free localhost port,
# passed as the 2nd program argument (after the database root). The java container uses --network host.
# Cores 8-11 ONLY, -m 8g, -Xmx4g. Databases under ~/build-scratch/hunt-plugins (real disk).
F=$(readlink -f "$1"); L=$2; JDK=$3; shift 3; C=$(basename "$F" .java)
case $L in
  b22b) LD=~/build-scratch/hunt-schema/lib-b22b ;;
  cecb) LD=~/build-scratch/hunt-schema/lib-cecb ;;
  2691) LD=~/build-scratch/hunt-schema/lib-2691 ;;
  *) LD=$L ;;
esac
ls "$LD" | grep -qi 'ha-raft' && { echo "refusing: ha-raft jar in $LD"; exit 2; }
CD=~/build-scratch/hunt-plugins/mongo-clib
R=~/build-scratch/hunt-plugins
T=$(mktemp -d $R/run-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
NAME=huntplug-run-$$-$RANDOM
SPORT=$((20000 + RANDOM % 20000))
cleanup() { docker kill $NAME $NAME-c $NAME-side >/dev/null 2>&1; rm -rf "$T"; }
trap 'cleanup; exit 124' TERM INT
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 8-11 -m 8g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
$RUN --name $NAME-c $IMG javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
if [ -n "$SIDE" ]; then
  case $SIDE in redis) SI=redis:7; SPI=6379 ;; mongo) SI=mongo:7; SPI=27017 ;; esac
  docker run -d --rm --name $NAME-side --cpuset-cpus 8-11 -m 2g -p 127.0.0.1:$SPORT:$SPI $SI >/dev/null
  for i in $(seq 1 60); do (exec 3<>/dev/tcp/127.0.0.1/$SPORT) 2>/dev/null && break; sleep 0.5; done
  sleep 2
fi
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout ${TMO:-600} $RUN --network host --name $NAME $IMG java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/clib/*:/w/cls' "$C" /w/disk ${SIDE:+$SPORT} "$@" > "$T/out.log" 2> "$T/err.log"
cat "$T/out.log"
grep -E "Exception|Error|SEVERE" "$T/err.log" | head -${ERRLINES:-15} | sed 's/^/  [stderr] /'
[ -n "$LOG" ] && cat "$T/out.log" "$T/err.log" > "$LOG"
cleanup
