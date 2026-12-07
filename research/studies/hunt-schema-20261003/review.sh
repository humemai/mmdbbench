#!/usr/bin/env bash
# review.sh: my re-run of every repro on cecb369df9 (lib-cecb), Temurin 25 and 21, stdout to out/review/NAME-cecb-JDK.txt
H=$(cd "$(dirname "$0")" && pwd)
for n in GraphBatchNullEdgeProperty HttpBatchEdgeProperties GraphBatchEdgeMapProperties GraphBatchEdgeSkipsSchema ListOfDateTypes InconvertibleStoredAsNull DeclaredTypeNotEnforced LongOutOfRange IntegerIndexFractionalOperand CreatePropertyMandatoryOrderBy ConstraintOverViolatingRecords CreatePropertyTypeCheck CreatePropertyOverExistingRecords ReadonlyArrayProperty ListOfDocumentType MinMaxDeclaration EmptyStringAndBooleanNumber ScalarIntoListOf; do
  for j in 25 21; do
    "$H/run.sh" "$H/repro/$n.java" cecb $j > "$H/out/review/$n-cecb-$j.txt" 2>&1
    echo "done $n $j"
  done
done
echo "=== REVIEW DONE"
