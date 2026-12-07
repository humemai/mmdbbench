#!/usr/bin/env bash
# review2.sh: my re-run of every repro on 417314c18 (oct) and 26.9.1 (2691), Temurin 25, out/review/NAME-LIB-25.txt
H=$(cd "$(dirname "$0")" && pwd)
for n in GraphBatchNullEdgeProperty HttpBatchEdgeProperties GraphBatchEdgeMapProperties GraphBatchEdgeSkipsSchema ListOfDateTypes InconvertibleStoredAsNull DeclaredTypeNotEnforced LongOutOfRange IntegerIndexFractionalOperand CreatePropertyMandatoryOrderBy ConstraintOverViolatingRecords CreatePropertyTypeCheck CreatePropertyOverExistingRecords ReadonlyArrayProperty ListOfDocumentType MinMaxDeclaration EmptyStringAndBooleanNumber ScalarIntoListOf; do
  for lib in oct 2691; do
    "$H/run.sh" "$H/repro/$n.java" $lib 25 > "$H/out/review/$n-$lib-25.txt" 2>&1
    echo "done $n $lib"
  done
done
echo "=== REVIEW DONE"
