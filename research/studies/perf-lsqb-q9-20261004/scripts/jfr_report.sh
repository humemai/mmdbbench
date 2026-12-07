#!/usr/bin/env bash
# jfr_report.sh RUNNAME [JDK]: print every JFR the run dumped (~/hunt-work/lsqb-20261004/jfr/RUNNAME/*.jfr) with
# --stack-depth 64 on the build cores and aggregate it with jfr_top.py into out/jfr-RUNNAME-<file>.txt.
set -euo pipefail
NAME=$1; JDK=${2:-25}
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
D=$HOME/hunt-work/lsqb-20261004/jfr/$NAME
for f in "$D"/*.jfr; do
  b=$(basename "$f" .jfr)
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -v "$D:/j" eclipse-temurin:$JDK-jdk \
    jfr print --events jdk.ExecutionSample --stack-depth 64 "/j/$b.jfr" > "$D/$b.print.txt"
  python3 "$N/scripts/jfr_top.py" "$D/$b.print.txt" 30 > "$N/out/jfr-$NAME-$b.txt"
  echo "== $b"; head -45 "$N/out/jfr-$NAME-$b.txt"
done
