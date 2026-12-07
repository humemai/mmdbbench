#!/usr/bin/env bash
# Copy of rerun.sh for main ea180479d7 (jars-ea180479d7), outputs under out/*ea180479d7*: minimal repros on JDK 25 and 21, then the seeded differential set A (JDK 25, 21) and set B (JDK 25).
set -u
F=$(cd "$(dirname "$0")" && pwd); A=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib
NX="uv run --offline --no-project --with networkx python -I"
for combo in "$A 25 ea180479d7-jdk25" "$A 21 ea180479d7-jdk21"; do
  read -r lib jdk sub <<<"$combo"
  O=$F/out/repro-$sub; mkdir -p "$O"
  for g in r1 r2 r3 r4; do "$F/run.sh" "$F/repro/$g.tsv" "$F/repro/q.jsonl" "$O/$g.jsonl" "$O/$g.rid" "$lib" "$jdk" > "$O/$g.log" 2>&1; done
  (cd "$F" && $NX repro_show.py "$O" > "$O/result.txt" 2>&1)
done
"$F/go.sh" "$A" 25 ea180479d7-jdk25
"$F/go.sh" "$A" 21 ea180479d7-jdk21
SPECSET=B "$F/go.sh" "$A" 25 roundB-ea180479d7-jdk25
echo done > "$F/out/RERUN-DONE-ea180479d7"
