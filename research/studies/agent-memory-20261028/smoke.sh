#!/usr/bin/env bash
# REMOVE WHEN: the agent-memory-20261028 study is reported or dropped. smoke.sh: the MEASURE-queue smoke (cores 4,5, UNTIMED, minutes): prep a tiny world (N0 = 2000, 50 set queries, 2000-insert stream; its own directory
# ~/build-scratch/agent-memory-20261028-smoke, never the real $PREP) with every database variant, then run EVERY arm once through run_one.sh (unit n2000: 1000 turns of 1 insert + 4 queries, +1000 turns while a rebuild runs; the default effective
# threshold is 400 mutations, so the default run must see one rebuild). Prints the INFO lines of the first run, one RESULT line per arm, and exits nonzero unless all 7 arms printed CHECK ok (empty runs fail). The numbers mean nothing (no timing).
set -u
H=$(cd "$(dirname "$0")" && pwd); SB=$HOME/build-scratch/agent-memory-20261028-smoke
[ "$SB" = "$HOME/build-scratch/agent-memory-20261028-smoke" ] && [ -n "$HOME" ] && rm -rf "${SB:?}" && mkdir -p "$SB/logs" || { echo "smoke.sh: cannot prepare $SB" >&2; exit 1; }
export BASE=$SB PREP=$SB/prep WORK=$SB/work CPUS=4,5 PREP_CPUS=4,5 SMOKE_T=1000
. "$H/env.sh" || exit 1
bash "$H/prep.sh" 2000 2000 50 > "$SB/logs/prep.log" 2>&1; rc=$?; cat "$SB/logs/prep.log"
[ $rc = 0 ] || { echo "SMOKE FAIL: prep.sh rc $rc"; exit 1; }
want=0; ok=0; first=1
for a in $(arms_of n2000); do
  want=$((want + 1)); NAME=am-smoke-$a bash "$H/run_one.sh" n2000 "$a" > "$SB/logs/$a.txt" 2>&1; rc=$?
  if grep -a -q "^CHECK ok n2000.$a\$" "$SB/logs/$a.txt" && [ $rc = 0 ]; then ok=$((ok + 1)); else echo "SMOKE FAIL n2000 $a rc $rc:"; head -c 3500 "$SB/logs/$a.txt"; fi
  [ $first = 1 ] && { grep -a "^INFO" "$SB/logs/$a.txt" | cut -c1-500; first=0; }
  grep -a "^INFO config in force\|^INFO effective" "$SB/logs/$a.txt" | cut -c1-300
  grep -a "^SUMMARY" "$SB/logs/$a.txt" | sed 's/^SUMMARY/RESULT agentmem-smoke/' || echo "RESULT agentmem-smoke none arm $a"
done
echo "SMOKE $ok/$want arms CHECK ok"
[ "$want" = 7 ] && [ "$ok" = "$want" ] && echo "SMOKE ok" || { echo "SMOKE FAIL"; exit 1; }
