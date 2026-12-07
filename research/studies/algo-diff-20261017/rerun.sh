#!/usr/bin/env bash
# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# rerun.sh : minimal repros on 4 builds/JDKs, then the full seeded differential on two more; one container at a time on cores 12-15.
set -u
F=$(cd "$(dirname "$0")" && pwd); A=$HOME/build-scratch/jars-a759246daa/arcadedb-lib; B=$HOME/build-scratch/jars-e5040d0339/arcadedb-lib
NX="uv run --no-project --with networkx python -I"
for combo in "$A 25 main-jdk25" "$A 21 main-jdk21" "$B 25 v26102-jdk25" "$B 21 v26102-jdk21"; do
  set -- $=combo 2>/dev/null; read -r lib jdk sub <<<"$combo"
  O=$F/out/repro-$sub; mkdir -p "$O"
  for g in r1 r2 r3 r4; do "$F/run.sh" "$F/repro/$g.tsv" "$F/repro/q.jsonl" "$O/$g.jsonl" "$O/$g.rid" "$lib" "$jdk" > "$O/$g.log" 2>&1; done
  (cd "$F" && $NX repro_show.py "$O" > "$O/result.txt" 2>&1)
done
"$F/go.sh" "$A" 21 main-jdk21
"$F/go.sh" "$B" 25 v26102-jdk25
echo done > "$F/out/RERUN-DONE"
