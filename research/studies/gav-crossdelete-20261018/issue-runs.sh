#!/usr/bin/env bash
# REMOVE WHEN: the edge-list issue is filed and verified on its fix. EdgeListCrossDelete.java, seeds 1-40, on each SHA10 given
# (default: 26.10.2 e5040d0339 and main cdaade99c1) and JDK 25 and 21, one container at a time on cores 8-11.
H=$(cd "$(dirname "$0")" && pwd); mkdir -p "$H/out"
for S in ${SHAS:-e5040d0339 cdaade99c1}; do for J in 25 21; do
  X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; D=$HOME/build-scratch/gav-crossdelete/issue-$S-$J; rm -rf "${D:?}"; mkdir -p "$D"
  timeout 3000 docker run --rm --cpuset-cpus 8-11 -m 5g --memory-swap 5g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
    eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/EdgeListCrossDelete.java /db 1 40 2>&1 \
    | grep -aoE "(RESULT|DONE) .*|^  .*" > "$H/out/issue-$S-$J.txt"
  rm -rf "${D:?}"; echo "$S jdk$J: $(grep -a DONE "$H/out/issue-$S-$J.txt")"
done; done
echo ISSUE-RUNS-DONE
