#!/usr/bin/env bash
# run-halt.sh LIB(main|oct) JDK(25|21) REPS: GraphBatchCallerTxHalt, REPS rounds of (write batch, check, write plain, check), each JVM
# a fresh container on cores 6-7 (-m 4g --memory-swap 4g, -Xmx2g) under the cores-6-7 flock and the memory gate, as run.sh.
L=$1; JDK=$2; REPS=${3:-5}; HUNT=$(dirname "$(readlink -f "$0")"); C=GraphBatchCallerTxHalt
case $L in oct) LD=~/build-scratch/hunt-schema/lib-oct ;; main) LD=~/build-scratch/lib-1addb51950 ;; *) LD=$L ;; esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar on classpath in $LD"; exit 2; fi
exec 9>~/hunt-work/vector-under-load-20261005/cores67.lock; flock 9
"$HUNT/../vector-under-load-20261005/gate.sh" 4 >&2
mkdir -p ~/hunt-work/graphbatch-caller-tx-20261005
T=$(mktemp -d ~/hunt-work/graphbatch-caller-tx-20261005/halt-XXXXXX); mkdir -p "$T/cls" "$T/disk"; cp "$HUNT/src/$C.java" "$T/"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 6-7 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v $T:/w -v $LD:/alib:ro -w /w"; IMG=eclipse-temurin:$JDK-jdk
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
echo "# $(date -u +%FT%TZ) lib=$L ($(unzip -p $LD/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber | sed 's/ //g')) jdk=$JDK cpus=6-7 mem=4g"
$RUN $IMG javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note'
J="$RUN $IMG java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp /alib/*:/w/cls $C /w/disk/db"
for r in $(seq 1 $REPS); do
  for mode in batch plain; do
    echo "round $r $mode:"; $J write $mode 2>/dev/null | sed 's/^/  /'; echo "  write exit code ${PIPESTATUS[0]}"
    $J check 2>&1 | grep -E "after the halt|Exception" | sed 's/^/  /'
  done
done
rm -rf "$T"
