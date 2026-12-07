#!/usr/bin/env bash
# bisect-run.sh LABEL REPRO BAD_REGEX GOOD_REGEX [good-commit [bad-commit]]: git bisect (first-parent) between the benchmark pin and main
LABEL=$1; REPRO=$2; BAD=$3; GOOD=$4; GC=${5:-417314c18}; BC=${6:-cecb369df9}
W=~/build-scratch/wt-bisect-sqlmeta; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-sqlmeta-20261003
cd $W; git bisect reset >/dev/null 2>&1; git checkout -q --detach $BC 2>/dev/null
echo "--- git bisect run $LABEL, good $GC, bad $BC ($(date -u +%FT%TZ))" >> $N/out/bisect-$LABEL.log
git bisect start --first-parent $BC $GC >> $N/out/bisect-$LABEL.log 2>&1
git bisect run $N/bisect-test.sh $N/$REPRO "$BAD" "$GOOD" $LABEL >> $N/out/bisect-$LABEL.full 2>&1
git bisect log >> $N/out/bisect-$LABEL.log
git bisect reset >/dev/null 2>&1
