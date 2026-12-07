#!/usr/bin/env bash
# One ordered queue after batch-q3 (replaces batch-q4..q7, which were stopped while still waiting; none had started a run):
# 1. draft repro repeats on both JDKs (HUNT-PLAN repetitions rule), 2. stall probe (JFR), 3. graph-writes contention
# probe (JFR), 4. docs-writes contention probe (JFR), 5. Q2 repetitions on JDK 21. Every run.sh call stops at 14:45Z.
cd "$(dirname "$0")"
export HEAP=2g
while pgrep -f "^bash ./batch-q3[.]sh" >/dev/null; do [ $(date -u +%s) -ge $(date -u -d 14:45 +%s) ] && exit 3; sleep 5; done
./run.sh src/EdgeDeleteConflict.java 0bb7 25 edc-0bb7-jdk25-t2-r2 2000 2
./run.sh src/EdgeDeleteConflict.java 0bb7 21 edc-0bb7-jdk21-t2-r2 2000 2
./run.sh src/EdgeDeleteConflict.java 0bb7 25 edc-0bb7-jdk25-t2-r3 2000 2
./run.sh src/EdgeDeleteConflict.java 0bb7 21 edc-0bb7-jdk21-t2-r3 2000 2
JOPTS="-XX:StartFlightRecording=filename=/w/stall-delretry.jfr,settings=profile" ./run-jfr.sh src/DelRetry.java 98a1 25 stallprobe-delretry-jdk25 2500 1,2,3,4 noedge,bucket,separate engine100 0
JOPTS="-XX:StartFlightRecording=filename=/w/contention-graphwrites.jfr,settings=profile,jdk.ThreadPark#threshold=200us,jdk.JavaMonitorEnter#threshold=200us,jdk.JavaMonitorWait#threshold=200us" ./run-jfr.sh src/ScaleMix.java 98a1 25 contentionprobe-graphwrites-jdk25 graph 80000 2 0 engine100 write,update,delete
JOPTS="-XX:StartFlightRecording=filename=/w/contention-docswrites.jfr,settings=profile,jdk.ThreadPark#threshold=200us,jdk.JavaMonitorEnter#threshold=200us,jdk.JavaMonitorWait#threshold=200us" ./run-jfr.sh src/ScaleMix.java 98a1 25 contentionprobe-docswrites-jdk25 docs 300000 2 0 engine100 insert,update,delete,new_order
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot0 graph 80000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot0 docs 300000 3 0 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot1 graph 80000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot1 docs 300000 3 1 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-graph-jdk21-rot2 graph 80000 3 2 engine100
./run.sh src/ScaleMix.java 98a1 21 scalemix-docs-jdk21-rot2 docs 300000 3 2 engine100
