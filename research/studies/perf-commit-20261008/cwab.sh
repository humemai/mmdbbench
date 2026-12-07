#!/usr/bin/env bash
H=$(dirname "$(readlink -f "$0")"); O=~/build-scratch/repin-official-26101/lib-official; M=~/build-scratch/ci-37719490437
for JDK in 25 21; do for i in 1 2 3 4 5 6 7; do
  $H/runcw.sh $O $JDK cw-official-jdk$JDK-$i > /dev/null 2>&1
  $H/runcw.sh $M $JDK cw-main-jdk$JDK-$i > /dev/null 2>&1
done; done
