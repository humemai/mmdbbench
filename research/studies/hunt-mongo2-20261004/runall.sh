#!/usr/bin/env bash
# runs every draft repro on both JDKs against the newest jars with a real mongo:7 as oracle, one at a time
cd "$(dirname "$0")"
for n in TypeBracketing MixedIdKinds ArrayElements IncNonNumeric NestedExists DottedCollection UpsertFilterSeeding IndexOptions; do
  for j in 25 21; do
    SIDE=mongo LOG=out/raw-$n-$j.log ./run.sh Mongo$n.java new $j > out/$n-$j.txt 2>&1
  done
done
echo done > out/ALLDONE
