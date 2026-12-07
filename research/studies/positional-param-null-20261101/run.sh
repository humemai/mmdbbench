#!/usr/bin/env bash
# REMOVE WHEN: README.md here is read and the engine issue or the bindings check it recommends is filed.
# Compiles and runs Repro.java on JDK 21 and 25 (eclipse-temurin:N-jdk) against the engine jars of upstream e353330c5c, one container per JDK.
# Cores CPUS (default 14,15), memory 2 GB, databases and per-JDK logs under OUT (disk, never /tmp). Prints one line per JDK and exits 0 when both have a verdict.
# Environment: JDKS="21 25" CPUS=14,15 LIB=<engine jar dir> OUT=<dir>
# Queue line: posparam-null | 1 | 2 | 3 | 14,15 | bash <this dir>/run.sh > <this dir>/run.log 2>&1
set -u
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
B=$HOME/build-scratch
JDKS=${JDKS:-"21 25"}; CPUS=${CPUS:-14,15}
LIB=${LIB:-$B/jars-e353330c5c/arcadedb-lib}; OUT=${OUT:-$B/positional-param-null-20261101}
mkdir -p "$OUT" || exit 2
ls "$LIB"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "MISSING-JARS no arcadedb-engine jar in $LIB"; exit 2; }
ls "$LIB" | grep -q ha-raft && { echo "MISSING-JARS REFUSING: ha-raft jar on the classpath in $LIB"; exit 2; }
rc=0
for jdk in $JDKS; do
  log=$OUT/jdk$jdk.log; db=db-jdk$jdk
  rm -rf "${OUT:?}/$db" 2> /dev/null
  docker run --rm --cpuset-cpus "$CPUS" -m 2g --memory-swap 2g --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$LIB:/jars:ro" -v "$H:/w:ro" -v "$OUT:/work" -w /tmp "eclipse-temurin:$jdk-jdk" bash -c '
      set -eu
      mkdir -p /tmp/c
      javac -cp "/jars/*" -d /tmp/c /w/Repro.java
      echo "INFO image=$(java -version 2>&1 | head -1) cpus=$(nproc)"
      exec java -Xmx512m --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/jars/*:/tmp/c" Repro "/work/$1"
    ' rc "$db" > "$log" 2>&1
  crc=$?
  line=$(grep -E '^RESULT posparam ' "$log" | tail -n 1)
  if [ -z "$line" ]; then line="NO-RESULT rc=$crc tail: $(tail -n 3 "$log" | tr '\n' ' ' | cut -c1-300)"; rc=1; else rm -rf "${OUT:?}/$db"; fi
  echo "jdk$jdk: $line"
done
echo "---- per-case lines (jdk21 then jdk25) ----"
for jdk in $JDKS; do echo "== jdk$jdk"; grep -E '^(INFO|SEED|WRITE|READ)' "$OUT/jdk$jdk.log"; done
exit $rc
