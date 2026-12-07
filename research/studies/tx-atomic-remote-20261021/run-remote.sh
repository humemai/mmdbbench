#!/usr/bin/env bash
# REMOVE WHEN: the remote tx-atomicity check of 2026-10-21 is read and any finding filed or dropped
# run-remote.sh <sha10> <jdk> [extra txremote args]  -> out/<sha10>-<jdk>.{http,bolt}.jsonl (server from run-server.sh must be up; cores 8-11)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; shift 2
for p in http bolt; do
  taskset -c 8-11 nice -n 10 uv run --no-project --with neo4j==6.3.1 --with requests python "$D/txremote.py" $p "$D/../tx-atomic-20261021/cases.jsonl" "$D/out/$S-$J.$p.jsonl" \
    --embedded "$D/../tx-atomic-20261021/out/$S-$J.jsonl" "$@" > "$D/out/$S-$J.$p.log" 2>&1
done
echo REMOTE-RUN-DONE
