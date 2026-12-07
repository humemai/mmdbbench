#!/usr/bin/env bash
# runfinal.sh: the final run of the nine repro files on cecb, oct, 2691 (JDK 25 and 21 each); log in out/runfinal.log
cd "$(dirname "$0")"
for f in DatetimeMicrosBefore1970 ReadAfterClose GraphBatchAfterFailedVertex CreateVerticesLeavesTransaction BytesIntoStringProperty CreatePropertyUnknownType NonFiniteInJson ByteArrayInListToJson DateToJsonTimeZone; do
  ./runall.sh repro/$f.java cecb oct 2691
done
echo FINISHED
