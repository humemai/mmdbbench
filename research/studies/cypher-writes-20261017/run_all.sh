#!/usr/bin/env bash
# run_all.sh CASES PREFIX   -> PREFIX.{arc,arcauto,neo,lad}.jsonl and PREFIX.done  (env LIB JDK TAG as arc2.sh)
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; C=$1; P=$2
./neo_up.sh >/dev/null
./arc2.sh "$C" "$P.arc.jsonl" tx > "$P.arc.log" 2>&1
./arc2.sh "$C" "$P.arcauto.jsonl" auto > "$P.arcauto.log" 2>&1
for i in 1 2 3 4 5 6 7 8 9 10; do python3 -I -c "import socket;socket.create_connection(('127.0.0.1',17688),2)" 2>/dev/null && break; sleep 5; done
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with neo4j==6.3.1 python run_neo4j_w.py "$C" "$P.neo.jsonl" > "$P.neo.log" 2>&1
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with ladybug==0.21.2 python run_ladybug_w.py "$C" "$P.lad.jsonl" > "$P.lad.log" 2>&1
echo finished > "$P.done"
