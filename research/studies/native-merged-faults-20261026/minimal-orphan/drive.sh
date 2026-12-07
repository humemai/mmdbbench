#!/usr/bin/env bash
# drive.sh java LIBDIR | drive.sh python ENVDIR   Runs the writer, kill -9s it after "edges flushed", then runs the check in a fresh process. Cores 0-3.
set -u
H=$(dirname "$(readlink -f "$0")"); MODE=$1; X=$2; W=$(mktemp -d); DB=$W/db
if [ "$MODE" = java ]; then RUNW=(java -cp "$X/*" $H/Writer.java $DB); RUNC=(java -cp "$X/*" $H/Check.java $DB)
else cd "$X"; RUNW=(uv run --frozen python -u $H/writer.py $DB); RUNC=(uv run --frozen python -u $H/check.py $DB); fi
setsid taskset -c 0-3 "${RUNW[@]}" > $W/writer.out 2>&1 < /dev/null &
P=$!
for i in $(seq 1 240); do grep -q "edges flushed" $W/writer.out && break; sleep 0.5; done
grep -c "edges flushed" $W/writer.out | sed 's/^/edges-flushed lines: /'
kill -9 -- -$P; sleep 1
echo "--- killed; check in a fresh process"
taskset -c 0-3 "${RUNC[@]}" 2>&1 | grep -vE '^\s*$|INFO|WARNI|SLF4J|WARNING'
rm -rf $W
