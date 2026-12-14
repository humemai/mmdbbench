#!/usr/bin/env bash
# stop_all.sh: stop this sweep's driver scripts and containers. Freezes every matching process first (SIGSTOP) so no parent can start the next step, then kills them.
D=regression-sweep-f06711687a-20261011
pids=$( (pgrep -f "$D/"; pgrep -f "bash \./(run-full|run-all|run-rest|ab-chain-n|crash-hunt|chain[a-z-]*)\.sh") | sort -u | grep -v "^$$\$")
for p in $pids; do kill -STOP "$p" 2>/dev/null; done
for p in $pids; do kill -9 "$p" 2>/dev/null; done
sleep 1
for n in $(docker ps -a --filter 'name=sweep-f067-' --format '{{.Names}}'); do docker rm -f -v "$n" >/dev/null 2>&1; done
docker ps -a --format '{{.Names}}' | grep -E '^(wad-|vh-)' | xargs -r docker rm -f -v >/dev/null 2>&1
