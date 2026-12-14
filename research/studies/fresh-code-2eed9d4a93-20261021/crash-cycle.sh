#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# cycle.sh WL THREADS FLUSH(0|1|2|default) JDK(25|21) TAG [KILL_MIN KILL_MAX]   (env GAV=ASYNCHRONOUS|SYNCHRONOUS|none, PROG=Crash, SHARDS=2)
# One crash cycle: fresh data dir, write in a container (cores 12-13, -m 5g), docker kill -s KILL a random KILL_MIN..KILL_MAX seconds after READY, verify in a second container.
# Output: out/TAG.txt (verify output, last line RESULT ...). Data dir: ~/build-scratch/crash-consistency/TAG (removed afterwards unless KEEP=1).
S=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/crash-consistency-20261017; O=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/fresh-code-2eed9d4a93-20261021; WL=$1; NT=$2; FL=$3; JDK=$4; TAG=$5; KMIN=${6:-4}; KMAX=${7:-14}
LIB=${LIB:-$HOME/build-scratch/jars-8bebc13f6b/arcadedb-lib}; PROG=${PROG:-Crash}
D=$HOME/build-scratch/crash-consistency/$TAG; rm -rf "$D"; mkdir -p "$D" "$O/out"
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
FLAG=""; [ "$FL" != default ] && FLAG="-Darcadedb.txWalFlush=$FL"
JVM="java -Xmx3g $EXTRA $FLAG -Dshards=${SHARDS:-2} ${XJ:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp /alib/*:/cls $PROG"
RUN=(--cpuset-cpus 12-13 -m 5g --memory-swap 5g --user "$(id -u):$(id -g)" -e HOME=/tmp -e GAV="${GAV:-none}" -e LOGSYNC="${LOGSYNC:-1}" -e BIG="${BIG:-1}" -e VINS="${VINS:-0.6}" -e VCOMPACT="${VCOMPACT:-0}" -v "$S/${CLS:-cls}:/cls:ro" -v "$LIB:/alib:ro" -v "$D:/d" -w /d)
N=cc-$TAG; docker rm -f -v "$N" >/dev/null 2>&1
nice -n 10 taskset -c 12-13 docker run -d --name "$N" "${RUN[@]}" eclipse-temurin:$JDK-jdk sh -c "exec nice -n 10 $JVM write $WL $NT /d" >/dev/null
for i in $(seq 1 360); do [ -e "$D/READY" ] && break; sleep 0.5; done
K=$((KMIN + RANDOM % (KMAX - KMIN + 1))); sleep "$K.$((RANDOM % 10))"
if [ -n "${CLEAN:-}" ]; then touch "$D/STOP"; else docker kill --signal KILL "$N" >/dev/null 2>&1; fi; docker wait "$N" >/dev/null 2>&1; docker logs "$N" > "$O/out/$TAG.write.log" 2>&1; docker rm -f -v "$N" >/dev/null 2>&1
LOGSZ=$(cat "$D"/log/*.log 2>/dev/null | grep -c '^C ')
{ echo "# $WL threads=$NT flush=$FL jdk=$JDK killed ${K}s after READY, committed txs logged: $LOGSZ";
  nice -n 10 taskset -c 12-13 timeout 900 docker run --rm --name "$N-v" "${RUN[@]}" eclipse-temurin:$JDK-jdk sh -c "exec nice -n 10 java -Xmx3g $EXTRA ${XJ:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/cls' $PROG verify $WL $NT /d" 2>&1 | grep -v -E "^WARNING|^SEVERE|^INFO|^[A-Z][a-z]{2} [0-9]+, " ; } > "$O/out/$TAG.txt"
[ "${KEEP:-0}" = 1 ] || rm -rf "$D"
grep -E '^RESULT' "$O/out/$TAG.txt" | cut -c1-300 | sed "s/^/$TAG: /"
