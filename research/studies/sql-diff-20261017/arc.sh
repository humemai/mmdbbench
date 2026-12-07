#!/usr/bin/env bash
# arc.sh ARGS...  runs Sql.java in docker on cores 12-15 (run|serve). Use -i for serve via ARC_I=-i.  env: QTMO
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/sql-diff
LIB=${LIB:-$HOME/build-scratch/jars-8bebc13f6b/arcadedb-lib}
mkdir -p "$S/cls"
D=(docker run --rm ${ARC_I:-} --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -m 6g --memory-swap 6g -e HOME=/w -e QTMO=${QTMO:-30} -v "$F:/w" -v "$S:/s" -v "$S/cls:/w/cls" -v "$LIB:/alib:ro" -w /w)
if [ ! -f "$S/cls/Sql.class" ] || [ "$F/src/Sql.java" -nt "$S/cls/Sql.class" ]; then
  nice -n 10 "${D[@]}" eclipse-temurin:25-jdk javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Sql.java 2>&1 | grep -v '^Note' || true
fi
exec nice -n 10 "${D[@]}" eclipse-temurin:25-jdk java -Xms512m -Xmx3g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" Sql "$@"
