#!/usr/bin/env bash
# all.sh FILE.java -> runs on lib-b22b, lib-cecb, lib-2691 x JDK 25 (compact headers) and 21; saves out/<Class>-<build>-<jdk>.txt
F=$1; C=$(basename "$F" .java); H=$(cd "$(dirname "$0")" && pwd)
for b in b22b cecb 2691; do for j in 25 21; do
  LOG=$H/out/$C-$b-$j.txt SIDE=$SIDE TMO=${TMO:-300} $H/run.sh "$F" $b $j > $H/out/$C-$b-$j.stdout 2>&1
done; done
echo "$C done"
