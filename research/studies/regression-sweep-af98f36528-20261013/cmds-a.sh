#!/usr/bin/env bash
# (d36b4ca3ae sweep: runners from ./runners, cores 6-7, container -m 4g, gate = 4 GiB cap)
# cmds-a.sh IMG ARM JDK...: the part-A repros whose own runner takes an image (lib copied from /home/arcadedb/lib) and a
# cpuset, run unchanged with IMG = a local image holding the jars under test and cpuset 6-7. The runners keep their own
# -m caps (4-8g) and heaps (2-4g); before each one, MemAvailable minus (heap + 1 GiB) must stay >= 8 GiB.
# Output: out/<dir>/<name>.<ARM>-<jdk>.txt (the runner's stdout+stderr). Run under taskset -c 10-11.
set -u
CORES=${CORES:-14-15}
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
IMG=$1; ARM=$2; shift 2
gate() { local need=$1 a; for i in $(seq 1 10); do a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((a - need)) -ge 8 ] && return 0; sleep 60; done; return 1; }
one() { # one DIR NAME HEAPG CMD...
  local d=$1 n=$2 h=$3; shift 3
  local o=$S/out/$d/$n.$ARM-$JDK.txt; mkdir -p "$S/out/$d"
  [ -s "$o" ] && return 0
  gate 4 || { echo "gate timeout" > "$o"; return 1; }
  { echo "# cmd: $*"; "$@"; echo "# exit $?"; } > "$o" 2>&1
  "$S/cleanup_sweep.sh"; echo "$(date +%T) $d $n $ARM $JDK $(tail -1 "$o")"
}
for JDK in "$@"; do
  one parallel-scan-limit-stall ParallelScanLimitStall 2 env IMG=$IMG timeout 600 "$S/runners/parallel-scan-limit-stall/run.sh" 100000 5000 unclosed $JDK $CORES
  one unidirectional-reverse UnidirectionalReverse 2 "$S/runners/unidirectional-reverse/run.sh" $IMG $JDK $CORES
  one ddl-cost DdlCost 2 "$S/runners/ddl-cost/run.sh" $IMG $JDK $CORES
  one history-cost BucketSpaceReuse 2 "$S/runners/history-cost/run-reuse.sh" $IMG $JDK $CORES
  one planner-probe OrderByLimit 4 "$S/runners/planner-probe/run-orderby.sh" $IMG $JDK $CORES
  one planner-probe PrefixAndMin 4 "$S/runners/planner-probe/run-prefix.sh" $IMG $JDK $CORES
  one close-per-index CloseCost.index 2 env MODE= "$S/runners/close-per-index/run.sh" $IMG $JDK $CORES
  one close-per-index CloseCost.noindex 2 env MODE=noindex "$S/runners/close-per-index/run.sh" $IMG $JDK $CORES
  one close-per-index CloseCost.write1 2 env MODE=write1 "$S/runners/close-per-index/run.sh" $IMG $JDK $CORES
  one literal-params LiteralCacheChurn 2 "$S/runners/literal-params/run.sh" $IMG $JDK $CORES
done
echo CMDS-A-DONE
