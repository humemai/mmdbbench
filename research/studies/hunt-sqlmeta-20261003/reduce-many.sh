#!/usr/bin/env bash
# reduce-many.sh LIB JDK "seed q layout sig" ... : runs the reducer for each spec, output to out/reduce-<seed>-<q>-<layout>.txt
LIB=$1; JDK=$2; shift 2
for spec in "$@"; do
  set -- $spec
  ./run.sh SqlMeta.java $LIB $JDK reduce $1 $2 $3 $4 $5 > out/reduce-$1-$2-$3-$LIB-$JDK.txt 2>&1
  echo "done $spec"
done
