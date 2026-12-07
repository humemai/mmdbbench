#!/usr/bin/env bash
# Tiny detached waiter (NOT under the wrapper; it only sleeps, reads files and starts the next quiet_build job):
# 1. waits for CHAIN-DONE in warmup_chain.out; 2. picks the triggering reads from bisect-warm-*.txt (first op in the order hop2, hop3f, hop1, point with
# >= 3 of 10 runs leaving rows; none alone => the full warm-up point,hop1,hop2,hop3f) and writes standalone_reads.txt; 3. launches standalone_runs.sh
# through quiet_build (NEED_GB=7, wrapper default cores) and waits for its STANDALONE-DONE line; 4. fills the issue draft with fill_draft.py.
# Done-line (waiter.out): WAITER-DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); Q=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
until grep -q 'CHAIN-DONE' "$H/warmup_chain.out" 2>/dev/null; do sleep 60; done
grep -q 'CHAIN-DONE rc=0' "$H/warmup_chain.out" || { echo "$(date +%T) chain failed; standalone not started (see warmup_chain.out)"; echo "WAITER-DONE rc=1"; exit 1; }
reads=point,hop1,hop2,hop3f
for op in hop2 hop3f hop1 point; do
  f="$H/bisect-warm-$op.txt"; [ -s "$f" ] || continue
  if [ "$(grep '^RESULT' "$f" | grep -vc 'leftover_persons=0 leftover_edges=0')" -ge 3 ]; then reads=$op; break; fi
done
echo "$reads" > "$H/standalone_reads.txt"; echo "$(date +%T) standalone reads: $reads"
NEED_GB=7 setsid nohup bash "$Q" bash "$H/standalone_runs.sh" > "$H/standalone_runs.out" 2>&1 < /dev/null &
echo "$(date +%T) standalone job launched (pid $!)"
until grep -q 'STANDALONE-DONE\|STUDY FAILED\|FATAL' "$H/standalone_runs.out" 2>/dev/null; do sleep 60; done
grep -q STANDALONE-DONE "$H/standalone_runs.out" || { echo "$(date +%T) standalone failed; draft not filled (see standalone_runs.out)"; echo "WAITER-DONE rc=1"; exit 1; }
python3 "$H/fill_draft.py" && echo "$(date +%T) draft filled"
echo "WAITER-DONE rc=0"
