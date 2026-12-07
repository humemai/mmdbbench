#!/usr/bin/env bash
# prep_jvgap_cell.sh CELL: UNTIMED prep of the jvgap study (README "ArcadeDB vs raw jvector after #11006 and #11103") for one cell, on the jars of upstream main 614090f38f (L1MAIN, MANIFEST-jvgap-614090f38f.txt).
#   sift128-100000                : arm ad-NONE fresh (build + query + calibration); jv-FP32 LINKED from the finished main variant f8ae3a8e7f. jv-BQ and ad-BINARY are not part of this cell (README: 1-bit codes never reach recall 0.95 on SIFT).
#   dbpedia-openai3-1536-100000   : arms ad-NONE and ad-BINARY fresh (L1BINRR=1: the BINARY rerank grid 0,2,5,10,20,50 reaches the engine, as in the PR 10975 cell); jv-FP32 and jv-BQ LINKED from f8ae3a8e7f.
# The link needs: the jvector jar of this build byte-identical (sha256) to f8ae3a8e7f's, that variant's main-prep OK marker, and per arm its done marker, logs, a calib line with reached=true and its work files; otherwise the jv arm is
# prepared fresh here (slower, same calibration rule). Pattern of pr10975_cell.sh (merge role). The classes must exist (the MEASURE build line: L1MAIN=614090f38f bash build-main-layer.sh). Laptop, cores 14,15, MEASURE 0.
# Writes prep-jvgap-<sha10>-<cell>.out and jvgap-prep-<sha10>-<cell>.OK (which arms were linked, the calibrations), then calls release_jvgap.sh. Fails loudly: exit 1 with a FAILED line. REMOVE WHEN: the jvgap timed lines are DONE in ../../../DECISIONS.md.
set -u; H=$(cd "$(dirname "$0")" && pwd); CELL=${1:?cell}; S=614090f38f; REF=f8ae3a8e7f
die() { echo "$(date -Is) prep_jvgap_cell FAILED: $*" >&2; exit 1; }
case $CELL in sift128-100000) ARMS="ad-NONE"; JVARMS="jv-FP32"; HEAP=${HEAP:-2g};; dbpedia-openai3-1536-100000) ARMS="ad-NONE ad-BINARY"; JVARMS="jv-FP32 jv-BQ"; HEAP=${HEAP:-5g};; *) die "cell '$CELL' is not pre-registered";; esac
export L1MAIN=$S L1BINRR=1 HEAP; . "$H/env.sh"
JARS=$MJARS; [ -d "$JARS" ] || die "no jars dir $JARS"
bc=$(sed -n 's/^commit: //p' "$JARS/../BUILD-INFO.txt" 2> /dev/null); case $bc in "$S"*) ;; *) die "BUILD-INFO.txt commit '$bc' does not start with $S";; esac
MJ=$H/MANIFEST-jvgap-$S.txt; [ -s "$MJ" ] || die "no $MJ"
( cd "$JARS" && grep -E '^[0-9a-f]{64}  .*\.jar$' "$MJ" | sha256sum -c --quiet - ) || die "jars in $JARS differ from $MJ"
[ -e "$CLS/vq/Layer1Main.class" ] || die "no classes in $CLS (run the MEASURE build line first: L1MAIN=$S bash build-main-layer.sh)"
[ ! -e "$CLS/vq/LuArm.class" ] || die "LuArm in the classes"
log=$H/prep-jvgap-$S-$CELL.out; P=$OUT/$CELL; W=$WORK/$CELL; mkdir -p "$P" "$W" || die mkdir
echo "$(date -Is) prep_jvgap_cell cell=$CELL sha=$S jars=$JARS commit=$bc arms=$ARMS linked-candidates=$JVARMS heap=$HEAP"
# 1. link jv arms from the main variant of f8ae3a8e7f (same jvector jar), else prepare them fresh
RJ=$HOME/build-scratch/jars-$REF/arcadedb-lib; RO=$SCR/layer1-out-main-$REF/$CELL; RW=$SCR/layer1-work-main-$REF/$CELL
a=$(sha256sum "$JARS"/jvector-*.jar | awk '{print $1}' | sort -u | tr '\n' ' '); b=$(sha256sum "$RJ"/jvector-*.jar 2> /dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')
link=1; [ -n "$a" ] && [ "$a" = "$b" ] && [ -e "$H/main-prep-$REF-$CELL.OK" ] || link=0
for arm in $JVARMS; do
  for f in $arm.done $arm.build.log $arm.query.log; do [ -s "$RO/$f" ] || { [ "$f" = "$arm.done" ] && [ -e "$RO/$f" ]; } || link=0; done
  grep -q '"phase":"calib"' "$RO/$arm.query.log" 2> /dev/null && grep -q '"reached":true' "$RO/$arm.query.log" 2> /dev/null || link=0
  ls "$RW/$arm."* > /dev/null 2>&1 || link=0
done
LINKED=; FRESH=$ARMS
if [ $link -eq 1 ]; then
  for arm in $JVARMS; do
    for f in $arm.done $arm.build.log $arm.query.log; do [ -e "$P/$f" ] || [ -L "$P/$f" ] || ln -s "$RO/$f" "$P/$f" || die "link $f"; done
    for f in "$RW/$arm."*; do bn=${f##*/}; [ -e "$W/$bn" ] || [ -L "$W/$bn" ] || ln -s "$f" "$W/$bn" || die "link $bn"; done
  done
  LINKED=$JVARMS; echo "linked $JVARMS from the main variant $REF (same jvector jar sha256: $a)"
else FRESH="$ARMS $JVARMS"; echo "jvector jar differs from $REF's, or a jv arm of its prep is missing or unreached: $JVARMS prepared fresh"; fi
# 2. prep (resumable: a done arm is skipped)
export ARMS="$FRESH"; bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
ok=1; for arm in $FRESH $LINKED; do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || { ok=0; echo "arm $arm not ok" >&2; }; done
[ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log" || die "prep rc=$rc ok=$ok (see $log)"
# 3. in force, not only written
Q=$P/ad-NONE.query.log; grep -q '"has_findNeighbors":true' "$Q" || die "ad-NONE: the engine has no findNeighbors"
grep -q '"reached":true' "$Q" || die "ad-NONE never reached recall@10 0.95 (see $Q)"
if [ "$CELL" != sift128-100000 ]; then
  Q=$P/ad-BINARY.query.log; grep -q '"binary_rerank_passed":true' "$Q" || die "ad-BINARY: L1BINRR was not in force (no binary_rerank_passed in the info line)"
  nrr=$(grep -h '"phase":"query"' "$Q" | sed -E 's/.*"rerank":(-?[0-9]+).*/\1/' | sort -u | wc -l); [ "$nrr" -ge 6 ] || die "ad-BINARY swept $nrr rerank values, expected 6 (0,2,5,10,20,50)"
  [ "$(grep -h '"phase":"query"' "$Q" | grep '"ef":20,' | sed -E 's/.*"recall10":([0-9.]+).*/\1/' | sort -u | wc -l)" -ge 2 ] || die "ad-BINARY ef=20: recall@10 identical for every rerank: the rerank argument is not in force (see $Q)"
fi
{ echo "$(date -Is) jvgap prep $S $CELL ok; fresh: $FRESH; linked: ${LINKED:-none}"; for arm in $FRESH $LINKED; do echo "calib $arm = $(l1_calib "$P/$arm.query.log") reached=$(l1_reached "$P/$arm.query.log")"; done; } > "$H/jvgap-prep-$S-$CELL.OK" || die "OK marker"
cat "$H/jvgap-prep-$S-$CELL.OK"; bash "$H/release_jvgap.sh"; echo "$(date -Is) prep_jvgap_cell $CELL OK"; exit 0
