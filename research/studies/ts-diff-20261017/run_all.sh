#!/usr/bin/env bash
# REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
# Full run on cores 12-15 (docker, nice 10). a: 12000 rows no NaN; b: 12000 rows with NaN; c: 60000 rows; d: 3000 rows with NULL tags.  Seeded: same data and queries every time.
# Optional env: LIB (jar dir), JDK (25|21), SETS ("a b c d"), SUF (suffix for out dirs, e.g. -jdk21)
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; SUF=${SUF:-}
for s in ${SETS:-a b c d}; do
  case $s in a) A="11 12000 nonan";; b) A="12 12000 nan";; c) A="13 60000 nonan";; d) A="14 3000 nonan";; e) A="15 12000 nonan";; f) A="16 200000 nonan";; esac
  [ $s = d ] && X=nulltag || X=plain
  O=out/$s; mkdir -p $O$SUF
  [ -f $O/data.tsv ] || uv run --no-project python -I gen.py $A $O $X > $O/gen.log
  [ -n "$SUF" ] && cp $O/data.tsv $O/queries.jsonl $O$SUF/
  ./arc.sh $s${SUF#-} $O$SUF $O$SUF/arc.jsonl > $O$SUF/run.log 2>&1
  [ -f $O$SUF/duck.jsonl ] || taskset -c 12-15 uv run --no-project --with duckdb python -I duck.py $O$SUF/data.tsv $O$SUF/queries.jsonl $O$SUF/duck.jsonl
  uv run --no-project python -I compare.py $O$SUF > $O$SUF/compare.txt 2>&1
  echo "set $s$SUF done $(date +%T)"; head -1 $O$SUF/compare.txt
done
echo finished
