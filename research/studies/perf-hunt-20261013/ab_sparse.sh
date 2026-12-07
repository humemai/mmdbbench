#!/usr/bin/env bash
# ab_sparse.sh ROUNDS OUTNAME [JDK]: arms interleaved A B / B A on cores 10-11 (A = stock engine jar, B = PATCH classes first on the classpath).
# Writes out/OUTNAME.rounds.mean.jsonl and .p50.jsonl for tools/ab.py (round 0 is the warm-up round, dropped by ab.py).
set -u
cd "$(dirname "$0")"
N=$1; NM=$2; JDK=${3:-25}
export DBSRC=$HOME/build-scratch/perf-hunt-20261013/sparse100k
PB=$HOME/build-scratch/perf-hunt-20261013/patch/cls
: > out/$NM.rounds.mean.jsonl; : > out/$NM.rounds.p50.jsonl
for r in $(seq 0 $N); do
  if [ $((r % 2)) = 0 ]; then ORDER="A B"; else ORDER="B A"; fi
  for arm in $ORDER; do
    if [ $arm = B ]; then export PATCH=$PB; else unset PATCH; fi
    f=out/runs/$NM-r$r-$arm; mkdir -p out/runs
    ./run.sh 10-11 0 $JDK $f SparseDecodeAB -- run @DB@/sp /data 3 5 - >/dev/null 2>&1
    python3 - "$f.txt" $r $arm out/$NM <<'PY'
import sys,re,json
f,r,arm,nm=sys.argv[1:]
t=open(f).read()
h=re.search(r'pkg_c (\d+) throttle_ms (\d+) t0 ([\d.]+) t1 ([\d.]+)',t)
m=re.search(r'RESULT p50_ms ([\d.]+) p99_ms ([\d.]+) mean_ms ([\d.]+) idhash (-?\d+)',t)
if not (h and m):
    print("BAD RUN",f); sys.exit(0)
base=dict(round=int(r),arm=arm,pkg_c=int(h[1]),throttle_ms=int(h[2]),t0=float(h[3]),t1=float(h[4]),idhash=m[4])
open(nm+".rounds.mean.jsonl","a").write(json.dumps({**base,"value":float(m[3])})+"\n")
open(nm+".rounds.p50.jsonl","a").write(json.dumps({**base,"value":float(m[1])})+"\n")
PY
  done
done
echo DONE
