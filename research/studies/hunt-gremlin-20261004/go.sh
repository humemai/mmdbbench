#!/usr/bin/env bash
# go.sh QFILE [JDK]
Q=$1; J=${2:-25}; B=$(basename $Q .txt)
EXTRAFILES=$Q LOG=out/$B.$J.log ./run.sh Diff.java 3360p $J $Q > out/$B.$J.txt 2>&1
cat out/$B.$J.txt
