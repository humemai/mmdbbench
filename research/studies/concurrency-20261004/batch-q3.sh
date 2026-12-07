#!/usr/bin/env bash
# Draft repro: EdgeDeleteConflict (2 and 4 threads) on both JDKs, on newest main 0bb737d458 (CI jars) and on 98a1fd8134, heap 2g.
cd "$(dirname "$0")"
export HEAP=2g
while pgrep -f "batch-q[12][.]sh" >/dev/null; do [ $(date -u +%s) -ge $(date -u -d 14:45 +%s) ] && exit 3; sleep 5; done
./run.sh src/EdgeDeleteConflict.java 0bb7 25 edc-0bb7-jdk25-t2 2000 2
./run.sh src/EdgeDeleteConflict.java 0bb7 21 edc-0bb7-jdk21-t2 2000 2
./run.sh src/EdgeDeleteConflict.java 0bb7 25 edc-0bb7-jdk25-t4 2000 4
./run.sh src/EdgeDeleteConflict.java 0bb7 21 edc-0bb7-jdk21-t4 2000 4
./run.sh src/EdgeDeleteConflict.java 98a1 25 edc-98a1-jdk25-t2 2000 2
./run.sh src/EdgeDeleteConflict.java 98a1 21 edc-98a1-jdk21-t2 2000 2
