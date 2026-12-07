#!/usr/bin/env bash
# master3.sh: waits for post2.sh to finish (post.done), runs TsFresh9721 (the default configuration) on N, then the A/B timing chain at 2g in 3g.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
until [ -e "$S/post.done" ]; do sleep 60; done
XMX=1280m MEM=2g TMO=3000 "$S/run1.sh" "$S/src/TsFresh9721.java" "$H/jars-66e6cadca0/arcadedb-lib" 25 "$S/out/rerun/TsFresh9721.new-25"
echo "$(date +%T) TsFresh9721 main new rc=$?"
"$S/ab-chain-n.sh" > "$S/ab-chain-n.log" 2>&1
echo MASTER-DONE > "$S/master.done"
