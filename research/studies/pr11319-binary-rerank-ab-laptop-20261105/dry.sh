#!/usr/bin/env bash
# dry.sh: plumbing dry run of the TIMED script of the pr11319 study at micro scale (README "Dry run"). Prep of sift128-10000 (200 queries; arms ad-BINARY ad-NONE jv-BQ built fresh by the BASE engine in a private tree,
# recall waived: 1-bit codes do not reach 0.95 on SIFT), then identity check, the answer check on engines A, B and Z, and run_ab.sh with PR_DRY=1 NIGHT_DRY=1 (no gates, no claims), a PRIVATE lock, cores 14,15 (never 6,7),
# rounds 0..1, short JMH. It exercises everything the real cell uses (the 7 arms, both engine jars, identity and object-header checks, per-arm metrics, score.py). No number of it is kept or cited; the dry cell cannot give a verdict
# (WEAK by construction: 1 clean pair). Writes dry.OK and calls release.sh on success. Needs build.sh done (classes) and ENGINES.sha256 (identity.sh make). MEASURE 0: cores 14,15, NEED_GB=4 JOB_MEM_GB=5.
set -u; H=$(cd "$(dirname "$0")" && pwd); export PR11319_SCR=${DRY_DIR:-$HOME/build-scratch/pr11319-dry}; D=$PR11319_SCR
[ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1
. "$H/env.sh" || exit 1; CELL=sift128-10000; export CELL NQ=200 HEAP=2g
fail() { echo "dry run FAILED: $*" >&2; tail -5 "$D/time.out" 2> /dev/null >&2; exit 1; }
rm -f "$H/dry.OK"
bash "$H/identity.sh" check > "$D/identity.out" 2>&1 || fail "identity check (see $D/identity.out)"
[ -e "$CLS/vq/AnswerCheck.class" ] || fail "no classes in $CLS (run build.sh first)"
DRY=1 MARK_DIR=$D bash "$H/prep.sh" "$CELL" > "$D/prep.run.out" 2>&1 || fail "prep (see $D/prep.run.out)"
! grep -q '^FAILED' "$D/prep.run.out" || fail "an arm failed in prep"
PR_DRY=1 NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" OUT=ab bash "$H/run_ab.sh" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab; ok=1
chk() { ok=0; echo "dry: $1" >&2; }
for arm in ad-BINARY ad-BINARY-head ad-BINARY-aa; do for m in lat qps1 qpsN; do [ -s "$A/$arm.$m.1.json" ] && [ -s "$A/$arm.$m.1.meta" ] || chk "$arm $m round 1 not timed"; done; done
for arm in jv-BQ jv-BQ-head ad-NONE ad-NONE-head; do [ -s "$A/$arm.lat.1.json" ] || chk "$arm lat round 1 not timed"; done
for fig in lat50-ad-BINARY-vs-ad-BINARY-head lat50-ad-BINARY-vs-ad-BINARY-aa lat50-jv-BQ-vs-jv-BQ-head lat50-ad-NONE-vs-ad-NONE-head qpsN-ad-BINARY-vs-ad-BINARY-head; do [ -s "$A/fig-$fig.jsonl" ] || chk "figure $fig missing"; done
grep -q '^identity: engine jars A ' "$A/arms.txt" || chk "no identity line in arms.txt"
grep -Eq '^jvm default object headers: .*UseCompactObjectHeaders[[:space:]]+=[[:space:]]+false' "$A/arms.txt" || chk "no default-object-headers line in arms.txt"
grep -q '^answer check ' "$A/arms.txt" && [ -s "$A/answer-check.OK" ] || chk "no answer-check.OK / arms.txt answer line"
[ "$(grep -c '^arm .* engine .* sha256 ' "$A/arms.txt")" -eq 7 ] && [ "$(grep '^arm .* engine .* sha256 ' "$A/arms.txt" | awk '{print $6}' | sort -u | wc -l)" -eq 2 ] || chk "arms.txt does not list 7 arms on exactly 2 distinct engine jars"
grep -q '^arm ad-BINARY-head engine' "$A/arms.txt" && ! grep '^arm ad-BINARY-head engine' "$A/arms.txt" | grep -q "$(sha256sum < "$ENGINE_A" | cut -c1-16)" || chk "ad-BINARY-head is not on the head engine jar"
[ -s "$A/results.json" ] && [ -s "$A/score.md" ] || chk "score.py wrote no results.json / score.md"
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q '^ALLDONE' "$D/time.out"; then
  date -Is > "$H/dry.OK"; echo "$(date -Is) pr11319 dry run ok ($D/time.out)"; bash "$H/release.sh"; exit 0
fi
fail "rc=$rc ok=$ok (see $D/time.out)"
