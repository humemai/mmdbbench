#!/usr/bin/env bash
# run the cost probe on both wheels, one after the other, nice 19, results in raw/cost-<wheel>.jsonl
set -u
D=$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124
for w in jvm native; do
    rm -f "$D/raw/cost-$w.jsonl"
    bash "$D/run_probe.sh" "$D/probe_cost.py" "$w" "$w" "$D/raw/cost-$w.jsonl" 5 >"$D/raw/cost-$w.log" 2>&1
done
echo done >"$D/raw/cost-done.flag"
