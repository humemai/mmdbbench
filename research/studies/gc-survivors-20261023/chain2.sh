#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd); SHA=${1:-d8ea9ec589}; P=${2:-base}
rm -rf $H/out-$P-hist-xmn2730
$H/run_jvm.sh $SHA $P-hist-xmn2730 2730m 1 1
EXTRA="-XX:SurvivorRatio=1" $H/run_jvm.sh $SHA $P-xmn144-sr1 144m 0 0
