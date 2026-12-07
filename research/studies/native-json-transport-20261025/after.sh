#!/usr/bin/env bash
# Waits for the measurement chain (ALLDONE), runs packcost.py through quiet_build (cores 8-13), regenerates the README results block and commits
# (explicit paths, never pushes). Started by the agent with nohup setsid; results land in README.md.
set -u; A=$(cd "$(dirname "$0")" && pwd); cd "$A"; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
until [ -f ALLDONE ]; do sleep 30; done
HEAVY_CPUS=8-13 NEED_GB=4 JOB_MEM_GB=4 bash ../../tools/quiet_build.sh bash -c "$PY -I $A/packcost.py > $A/packcost.json" > after.log 2>&1
bash ./finish.sh >> after.log 2>&1
N=$(du -sk out/*.log | awk '{s+=$1} END{print s}'); L=""; [ "${N:-0}" -lt 3000 ] && L="out/*.log"
git -C ../../.. add bench/repros/native-json-transport-20261025/README.md bench/repros/native-json-transport-20261025/results.md bench/repros/native-json-transport-20261025/verdict.json bench/repros/native-json-transport-20261025/packcost.json bench/repros/native-json-transport-20261025/chain.log $(ls out/*.json out/*.gcsum out/*.rc $L 2>/dev/null | sed "s#^#bench/repros/native-json-transport-20261025/#") >> after.log 2>&1
git -C ../../.. commit -q -m "native JSON transport study: results, verdict and bounded gain (generated)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" >> after.log 2>&1
date -Is > AFTERDONE
