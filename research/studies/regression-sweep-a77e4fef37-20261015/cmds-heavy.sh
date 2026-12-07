#!/usr/bin/env bash
# (d36b4ca3ae sweep: runners from ./runners, cores 6-7, container -m 4g --memory-swap 4g, heap 3g where the original used 4g, gate = 4 GiB cap)
# cmds-heavy.sh IMG LIB ARM JDK... (354396071e sweep: the two investigation steps of the 9fbef126c0 sweep (HashDiff on f453aacfca, CI-jar spot check) removed)
# cmds-heavy.sh IMG LIB ARM JDK...: the larger repros, after chain2: #8944 (run1, -Xmx4g in a 5g container, both bucket
# settings as filed), #8333 (run1, ShipdateIndexScale 4000000 3, -Xms4g -Xmx4g AO maxPageRAM=256 in a 5g container),
# #8553 (sparse-layers/run.sh unchanged, heap 4g), #8537 (hop3-cypher/run.sh unchanged, LDBC SF1, heap 4g),
# #8523 (sql-aggregation-overhead/run-filter.sh unchanged, 2000000 rows, 7 reps, heap 4g).
# Same gate as cmds-a.sh (MemAvailable minus heap+1 GiB >= 8 GiB). Run under taskset -c 10-11.
set -u
CORES=${CORES:-14-15}
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
IMG=$1; LIB=$2; ARM=$3; shift 3
AO="--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED"
gate() { local need=$1 a; for i in $(seq 1 10); do a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((a - need)) -ge 8 ] && return 0; sleep 60; done; return 1; }
one() { local d=$1 n=$2 h=$3; shift 3
  local o=$S/out/$d/$n.$ARM-$JDK.txt; mkdir -p "$S/out/$d"; [ -s "$o" ] && return 0
  gate 4 || { echo "gate timeout" > "$o"; return 1; }
  { echo "# cmd: $*"; "$@"; echo "# exit $?"; } > "$o" 2>&1; echo "$(date +%T) $d $n $ARM $JDK $(tail -1 "$o")"; }
for JDK in "$@"; do
  for B in 1 16; do
    o=$S/out/limit-interrupt-close/LimitInterruptClose.b$B.$ARM-$JDK
    [ -s "$o.txt" ] || { gate 4 && MEM=4g XMX=3g TMO=3600 JVMFLAGS=-Darcadedb.parallelScanProducerPoolThreads=16 "$S/run1.sh" "$R/limit-interrupt-close/LimitInterruptClose.java" "$LIB" $JDK "$o" 100 $B 400000 400; echo "$(date +%T) limit-interrupt-close b$B $ARM $JDK rc=$?"; }
  done
  o=$S/out/shipdate-index/ShipdateIndexScale.$ARM-$JDK
  [ -s "$o.txt" ] || { gate 4 && MEM=4g XMX=3g TMO=3600 JVMFLAGS="-Xms3g $AO -Darcadedb.maxPageRAM=256" "$S/run1.sh" "$R/shipdate-index/ShipdateIndexScale.java" "$LIB" $JDK "$o" 4000000 3; echo "$(date +%T) shipdate-index $ARM $JDK rc=$?"; }
  one sparse-layers SparseLayers 4 env IMG=$IMG timeout 2400 "$S/runners/sparse-layers/run.sh" 100000 base_small.csr base_small.dev.gt $JDK 3g 6 0 $CORES
  one hop3-cypher Hop3Filtered 4 timeout 3600 "$S/runners/hop3-cypher/run.sh" $IMG $JDK 6 $CORES
  one sql-aggregation-overhead TpchFilter 4 timeout 3600 "$S/runners/sql-aggregation-overhead/run-filter.sh" $IMG 2000000 7 $CORES
done
echo HEAVY-DONE
