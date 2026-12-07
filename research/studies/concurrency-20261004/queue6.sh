#!/usr/bin/env bash
# Conflict data for the published Cypher statements with the DEFAULT retries (engine3): graph write, update, delete
# at 1, 2, and 4 threads, two rounds, both JDKs. Counts only (throughput provisional). Stops at 14:45Z.
cd "$(dirname "$0")"
export HEAP=2g
./run.sh src/ScaleMix.java 98a1 25 scalemix3-graph-jdk25-rot0 graph 80000 2 0 engine3 write,update,delete
./run.sh src/ScaleMix.java 98a1 21 scalemix3-graph-jdk21-rot1 graph 80000 2 1 engine3 write,update,delete
