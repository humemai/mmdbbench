#!/usr/bin/env bash
# arc.sh ARGS...   (runs Arc.java in docker on cores 12-15; build|run|repro)   env: QTMO, ARC_CPUS, IDX (see src/Arc.java), JOPTS (extra JVM options)
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff
LIB=${LIB:-$HOME/build-scratch/jars-e5040d0339/arcadedb-lib}
mkdir -p "$S/cls"
D=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -e "IDX=${IDX:-}" -e "POSTSQL=${POSTSQL:-}" -e "CONC=${CONC:-1}" -m 6g --memory-swap 6g -e HOME=/w -e QTMO=${QTMO:-30} -v "$F:/w" -v "$S:/s" -v "$S/cls:/w/cls" -v "$LIB:/alib:ro" -w /w)
if [ ! -f "$S/cls/Arc.class" ] || [ "$F/src/Arc.java" -nt "$S/cls/Arc.class" ]; then
  nice -n 10 "${D[@]}" eclipse-temurin:25-jdk javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Arc.java 2>&1 | grep -v '^Note' || true
fi
exec nice -n 10 "${D[@]}" eclipse-temurin:25-jdk java -Xms1g -Xmx3g ${JOPTS:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" Arc "$@"
