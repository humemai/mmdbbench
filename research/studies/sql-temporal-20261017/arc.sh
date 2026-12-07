#!/usr/bin/env bash
# REMOVE WHEN: the sql-temporal candidates are filed or dropped.
# arc.sh VARIANT DB DATA QUERIES OUT  (paths relative to this folder, mounted at /w).  env: LIB (jar dir), JDK (25|21), NAME (container name, prefix std-)
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/sql-temporal; mkdir -p "$S/work"
JDKV=${JDK:-25}; mkdir -p "$S/cls$JDKV"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}
D=(docker run --rm --name "${NAME:-std-tmp-$$}" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v "$F:/w" -v "$S:/s" -v "$S/cls$JDKV:/w/cls" -v "$LIB:/alib:ro" -w /w)
IMG=eclipse-temurin:$JDKV-jdk
[ "$JDKV" = 25 ] && FL="-XX:+UseCompactObjectHeaders" || FL=""
"${D[@]}" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Tmp.java 2>&1 | grep -v '^Note' || true
exec "${D[@]}" "$IMG" java $FL -Xmx2g -Duser.timezone=UTC --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" Tmp "$@"
