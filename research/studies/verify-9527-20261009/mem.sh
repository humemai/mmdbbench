#!/usr/bin/env bash
# mem.sh LABEL CPUS QUERY DB [RUNS]: one JVM, QUERY run RUNS times (default 3), GC log -> peak heap after GC, plus the engine's budget accounting
cd "$(dirname "$0")"
L=$1; C=$2; Q=$3; DB=$4; N=${5:-3}; T=$L-$Q-$(echo $C | tr - _)-$(basename $DB)
CPUS=$C JOPTS="-Xlog:gc:file=/w/gc-$T.log" ./run.sh $L 25 mem $DB $Q $N | grep RESULT > mem/$T.txt
G=$HOME/build-scratch/perf-9496/w/gc-$T.log
python3 - "$G" >> mem/$T.txt <<'PY'
import re, sys
after = [int(m.group(2)) for m in re.finditer(r"Pause (Young|Full|Remark|Cleanup)[^\n]*?\d+M->(\d+)M", open(sys.argv[1]).read())]
before = [int(x) for x in re.findall(r"(\d+)M->\d+M", open(sys.argv[1]).read())]
print(f"RESULT gc pauses {len(after)} max_heap_after_gc_mb {max(after) if after else 0} max_heap_before_gc_mb {max(before) if before else 0}")
PY
cp "$G" mem/; cat mem/$T.txt
