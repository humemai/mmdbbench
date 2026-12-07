#!/usr/bin/env bash
# Q2 repetitions on JDK 21 (the rest of queue2, which was stopped at 13:25Z so the JFR analyses would not overlap a timed run;
# graph rot0 is re-run because it overlapped a jfr print container). Every run.sh call stops at 14:45Z.
cd "$(dirname "$0")"
export HEAP=2g
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot0 graph 80000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot0 docs 300000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot1 graph 80000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot1 docs 300000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot2 graph 80000 3 2 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot2 docs 300000 3 2 engine100
