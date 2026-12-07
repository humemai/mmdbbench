#!/usr/bin/env bash
# sections.sh LIB JDK FROM TO section... : runs each section in turn, output out/<section>-<LIB>-<JDK>-<FROM>-<TO>.txt
LIB=$1; JDK=$2; FROM=$3; TO=$4; shift 4
for sec in "$@"; do
  ./run.sh SqlMeta.java $LIB $JDK run $FROM $TO threads=4 section=$sec > out/$sec-$LIB-$JDK-$FROM-$TO.txt 2>&1
  echo "done $sec"
done
