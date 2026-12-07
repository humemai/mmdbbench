#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# final.sh: the minimal cases on 4 build/JDK configs (fresh database per case), then summary.  Started with nohup; PID in out/pids.txt
cd "$(dirname "$0")"
FRESH=1 QTMO=4 ./run_all.sh out/final.jsonl out/final
FRESH=1 QTMO=4 ./run_builds.sh out/final.jsonl out/final
python3 -I summary.py > /dev/null
echo finished > out/final.all.done
