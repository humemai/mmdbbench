#!/usr/bin/env bash
# REMOVE WHEN: the cypher-writes candidates are filed or dropped.
# Full rerun (about 10 min on cores 12-15, nice 10): 3,500 generated cases -> ArcadeDB (4 build/JDK configs, tx + auto-commit), Neo4j, Ladybug -> compare -> out/summary.txt
# Starts ONE container of its own (cwrite-neo4j, bolt 127.0.0.1:17688) and arc containers named cwrite-arc-<pid>; stop only those by exact name.
set -eu
cd "$(dirname "$0")"; mkdir -p out
python3 -I gen_cases.py gen out/w1.jsonl 3500 20261017
./run_all.sh out/w1.jsonl out/w1               # ArcadeDB main a759246daa / JDK 25 (tx + auto), Neo4j, Ladybug
python3 -I compare_w.py out/w1.jsonl out/w1 -v > out/w1.counts.txt
./run_builds.sh out/w1.jsonl out/w1            # main/JDK21, 26.10.2/JDK25, 26.10.2/JDK21 (reuses the Neo4j and Ladybug output)
for e in arc arcauto neo lad; do cp out/w1.$([ $e = arc ] && echo arcauto || echo $e).jsonl out/w1a.$e.jsonl; done   # auto-commit ArcadeDB as the 'arc' engine
python3 -I compare_w.py out/w1.jsonl out/w1a > /dev/null
for b in min min2; do                          # hand-minimised cases
  python3 -I gen_cases.py manual ${b}_cases.json out/$b.jsonl
  QTMO=8 ./run_all.sh out/$b.jsonl out/$b; QTMO=8 ./run_builds.sh out/$b.jsonl out/$b
  python3 -I compare_w.py out/$b.jsonl out/$b > /dev/null
done
python3 -I summary.py > /dev/null
docker rm -f -v cwrite-neo4j
