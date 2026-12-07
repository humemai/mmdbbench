#!/usr/bin/env bash
# REMOVE WHEN: the fu7691 floor finding is written up (issues-trail). Untimed direction: TsFieldPredicate with 200 floor warm-up passes (not 2), A=6d7e4400a3 / B=7691ae7571 alternated, 4 runs each, cores 6-7 nice 0, same args as the follow-up (300 7).
for k in 1 2 3 4; do for a in A B; do case $a in A) L=$BUILD_SCRATCH/jars-6d7e4400a3/arcadedb-lib;; B) L=$BUILD_SCRATCH/jars-7691ae7571/arcadedb-lib;; esac
  CORES=6-7 NICE=0 XMX=2g MEM=3g TMO=1500 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/regression-sweep-66e6cadca0-20261021/run1.sh $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/ts-field-predicate-20261010/floor-warmup-check/src/TsFieldPredicate.java $L 25 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/ts-field-predicate-20261010/floor-warmup-check/out/$a.$k 300 7 >/dev/null 2>&1
  echo "$a $k $(grep -h 'floor\|window only' $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/ts-field-predicate-20261010/floor-warmup-check/out/$a.$k.txt | sed 's/  */ /g' | cut -c1-90 | tr '\n' ' ')"
done; done; echo FLOOR-CHECK-DONE
