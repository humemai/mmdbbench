#!/usr/bin/env bash
# attribution by switching engine structures off, native-like young generation (eden 48 MB, survivor 48 MB), docs + graph, copied GB from the GC log
H=$(cd "$(dirname "$0")" && pwd); SHA=${1:-d8ea9ec589}; P=${2:-base}
N="-XX:SurvivorRatio=1"
EXTRA="$N -Darcadedb.txPageSlotMerge=false" $H/run_jvm.sh $SHA $P-nosm 144m 0 0
EXTRA="$N -Dsv.noindex=true" $H/run_jvm.sh $SHA $P-noidx 144m 0 0
EXTRA="$N -Dsv.noindex=true -Darcadedb.txPageSlotMerge=false" $H/run_jvm.sh $SHA $P-nosm-noidx 144m 0 0
