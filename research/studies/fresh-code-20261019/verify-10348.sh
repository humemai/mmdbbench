#!/usr/bin/env bash
# REMOVE WHEN: our #10317 (both cases) is verified on PR #10348's merge ea180479d7 and commented.
# SchemaRefusal (JDK 25 and 21) and SchemaOps seeds 1-30 x 200 steps (JDK 25) on the merge and on main before it (d21784c4d8); cores 8-11.
W=$(cd "$(dirname "$0")" && pwd); RUN=$(cat ~/build-scratch/merge-10348.id); M=ea180479d7; B=d21784c4d8
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 20; done
d=$HOME/build-scratch/jars-$M; if [ ! -s "$d/BUILD-INFO.txt" ]; then mkdir -p "${d:?}/arcadedb-lib"; gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "${d:?}/tmp" && mv "${d:?}/tmp/BUILD-INFO.txt" "${d:?}/" && mv "${d:?}"/tmp/* "${d:?}/arcadedb-lib/" && rmdir "${d:?}/tmp"; fi; head -1 $d/BUILD-INFO.txt
run() { local S=$1 J=$2 P=$3 O=$4; shift 4; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; local D=$HOME/build-scratch/v10348-$S-$J-$$; mkdir -p "$D"
  docker run --rm --cpuset-cpus 8-11 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $W:/src:ro -v $D:/db eclipse-temurin:$J-jdk \
    java -Xmx2g $X -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$P "$@" > $W/$O 2>&1; rm -rf "${D:?}"; }
for S in $M $B; do for J in 25 21; do run $S $J SchemaRefusal.java out-refusal-$S-$J.txt /db/d; echo "refusal $S jdk$J: $(grep -c 'SCHEMA CHANGED ANYWAY' $W/out-refusal-$S-$J.txt) changed-anyway"; done; done
for S in $M $B; do run $S 25 SchemaOps.java out-ops-$S.txt /db 1-30 200; echo "ops $S: $(grep -a 'DONE wrong' $W/out-ops-$S.txt | awk '{w+=substr($7,7)} END {print "wrong total", w}') seeds $(grep -ac 'DONE wrong' $W/out-ops-$S.txt)"; done
echo VERIFY-10348-DONE
