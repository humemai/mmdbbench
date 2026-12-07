#!/usr/bin/env bash
# run.sh JARS_DIR TAG [N] [DIM]: PlainList on JDK 25 (docker eclipse-temurin:25-jdk, cores 4,5, -m 2g, -Xmx1g), default N=1000 per group x 64 dims.
# Output out/TAG.txt (INFO/CHECK/RESULT lines) and out/TAG.log (raw, with the engine's SEVERE lines). A behaviour check, untimed. MEASURE 1.
# Exit 0 whatever the CHECKs say when the run produced its RESULT line (both answers are findings); 1 only for an empty run.
set -u
J=$1; T=$2; N=${3:-1000}; DIM=${4:-64}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
JOPTS="--add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
docker run --rm --cpuset-cpus 4,5 -m 2g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/PlainList.java && java -Xmx1g $JOPTS -cp '/jars/*:/tmp/c' PlainList /tmp/db $N $DIM" > "$O/$T.log" 2>&1
{ echo "=== plain list tag $T $(date -u +%FT%TZ) N=$N DIM=$DIM jars=$J"; grep -ac 'SEVER' "$O/$T.log" | sed 's/^/SEVERE lines: /'
  grep -aoE '(INFO stored|CHECK|RESULT fails).*' "$O/$T.log"; } > "$O/$T.txt"
grep -aq 'RESULT fails=' "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }
