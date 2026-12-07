#!/usr/bin/env bash
# REMOVE WHEN: the indexed point-lookup regression between e5040d0339 and d9faba8ca3 is bisected, filed (or ruled out) and verified (README in this folder).
# chain.sh: self-steering timed bisect of the watch-lookup regression (regression watch: SQL point lookup by indexed id p50 B/A 1.279 on e5040d0339 -> d9faba8ca3, JDK 25; v2 2026-10-24: LookupProbe, gating figure SQL warm_ms; v1 step 0 with the sweep's WatchProbe was FLAT with CI 0.83-1.58 and is kept in ab/*-v1, chain-v1.log).
# Candidates (env.sh CAND, topological order, jar sets on disk): e5040d0339(0) 7691ae7571(282) 046db7b20e(289) 564fcc964f(305) 990b2127b1(319) 93a5781ed5(320) 4ffa8ca240(321) 98263fb1ad(322) e382db4fbc(325) d8ea9ec589(327) 3ff2a7ce14(329) d9faba8ca3(380).
# Step 0: base pair e5040d0339 (A) vs d9faba8ca3 (B). FLAT -> stop (BISECT-DONE no bisect). Then binary search lo=0 (FLAT by definition), hi=last (PRESENT): mid = (lo+hi)/2, pair A = e5040d0339 vs B = CAND[mid];
# PRESENT -> hi=mid, FLAT -> lo=mid. Verdicts (verdict.sh, gating figure SQL warm_ms): PRESENT = CI lower bound > 1.0 and median >= 1.10; FLAT = CI contains 1 or median < 1.05; WEAK (anything else, < 10 clean pairs, COLLISION, CI wider than 0.15):
# the step is rerun ONCE into ab/<A>-<B>-ab2; WEAK again -> stop (BISECT-DONE weak). Done when hi = lo + 1: BISECT-DONE bracket; the two are adjacent commits only when their topo positions differ by 1, else the bracket is reported (the parent decides on CI jar builds).
# Every step logs `STEP <a> <b> <verdict> <ratio> [lo, hi] pairs=<n>` to chain.log; the end writes `BISECT-DONE <bracket or reason>`.
# Resumable: the same command again (finished runs are kept). A timed study: start it with setsid nohup, NOT inside quiet_build; it takes the shared timed lock per round itself.
# Env: NIGHT_DRY=1: dry run (one step 0 round on CORES, default 14-15, under quiet_build, outputs in dry/, no timing claim); CHAIN_SIM=<file> (lines `<shaB> <VERDICT> <ratio> <lo> <hi> <pairs>`): steering test, no runs; CHAIN_DEADLINE_H (default 24).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
LOG=$H/chain.log; AB=$H/ab
if [ -n "${NIGHT_DRY:-}" ]; then LOG=$H/dry/chain.log; AB=$H/dry; mkdir -p "$H/dry"; export CORES=${CORES:-14-15} NROUNDS=0 MAXR=0 NIGHT_LOCK=${NIGHT_LOCK:-$HOME/build-scratch/lb-dry.lock} RW_RUN1=${RW_RUN1:-$H/run1-nowait.sh}; fi
[ -n "${CHAIN_SIM:-}" ] && LOG=${CHAIN_SIM_LOG:-/dev/null}
export NIGHT_DEADLINE=$(( $(date +%s) + ${CHAIN_DEADLINE_H:-24} * 3600 ))   # always our own: an inherited NIGHT_DEADLINE (a shell of the night queue) would end the study early
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
A=${CAND[0]}
# step B: runs (or simulates) the pair A vs $1; sets V (verdict word), LINE (the rest of the step line). Returns 0 and the verdict in V.
step() { local b=$1 tag=$2 out rc v
  if [ -n "${CHAIN_SIM:-}" ]; then local row; row=$(awk -v b="$b" -v t="$tag" '$1==b {n++; if (t=="" || n>1) {print; exit}}' "$CHAIN_SIM"); [ -n "$row" ] || { say "sim: no row for $b$tag"; exit 3; }
    set -- $row; V=$2; LINE="$3 [$4, $5] pairs=$6"; return 0; fi
  out=$AB/$A-$b$tag; OUT=$out bash "$H/run_ab.sh" "$A" "$b" > "$AB/run-$A-$b$tag.log" 2>&1; rc=$?
  case $rc in 0) ;; 75) say "BISECT-PAUSED deadline reached in step $A $b (rerun chain.sh to resume)"; exit 75;; *) say "BISECT-DONE run_ab.sh rc=$rc in step $A $b (see $AB/run-$A-$b$tag.log)"; exit $rc;; esac
  v=$(bash "$H/verdict.sh" "$out"); V=${v%% *}; LINE=${v#* }; return 0; }
# settle B: step, rerun once on WEAK (a different folder, fresh runs); logs the STEP line(s); leaves the verdict in V
settle() { local b=$1
  step "$b" ""; say "STEP $A $b $V $LINE"
  [ -n "${NIGHT_DRY:-}" ] && { say "dry run: one round on $CORES, the verdict above is plumbing only (WEAK = too few pairs, expected), no timing claim; stopping"; exit 0; }
  if [ "$V" = WEAK ] || [ "$V" = NODATA ]; then say "step $A $b is $V: rerun once"; step "$b" "-ab2"; say "STEP $A $b $V $LINE (ab2)"; fi
  if [ "$V" != PRESENT ] && [ "$V" != FLAT ]; then say "BISECT-DONE weak: step $A $b is $V twice, no verdict"; exit 0; fi; }
mkdir -p "$AB"; mkdir -p "$(dirname "$LOG")"
last=$(( ${#CAND[@]} - 1 )); lo=0; hi=$last
say "chain start: ${CAND[*]} (deadline $(date -d @"$NIGHT_DEADLINE" +%T))"
settle "${CAND[$hi]}"
[ "$V" = PRESENT ] || { say "BISECT-DONE no bisect: base pair $A ${CAND[$hi]} is $V on this driver"; exit 0; }
while [ $((hi - lo)) -gt 1 ]; do
  mid=$(( (lo + hi) / 2 )); settle "${CAND[$mid]}"
  if [ "$V" = PRESENT ]; then hi=$mid; else lo=$mid; fi
done
adj="not adjacent commits (topo positions ${POS[$lo]}..${POS[$hi]}): the parent decides on CI jar builds inside the range"
[ $(( POS[hi] - POS[lo] )) = 1 ] && adj="adjacent commits: ${CAND[$hi]} is the culprit"
extra=""; [ "${CAND[$hi]}" = d9faba8ca3 ] && [ "${CAND[$lo]}" = 3ff2a7ce14 ] && extra=" (ad9ebddead at 371 has no jar set: jars.sh in ../regression-sweep-d9faba8ca3-laptop-20261024)"
say "BISECT-DONE bracket ${CAND[$lo]}(${POS[$lo]}) FLAT .. ${CAND[$hi]}(${POS[$hi]}) PRESENT: $adj$extra"
