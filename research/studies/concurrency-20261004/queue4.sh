#!/usr/bin/env bash
# Correctness first (coordinator 13:57Z: scaling numbers taken now are "loaded laptop, provisional"): ConcCheck (lost or
# duplicated writes; graph integrity after concurrent DETACH DELETE that partly gives up) on both JDKs at 4 and 2 threads,
# then the rest of the JDK 21 scaling repetitions (provisional). Every run.sh call stops at 14:45Z.
cd "$(dirname "$0")"
export HEAP=2g
./run.sh src/ConcCheck.java 98a1 25 conccheck-98a1-jdk25-t4 4 2000
./run.sh src/ConcCheck.java 98a1 21 conccheck-98a1-jdk21-t4 4 2000
./run.sh src/ConcCheck.java 98a1 25 conccheck-98a1-jdk25-t2 2 2000
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot1 docs 300000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot2 graph 80000 3 2 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot2 docs 300000 3 2 engine100
