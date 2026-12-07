#!/usr/bin/env bash
cd "$(dirname "$0")"
./buildfix.sh 3 DatetimeMicrosBefore1970
./buildfix.sh 9 ReadAfterClose
./buildfix.sh 13 GraphBatchAfterFailedVertex
./buildfix.sh 14 CreateVerticesLeavesTransaction
./buildfix.sh 16 BytesIntoStringProperty
./buildfix.sh 19 CreatePropertyUnknownType
./buildfix.sh 20 NonFiniteInJson
./buildfix.sh 22 ByteArrayInListToJson
./buildfix.sh 8 DateToJsonTimeZone
echo FINISHED
