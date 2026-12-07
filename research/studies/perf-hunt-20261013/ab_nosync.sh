#!/usr/bin/env bash
# ab_nosync.sh ROUNDS OUTNAME: A = transactionSync NO (relaxed class), B = YES_NOMETADATA (strict class), commitEvery default, 3 writers, 1M rows; metric ingest_s.
set -u; cd "$(dirname "$0")"; N=$1; NM=$2
: > out/$NM.rounds.jsonl
for r in $(seq 0 $N); do
  if [ $((r % 2)) = 0 ]; then ORDER="A B"; else ORDER="B A"; fi
  for arm in $ORDER; do
    S=NO; [ $arm = B ] && S=YES_NOMETADATA
    f=out/runs/$NM-r$r-$arm; mkdir -p out/runs
    XMX=3g MEM=4g ./run.sh 10-11 0 25 $f StrictIngest -- @DB@/li 1000000 $S 3 >/dev/null 2>&1
    python3 - "$f.txt" $r $arm out/$NM <<'PY'
import sys,re,json
f,r,arm,nm=sys.argv[1:]
t=open(f).read()
h=re.search(r'pkg_c (\d+) throttle_ms (\d+) t0 ([\d.]+) t1 ([\d.]+)',t)
m=re.search(r'RESULT rows (\d+) stored (\d+) errors (\d+) .* ingest_s ([\d.]+) index_s ([\d.]+)',t)
if not (h and m) or m[1]!=m[2] or m[3]!='0':
    print("BAD RUN",f); sys.exit(0)
open(nm+".rounds.jsonl","a").write(json.dumps(dict(round=int(r),arm=arm,pkg_c=int(h[1]),throttle_ms=int(h[2]),t0=float(h[3]),t1=float(h[4]),value=float(m[4])))+"\n")
PY
  done
done
echo DONE
