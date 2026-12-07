#!/usr/bin/env bash
# REMOVE WHEN: this sweep's SUMMARY is read. The tail of rerun.sh for this copy (made with DRY=1 ./rerun.sh a77e4fef37 66e6cadca0 from the
# 6d7e4400a3 sweep, then compare_sweep.py's PREV pointed at the 6d7e4400a3 sweep by hand, because its PREV still named af98f36528's folder).
set -u; H=$HOME/build-scratch; NEW=66e6cadca0; D=$(cd "$(dirname "$0")" && pwd)
CTX=$(mktemp -d "$H/ctx-XXXXXX"); cp "$D/Dockerfile.image" "$CTX/Dockerfile"; cp -r "$H/jars-$NEW/arcadedb-lib" "$CTX/lib"; docker build -q -t arcadedb-snap:sweep-$NEW-ci "$CTX" > /dev/null; rm -rf "$CTX"
cd "$D"; chmod +x ./*.sh runners/*/*.sh
export GATE_WAIT=7200
./run-full.sh > run-full.log 2>&1;   echo "run-full rc=$? $(date +%H:%M)"
./chain-g.sh > chain-g.log 2>&1;     echo "chain-g rc=$? $(date +%H:%M)"
./chain-h.sh > chain-h.log 2>&1;     echo "chain-h rc=$? $(date +%H:%M)"
./chain-i.sh > chain-i.log 2>&1;     echo "chain-i rc=$? $(date +%H:%M)"
./post2.sh > post2.log 2>&1;         echo "post2 rc=$? $(date +%H:%M)"
./ab-chain-n.sh > ab-chain-n.log 2>&1; echo "ab-chain-n rc=$? $(date +%H:%M)"
python3 make_summary.py > /dev/null || echo "make_summary failed"
echo RERUN-DONE
