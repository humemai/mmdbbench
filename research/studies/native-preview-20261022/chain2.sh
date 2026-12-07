#!/usr/bin/env bash
# waits for: parity chain done, v3 image built; then the measurement as one quiet_build job; then README regenerated and committed.
H=$(cd "$(dirname "$0")" && pwd); cd $H
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
until { [ -e chain.done ] || [ -e chain.stop ]; } && [ -e $HOME/build-scratch/native-lib/preview-v3/build.done ] || ! kill -0 ${V3_PID:?} 2>/dev/null; do sleep 30; done
[ -f $HOME/build-scratch/native-lib/preview-v3/libarcadedb.so ] || { echo "v3 image missing" > chain2.stop; exit 1; }
NEED_GB=4 JOB_MEM_GB=6 $QB bash measure.sh > measure.out 2>&1
until [ -e finish.done ]; do sleep 20; done
python3 mkreadme.py
N=$HOME/repos/humemai/arcadedb-embedded-python/.notes
git -C $N add -f bench/repros/native-preview-20261022/README.md bench/repros/native-preview-20261022/mkreadme.py bench/repros/native-preview-20261022/measure.sh bench/repros/native-preview-20261022/summarize.py bench/repros/native-preview-20261022/chain2.sh bench/repros/native-preview-20261022/measure-summary.txt bench/repros/native-preview-20261022/measure-out
git -C $N commit -q -m "native-preview: compatibility vs v3 image measurement

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | tail -1
echo CHAIN2_DONE > chain2.done
