#!/usr/bin/env bash
# REMOVE WHEN: the merges of #10332 (our #10315) and #10333 (#10314) are verified on main 02c5cc9a69. Copy of run.sh with cores 12-13 (0-3 run a timed A/B, 4-7 stay quiet for it).
# PROG: edge (EdgeListCrossDelete 1-40), gav (GavCrossDelete none 1-90, 40 vertices), r10302, r10304. Output out/SHA10-PROG.txt. Run sequentially.
H=$(cd "$(dirname "$0")" && pwd); S=$1; shift; mkdir -p "$H/out"
for P in ${@:-r10302 r10304 edge gav}; do
  case $P in edge) C="EdgeListCrossDelete /db 1 40";; gav) C="GavCrossDelete /db none 1 90 2 200 40 1";; r10302) C="Repro10302 /db";; r10315) C="Repro10315 /db";; r10304) C="Repro10304 /db";; esac
  D=$HOME/build-scratch/pr-verify/$S-$P; rm -rf "${D:?}"; mkdir -p "$D"
  timeout 3000 docker run --rm --cpuset-cpus 12-13 -m 4g --memory-swap 4g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
    eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/${C%% *}.java ${C#* } 2>&1 \
    | grep -aoE "(RESULT|DONE) .*|^  .*|[A-Za-z.]*Exception: .*" > "$H/out/$S-$P.txt"
  rm -rf "${D:?}"; echo "$S $P: $(grep -a 'DONE\|repro' "$H/out/$S-$P.txt" | head -2)"
done
