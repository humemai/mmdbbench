#!/usr/bin/env bash
# REMOVE WHEN: the agent-memory-20261028 study is reported or dropped. smoke_java.sh: the MEASURE-queue DRY RUN of the engine-API arm `java-default` (README amendment 2026-10-30, second). Cores = HEAVY_CPUS of the queue line (14,15), UNTIMED, minutes.
# Preps a tiny world (N0 = 2000, 50 set queries, 2000-insert stream; its own directory ~/build-scratch/agent-memory-20261030-javasmoke, never the real $PREP; only the `def` database variant, ARMS_ONLY=default,java-default),
# then runs the Python arm `default` and the Java arm `java-default` once each through run_one.sh (unit n2000: 1000 turns of 1 insert + 4 queries, +1000 turns while a rebuild runs; the default effective threshold is 400 mutations, so one rebuild).
# Prints both SUMMARY lines (as RESULT agentmem-javasmoke lines) and exits nonzero unless BOTH printed CHECK ok, the Java run read the same engine build as the Python run, and the two agree on the things that must not differ
# (read-your-writes misses and short reads both 0, same number of turns, recall10 within 0.02). The numbers mean nothing (no timing). Compile errors of AgentMemoryJava.java show here first (the file was written without being compiled).
set -u
H=$(cd "$(dirname "$0")" && pwd); SB=$HOME/build-scratch/agent-memory-20261030-javasmoke
[ "$SB" = "$HOME/build-scratch/agent-memory-20261030-javasmoke" ] && [ -n "$HOME" ] && rm -rf "${SB:?}" && mkdir -p "$SB/logs" || { echo "smoke_java.sh: cannot prepare $SB" >&2; exit 1; }
export BASE=$SB PREP=$SB/prep WORK=$SB/work CPUS=${HEAVY_CPUS:-14,15} PREP_CPUS=${HEAVY_CPUS:-14,15} SMOKE_T=1000 ARMS_ONLY=default,java-default   # HEAVY_CPUS comes from the MEASURE-QUEUE line (quiet_build)
. "$H/env.sh" || exit 1
bash "$H/prep.sh" 2000 2000 50 > "$SB/logs/prep.log" 2>&1; rc=$?; tail -n 12 "$SB/logs/prep.log"
[ $rc = 0 ] || { echo "SMOKE FAIL: prep.sh rc $rc"; exit 1; }
ok=0
for a in default java-default; do
  NAME=am-javasmoke-$a bash "$H/run_one.sh" n2000 "$a" > "$SB/logs/$a.txt" 2>&1; rc=$?
  if grep -a -q "^CHECK ok n2000.$a\$" "$SB/logs/$a.txt" && [ $rc = 0 ]; then ok=$((ok + 1)); else echo "SMOKE FAIL n2000 $a rc $rc:"; head -c 6000 "$SB/logs/$a.txt"; fi
  grep -a "^INFO" "$SB/logs/$a.txt" | cut -c1-420 | head -n 12
  grep -a "^SUMMARY" "$SB/logs/$a.txt" | sed 's/^SUMMARY/RESULT agentmem-javasmoke/' || echo "RESULT agentmem-javasmoke none arm $a"
done
eb() { grep -a -o 'engine_build [^ ]*' "$SB/logs/$1.txt" | head -1; }
rv() { grep -a "^RESULT $2 " "$SB/logs/$1.txt" | head -1 | cut -d' ' -f3; }
fail=0
[ -n "$(eb default)" ] && [ "$(eb default)" = "$(eb java-default)" ] || { echo "SMOKE FAIL: engine build differs or is missing: '$(eb default)' vs '$(eb java-default)'"; fail=1; }
# numeric, not text: the Java arm prints 0.00000 where the Python arm prints 0
for m in ryw_miss short_reads; do awk -v v="$(rv java-default $m)" 'BEGIN { exit !(v != "" && v + 0 == 0) }' || { echo "SMOKE FAIL: java-default $m = $(rv java-default $m)"; fail=1; }; done
# the stopping rule (README workload 5) runs on past T while a rebuild is in progress, at most T more turns here, so the two arms
# legitimately stop at different turns (a faster rebuild reaches another window): each must lie in [T, 2T], not equal the other
for a in default java-default; do awk -v v="$(rv $a turns)" -v t="$SMOKE_T" 'BEGIN { exit !(v != "" && v + 0 >= t && v + 0 <= 2 * t) }' || { echo "SMOKE FAIL: $a turns $(rv $a turns) outside [$SMOKE_T, $((2 * SMOKE_T))]"; fail=1; }; done
awk -v a="$(rv default recall10)" -v b="$(rv java-default recall10)" 'BEGIN { d = a - b; if (d < 0) d = -d; exit !(a != "" && b != "" && d <= 0.02) }' || { echo "SMOKE FAIL: recall10 differs: $(rv default recall10) vs $(rv java-default recall10)"; fail=1; }
echo "SMOKE $ok/2 runs CHECK ok"
[ "$ok" = 2 ] && [ "$fail" = 0 ] && echo "SMOKE ok" || { echo "SMOKE FAIL"; exit 1; }
