#!/usr/bin/env bash
# REMOVE WHEN: PR #10422 (#10412, #10420, #10267) is pre-verified, and after its merge verified (rerun with the merge sha as H).
# Waits for the thin A/B sets, then on the head H and on main B=ea180479d7: RenameIndex (25, 21), SchemaRefusal (25, 21), SchemaOps 1-30 x 200 (25),
# DupMessage 9999/10000 (25), UniqueBuildDiff 12000 default/0 (25), IndexBuildModes 6M x 8 buckets x 3 reps DEFAULT,SORTED (25, timed: cores 4-7, nothing else running).
P=$(cd "$(dirname "$0")" && pwd); R=$P/..; H=${H:-6a0405f286}; B=ea180479d7; RUN=$(cat ~/build-scratch/pr-10422.id); FC=$R/fresh-code-20261019; FU=$R/fresh-code-10344-20261020
until grep -q AB-THIN-DONE $R/regression-sweep-6d7e4400a3-20261019/ab-thin2.log 2>/dev/null; do sleep 30; done
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 20; done
d=$HOME/build-scratch/jars-$H; if [ ! -s "$d/BUILD-INFO.txt" ]; then mkdir -p "${d:?}/arcadedb-lib"; gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "${d:?}/tmp" && mv "${d:?}/tmp/BUILD-INFO.txt" "${d:?}/" && mv "${d:?}"/tmp/* "${d:?}/arcadedb-lib/" && rmdir "${d:?}/tmp"; fi; head -1 $d/BUILD-INFO.txt
jrun() { local S=$1 J=$2 SRC=$3 PRG=$4 OUT=$5; shift 5; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; local D=$HOME/build-scratch/pv10422-$S-$J-$$; mkdir -p "$D"
  docker run --rm --cpuset-cpus 8-11 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $SRC:/src:ro -v $D:/db eclipse-temurin:$J-jdk \
    java -Xmx2g $X ${JX:-} -Dpolyglot.engine.WarnInterpreterOnly=false --add-modules=jdk.incubator.vector -cp '/alib/*' /src/$PRG "$@" 2>&1 | grep -ao "RESULT.*" | sed -E 's/_[0-9]{12,}/_N/g' > $P/$OUT; rm -rf "${D:?}"; }
for J in 25 21; do jrun $H $J $FC RenameIndex.java rename-$H-$J.txt /db; jrun $H $J $FC SchemaRefusal.java refusal-$H-$J.txt /db/d; done
echo "rename: $(grep -c 'SCHEMA CHANGED ANYWAY' $P/rename-$H-25.txt) changed-anyway, refused $(grep -c ' -> REFUSED' $P/rename-$H-25.txt)"
echo "refusal: $(grep -c 'SCHEMA CHANGED ANYWAY' $P/refusal-$H-25.txt) changed-anyway"
jrun $H 25 $FC SchemaOps.java ops-$H.txt /db 1-30 200
echo "ops $H: wrong $(grep -a 'DONE wrong' $P/ops-$H.txt | sed -E 's/.*wrong=([0-9]+).*/\1/' | paste -sd+ | bc) over $(grep -ac 'DONE wrong' $P/ops-$H.txt) seeds (ea180479d7: 138 over 30)"
for N in 9999 10000; do jrun $H 25 $FU DupMessage.java dup-$H-$N.txt /db/d $N; done; cat $P/dup-$H-9999.txt $P/dup-$H-10000.txt
for T in default 0; do JX=$([ $T = default ] || echo "-Darcadedb.index.buildSortedUniqueMinRecords=0") jrun $H 25 $FU UniqueBuildDiff.java ubd-$H-$T.txt /db 12000; done; diff <(grep -v engine $P/ubd-$H-default.txt) <(grep -v engine $P/ubd-$H-0.txt) > $P/ubd-diff-$H.txt; echo "ubd diff lines: $(grep -c '^[<>]' $P/ubd-diff-$H.txt)"
cd $R/index-build-mode-20261018 && ./run.sh $H 6000000 8 3 DEFAULT,SORTED > /dev/null && ./run.sh $B 6000000 8 3 DEFAULT,SORTED > /dev/null; grep RESULT out/$H-6000000-8.txt out/$B-6000000-8.txt | cut -c1-200
echo PV10422-DONE
