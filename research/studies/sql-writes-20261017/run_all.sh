#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# run_all.sh CASES PREFIX -> PREFIX.{arc,arci,arcc,arcci,duck,lite}.jsonl, then compare (ArcadeDB main a759246daa on JDK 25; oracles via uv).  env LIB JDK TAG QTMO
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; C=$1; P=$2
./arcw.sh "$C" "$P.arc.jsonl" prop 0 > "$P.arc.log" 2>&1
./arcw.sh "$C" "$P.arci.jsonl" prop 1 > "$P.arci.log" 2>&1
./arcw.sh "$C" "$P.arcc.jsonl" catch 0 > "$P.arcc.log" 2>&1
./arcw.sh "$C" "$P.arcci.jsonl" catch 1 > "$P.arcci.log" 2>&1
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with duckdb python -I run_oracles_w.py "$C" "$P" > "$P.oracles.log" 2>&1
python3 -I compare_w.py "$C" "$P" -v > "$P.counts.txt" 2>&1
echo finished > "$P.done"
