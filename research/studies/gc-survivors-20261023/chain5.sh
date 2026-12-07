#!/usr/bin/env bash
# is the long-lived survivor part (age >= 3) the page cache? shrink the cache to 4 MB: pages then die soon after commit instead of living in the cache
H=$(cd "$(dirname "$0")" && pwd); SHA=${1:-d8ea9ec589}; P=${2:-base}
N="-XX:SurvivorRatio=1"
EXTRA="$N -Darcadedb.maxPageRAM=4" $H/run_jvm.sh $SHA $P-cache4 144m 0 0
EXTRA="$N -Dsv.noindex=true -Darcadedb.maxPageRAM=4" $H/run_jvm.sh $SHA $P-noidx-cache4 144m 0 0
