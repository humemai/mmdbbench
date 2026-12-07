#!/usr/bin/env bash
# review.sh SHA: my review of the drafts: every repro on the jars of SHA (Temurin 25 and 21), out/review-SHA/NAME.jdkN.txt
cd "$(dirname "$0")"; S=${1:?sha}; O=out/review-$S; mkdir -p $O
for N in GavPropertyMap LabelExpressions IndexFirstNumeric IndexInferredType ParenthesizedLiteral AllShortestParallel SimpleCaseList DeleteNodeAndRels SelfLoopDegree StringCodePoints; do
  for J in 25 21; do
    ./run.sh $N.java ~/build-scratch/jars-$S $J > $O/$N.jdk$J.raw 2>&1
    grep -v '^  \[stderr\]' $O/$N.jdk$J.raw > $O/$N.jdk$J.txt
    grep '^  \[stderr\]' $O/$N.jdk$J.raw | grep -vE "terminally deprecated|polyglot engine uses a fallback" > $O/$N.jdk$J.stderr || true
  done
  echo "done $N"
done
echo "=== REVIEW DONE"
