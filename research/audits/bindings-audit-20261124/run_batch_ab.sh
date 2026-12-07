#!/usr/bin/env bash
set -u
D=$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124
for w in jvm native; do
    rm -f "$D/raw/batch-ab-$w.jsonl"
    bash "$D/run_probe.sh" "$D/probe_batch_ab.py" "$w" "$w" "$D/raw/batch-ab-$w.jsonl" 11 >"$D/raw/batch-ab-$w.log" 2>&1
done
echo done >"$D/raw/batch-ab-done.flag"
