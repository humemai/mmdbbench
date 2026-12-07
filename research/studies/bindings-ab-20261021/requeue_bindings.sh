#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study is finished and its tables are in bindings/python/docs (with the rest of this folder). Runs ON MINI (~/ab-2610/repros/bindings-ab-20261021/).
# requeue_bindings.sh: ONE waiting runner (sleep loop, no CPU), written 2026-10-23 after the qMA05 incident (README "2026-10-23 incident": tiers 1-7 and 9 ran 135 empty pairs because py.sh forced
# Python 3.12 on a cp314 wheel). It re-runs the lost tiers with a cp312 wheel in the slot AFTER the native-scale study: starts when STATUS.txt has the line `native-scale END` (or `native-scale: not started`),
# NOT after qMA06 (the native-scale gate needs every stage/job process gone, so this waiter must never be named qMA*.sh / *_job.sh / run_ab.sh / plan.sh: native-scale's gate would wait for it forever).
# Order (priority): tier 1, tier 2, tier 8 ENGINE=main (the 26.10.2 half is done: out/bindings-engine-26.10.2), tier 3, tier 5, tier 7; each plan.sh call stops starting pairs at conf/deadline (Oct 26 18:00 KST) and
# the whole thing ends there (no new tier after it). Output: out/bindings-r2 (tiers 1,2,3,5,7), out/bindings-engine-main (tier 8; plan.sh decides that dir). The empty out/bindings of qMA05 stays as evidence.
# Guard: run_ab.sh/py.sh abort loudly (exit 4, `bindings ABORT` line in STATUS.txt) when runs produce no RESULT line or py.sh refuses the wheel; this script then ends the rest.
# Cancel: touch ~/ab-2610/conf/skip-bindings-r2 (before the start: SKIP; running: no new tier starts, the current plan.sh call goes on; kill that plan.sh for an immediate stop).
# Markers: STATUS.txt `bindings-r2 START/tier N start/tier N rc=/ALL-DONE` (the marker `bindings-r2 ALL-DONE` is what jvcall_last.sh waits for).
# Start from BASH (zsh nices a & job): setsid nohup bash ~/ab-2610/repros/bindings-ab-20261021/requeue_bindings.sh > /dev/null 2>&1 < /dev/null &
set -u
AB=$HOME/ab-2610; S=$HOME/STATUS.txt; ID=bindings-r2; P=$AB/repros/bindings-ab-20261021
. "$AB/lib/stage_lib.sh"
W=$AB/scratch/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
WSHA=3da4ab1a01dc7e4a36c17e25e79df496243daf6ba7190a249759bd21c3c0a753   # CI wheel of 2817fd1c3f (the commit conf/wheel-main meant), Python 3.12, same jars as the cp314 file
say "$ID: armed (PID $$): waits for the native-scale END line, then tiers 1 2 8(main) 3 5 7 with $(basename "$W") until conf/deadline; cancel: conf/skip-$ID"
until grep -q '\] native-scale END ' "$S" 2>/dev/null || grep -q '\] native-scale: not started' "$S" 2>/dev/null; do [ -e "$AB/conf/skip-$ID" ] && break; sleep 60; done
sleep 60   # native-scale's EXIT trap writes END first, then exits
trap 'stop_sampler; echo "$ID ALL-DONE" >> "$S"' EXIT
LOG=$AB/out/logs/$ID.log
[ -f "$W" ] && [ "$(sha256sum "$W" | cut -d' ' -f1)" = "$WSHA" ] || { say "$ID ABORT: wheel missing or sha256 differs ($W)"; exit 3; }
exec 7> "$AB/lanes/fallback.lock"; flock -w 3600 7 || { say "$ID ABORT: fallback.lock busy for 1 h"; exit 3; }
prelude "bindings study rerun (tiers 1 2 8-main 3 5 7, cp312 wheel $(echo "$WSHA" | cut -c1-12)) in the slot after native-scale" || exit 0
export OUT=$AB/out/bindings-r2 STATUS_FILE=$S WHEEL=$W
for t in 1 2 8 3 5 7; do
  deadline_passed && { say "$ID: conf/deadline reached before tier $t: stopping"; break; }
  [ -e "$AB/conf/skip-$ID" ] && { say "$ID: conf/skip-$ID appeared: stopping before tier $t"; break; }
  say "$ID: tier $t start"
  if [ "$t" = 8 ]; then ENGINE=main taskset -c "$AB_HELPERS" "$P/plan.sh" run 8 >> "$LOG" 2>&1; else taskset -c "$AB_HELPERS" "$P/plan.sh" run "$t" >> "$LOG" 2>&1; fi
  rc=$?; say "$ID: tier $t rc=$rc"
  [ "$rc" = 4 ] && { say "$ID ABORT: tier $t produced no results (see $LOG and the run .log files); the remaining tiers are NOT run"; break; }
done
say "$ID finished"   # the EXIT trap writes the marker
