#!/usr/bin/env bash
# oracle.sh JAVA_FILE OUT_BASE: run a Mongo repro against a real mongo:7 (the control), Temurin 25, same caps as run1.sh.
# mongod runs in its own container (cores 12-15, -m 1g --memory-swap 1g); the java container joins its network namespace,
# so the repro reaches it on 127.0.0.1:27017 (passed as the second program argument, as in the filed repros).
# Before the two containers: MemAvailable - 4 GB must be >= 8 GB, else wait and re-check every minute.
set -u
F=$(readlink -f "$1"); OB=$2; C=$(basename "$F" .java)
LD=$HOME/hunt-work/verify-batch3/lib-2e09816904; CD=$HOME/build-scratch/hunt-plugins/mongo-clib
while :; do av=$(awk '/^MemAvailable/{print $2}' /proc/meminfo); [ $(( av - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ] && break; echo "memgate: ${av} kB, waiting" >&2; sleep 60; done
T=$(mktemp -d "$HOME/hunt-work/verify-batch3/runs/o-XXXXXX"); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
M=vb3-mongo-$$-$RANDOM; NAME=$M-j
cleanup() { docker kill $M $NAME $NAME-c >/dev/null 2>&1; rm -rf "$T"; }
trap 'cleanup; exit 124' TERM INT
docker run -d --rm --name $M --cpuset-cpus 12-15 -m 1g --memory-swap 1g mongo:7 >/dev/null
MIMG=$(docker image inspect mongo:7 --format '{{.Id}}' | cut -c8-19)
ok=0; for i in $(seq 1 60); do docker exec $M mongosh --quiet --eval 'db.runCommand({ping:1}).ok' 2>/dev/null | grep -q 1 && { ok=1; break; }; sleep 1; done
[ $ok = 1 ] || { echo "mongod did not answer in 60 s"; cleanup; exit 3; }
MV=$(docker exec $M mongod --version | head -1)
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 3g --memory-swap 3g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"
$RUN --name $NAME-c eclipse-temurin:25-jdk javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls "$C.java" > "$T/javac.log" 2>&1
$RUN --network container:$M --name $NAME eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders -cp '/alib/*:/clib/*:/w/cls' "$C" /w/disk/db 27017 > "$T/out.log" 2> "$T/err.log"
RC=$?
{ echo "# oracle: mongo:7 ($MIMG, $MV) | source: $(basename "$F") sha256 $(sha256sum "$F" | cut -c1-16)"; echo "# exit $RC"; cat "$T/out.log"; } > "$OB.txt"
{ echo "## javac"; cat "$T/javac.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
cleanup
exit $RC
