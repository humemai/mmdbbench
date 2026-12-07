#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd); SHA=${1:-d8ea9ec589}; P=${2:-base}
$H/run_jvm.sh $SHA $P-xmn2730 2730m 0 0
$H/run_jvm.sh $SHA $P-hist-xmn2730 2730m 1 1
$H/run_jvm.sh $SHA $P-xmn512 512m 0 0
