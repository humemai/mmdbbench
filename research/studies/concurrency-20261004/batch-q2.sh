#!/usr/bin/env bash
# Q2 batch: ScaleMix, heap 2g, engine retry (100 attempts) unless named; lanes and rotations alternate run by run.
cd "$(dirname "$0")"
export HEAP=2g
# wait for the Q1 batch (deadline 14:45Z)
while pgrep -f "batch-q1[.]sh" >/dev/null; do [ $(date -u +%s) -ge $(date -u -d 14:45 +%s) ] && exit 3; sleep 5; done
./run.sh src/ScaleMix.java 98a1 25 smoke-scalemix-graph graph 5000 1 0 engine100
./run.sh src/ScaleMix.java 98a1 25 smoke-scalemix-docs docs 20000 1 0 engine100
grep -q "^RES lane=graph op=delete" out/smoke-scalemix-graph.txt && grep -q "^RES lane=docs op=new_order" out/smoke-scalemix-docs.txt || { echo "SMOKE FAILED"; exit 4; }
./run.sh src/ScaleMix.java 98a1 25 scalemix-graph-jdk25-rot0 graph 80000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemix-docs-jdk25-rot0 docs 300000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemix-graph-jdk25-rot1 graph 80000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemix-docs-jdk25-rot1 docs 300000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemix-graph-jdk25-rot2 graph 80000 3 2 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemix-docs-jdk25-rot2 docs 300000 3 2 engine100
./run.sh src/ScaleMix.java 98a1 25 scalemixim-graph-jdk25-rot0 graph 80000 3 0 immediate
./run.sh src/ScaleMix.java 98a1 25 scalemixim-docs-jdk25-rot0 docs 300000 3 0 immediate
