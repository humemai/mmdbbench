#!/usr/bin/env bash
# COPY of rerun.sh for the ea180479d7 regression net: main = jars-ea180479d7. Use outputs under out-ea180479d7/ (mkdir first).
# REMOVE WHEN: the temporal candidates are filed or dropped.
# rerun.sh QUERIES.jsonl OUTPFX [combo ...]   combos (default main25): main25 main21 rel25 rel21
#   main = ~/build-scratch/jars-ea180479d7 (main 26.11.1-SNAPSHOT), rel = jars-e5040d0339 (26.10.2); 25/21 = JDK of the container
# Full run:  ./gen.py . && ./rerun.sh queries.jsonl out/full main25     Minimal repros: ./rerun.sh min.jsonl out/min main25 main21 rel25 rel21
# Starts MY Neo4j container ctd-neo4j (left running; remove with: docker rm -f -v ctd-neo4j) and one ArcadeDB container at a time.
set -u
F=$(cd "$(dirname "$0")" && pwd); Q=$(readlink -f "$1"); P=$2; shift 2
COMBOS=("$@"); [ ${#COMBOS[@]} -eq 0 ] && COMBOS=(main25)
"$F/neo_up.sh" >/dev/null
[ -s "$P.neo.jsonl" ] && [ "$P.neo.jsonl" -nt "$Q" ] || taskset -c 12-15 nice -n 10 uv run --no-project --with neo4j==6.3.1 python "$F/run_neo4j.py" "$Q" "$P.neo.jsonl" > "$P.neo.log" 2>&1
for c in "${COMBOS[@]}"; do
  case $c in main*) L=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib;; rel*) L=$HOME/build-scratch/jars-e5040d0339/arcadedb-lib;; esac
  LIB=$L JDK=${c: -2} "$F/arc.sh" "$Q" "$P.arc.$c.jsonl" > "$P.arc.$c.log" 2>&1
  python3 "$F/compare.py" "$Q" "$P" "$c"
done
echo finished > "$P.done"
