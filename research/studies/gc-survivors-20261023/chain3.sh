#!/usr/bin/env bash
# survivors by type: promote every young survivor at once (MaxTenuringThreshold=0) and read the tenured generation with unforced histograms (-all, no full GC)
H=$(cd "$(dirname "$0")" && pwd); SHA=${1:-d8ea9ec589}; P=${2:-base}
rm -rf $H/out-$P-tt0
EXTRA="-XX:SurvivorRatio=1 -XX:MaxTenuringThreshold=0 -Dsv.all=true" $H/run_jvm.sh $SHA $P-tt0 144m 1 0
