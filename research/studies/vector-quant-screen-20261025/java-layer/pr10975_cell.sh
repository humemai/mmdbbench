#!/usr/bin/env bash
# pr10975_cell.sh JARS TAG: untimed prep of ArcadeData/arcadedb PR #10975 (BINARY search scored on one-bit codes, rerank k * rerankOversample; closes our #10968) for ONE engine build, called by
# tools/verify_on_merge.sh (CMD "bash <this> {JARS} {TAG}", JARS = ~/build-scratch/jars-<sha10>/arcadedb-lib, TAG = bin10968-<parent|merge>-<sha10>). README "BINARY search, PR 10975". Laptop, cores 14,15, MEASURE 1, NEED_GB 8, JOB_MEM_GB 9.
#   merge : variant L1MAIN=<sha10> (own classes / out / work dirs), L1BINRR=1 (the ad-BINARY rerank grid 0,2,5,10,20,50 is passed to the engine), arms ad-NONE ad-BINARY jv-FP32 jv-BQ; jv-FP32 / jv-BQ are LINKED
#            from the finished main variant (f8ae3a8e7f) when its jvector jar is byte-identical (sha256) to this build's, else prepared fresh; then the dry run dry_pr10975.sh; writes pr10975.merge-sha (read by q_time_pr10975.sh),
#            pr10975-prep-<sha10>-<cell>.OK, pr10975-dry-<sha10>.OK, then release_pr10975.sh.
#   parent: variant L1MAIN=<sha10>, arm ad-BINARY only, L1BINRR unset (the parent ignores the rerank argument for BINARY): calibration for the README table; writes pr10975-prep-<sha10>-<cell>.OK. Nothing timed.
# Fails loudly: every step is checked, exit 1 with a FAILED line on stderr. REMOVE WHEN: the pr10975 timed line is DONE in ../../../DECISIONS.md.
set -u; H=$(cd "$(dirname "$0")" && pwd); JARS=${1:?JARS dir}; TAG=${2:?TAG}; CELL=${CELL:-dbpedia-openai3-1536-100000}; REF=${REF:-f8ae3a8e7f}
die() { echo "$(date -Is) pr10975_cell FAILED: $*" >&2; exit 1; }
[ -d "$JARS" ] || die "no jars dir $JARS"
case $JARS in */jars-*/arcadedb-lib) S=${JARS%/arcadedb-lib}; S=${S##*/jars-};; *) die "JARS is not .../jars-<sha10>/arcadedb-lib: $JARS";; esac
[ ${#S} -eq 10 ] || die "sha10 '$S' from $JARS"
case $TAG in *-parent-$S) ROLE=parent;; *-merge-$S) ROLE=merge;; *) die "TAG '$TAG' is not NAME-parent-$S or NAME-merge-$S";; esac
bc=$(sed -n 's/^commit: //p' "$JARS/../BUILD-INFO.txt" 2> /dev/null); case $bc in "$S"*) ;; *) die "BUILD-INFO.txt commit '$bc' does not start with $S";; esac
export L1MAIN=$S; unset L1BINRR; [ "$ROLE" = merge ] && export L1BINRR=1
. "$H/env.sh"; [ "$MJARS" = "$JARS" ] || die "env.sh MJARS '$MJARS' != $JARS"
log=$H/prep-pr10975-$S-$CELL.out; P=$OUT/$CELL; W=$WORK/$CELL
echo "$(date -Is) pr10975_cell role=$ROLE sha=$S cell=$CELL jars=$JARS commit=$bc"
if [ "$ROLE" = merge ]; then printf '%s %s\n' "$S" "$(date -Is)" > "$H/pr10975.merge-sha.new" && mv "$H/pr10975.merge-sha.new" "$H/pr10975.merge-sha" || die "state file"; fi
# 1. classes of this variant (javac against THIS build's jars; the sources carry the L1BINRR guard)
bash "$H/build-main-layer.sh" > "$H/build-main-$S.out" 2>&1 && grep -q '^COMPILE ok' "$H/build-main-$S.out" || die "build-main-layer.sh (see $H/build-main-$S.out)"
mkdir -p "$P" "$W" || die mkdir
# 2. arms
LINKED=; if [ "$ROLE" = parent ]; then ARMS="ad-BINARY"; else
  ARMS="ad-NONE ad-BINARY"; RJ=$HOME/build-scratch/jars-$REF/arcadedb-lib; RO=$SCR/layer1-out-main-$REF/$CELL; RW=$SCR/layer1-work-main-$REF/$CELL
  a=$(sha256sum "$JARS"/jvector-*.jar | awk '{print $1}' | sort -u | tr '\n' ' '); b=$(sha256sum "$RJ"/jvector-*.jar 2> /dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')
  link=1; [ -n "$a" ] && [ "$a" = "$b" ] && [ -e "$H/main-prep-$REF-$CELL.OK" ] || link=0
  for arm in jv-FP32 jv-BQ; do
    for f in $arm.done $arm.build.log $arm.query.log; do [ -s "$RO/$f" ] || [ "$f" = "$arm.done" -a -e "$RO/$f" ] || link=0; done
    grep -q '"phase":"calib"' "$RO/$arm.query.log" 2> /dev/null && grep -q '"reached":true' "$RO/$arm.query.log" 2> /dev/null || link=0
    ls "$RW/$arm."* > /dev/null 2>&1 || link=0
  done
  if [ $link -eq 1 ]; then
    for arm in jv-FP32 jv-BQ; do
      for f in $arm.done $arm.build.log $arm.query.log; do [ -e "$P/$f" ] || [ -L "$P/$f" ] || ln -s "$RO/$f" "$P/$f" || die "link $f"; done
      for f in "$RW/$arm."*; do b=${f##*/}; [ -e "$W/$b" ] || [ -L "$W/$b" ] || ln -s "$f" "$W/$b" || die "link $b"; done
    done
    echo "linked jv-FP32 jv-BQ from the main variant $REF (same jvector jar sha256: $a)"; LINKED="jv-FP32 jv-BQ"
  else ARMS="$ARMS jv-FP32 jv-BQ"; LINKED=; echo "jvector jar differs from $REF's, or its prep is missing: jv-FP32 jv-BQ prepared fresh"; fi
fi
export ARMS; case $CELL in sift128-*) HEAP=${HEAP:-2g};; *1536*) HEAP=${HEAP:-5g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
# 3. prep (resumable: a done arm is skipped)
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
ok=1; for arm in $ARMS $LINKED; do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || { ok=0; echo "arm $arm not ok" >&2; }; done
[ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log" || die "prep rc=$rc ok=$ok (see $log)"
# 4. in force, not only written: on the merge the BINARY rerank grid must have reached the engine and changed what a search does
Q=$P/ad-BINARY.query.log; grep -q '"has_findNeighbors":true' "$Q" || die "ad-BINARY: engine has no findNeighbors"
echo "ad-BINARY index metadata rerankOversample: $(grep -h '"phase":"info"' "$Q" | grep -o 'rerankOversample[^,]*' | head -1)"
nrr=$(grep -h '"phase":"query"' "$Q" | sed -E 's/.*"rerank":(-?[0-9]+).*/\1/' | sort -u | wc -l)
if [ "$ROLE" = merge ]; then
  grep -q '"binary_rerank_passed":true' "$Q" || die "ad-BINARY: L1BINRR was not in force (no binary_rerank_passed in the info line)"
  [ "$nrr" -ge 6 ] || die "ad-BINARY swept $nrr rerank values, expected 6 (0,2,5,10,20,50)"
  for ef in 20 50; do nrec=$(grep -h '"phase":"query"' "$Q" | grep "\"ef\":$ef," | sed -E 's/.*"recall10":([0-9.]+).*/\1/' | sort -u | wc -l)
    echo "ad-BINARY ef=$ef: $nrec distinct recall@10 over the rerank grid"; done
  [ "$(grep -h '"phase":"query"' "$Q" | grep '"ef":20,' | sed -E 's/.*"recall10":([0-9.]+).*/\1/' | sort -u | wc -l)" -ge 2 ] || die "ad-BINARY ef=20: recall@10 identical for every rerank: the rerank argument is not in force (see $Q)"
else echo "parent ad-BINARY swept $nrr rerank value(s) (expected 1: the parent ignores the argument)"; fi
date -Is > "$H/pr10975-prep-$S-$CELL.OK"; echo "$(date -Is) pr10975 prep $S $CELL ok; calib: $(for arm in $ARMS $LINKED; do echo -n "$arm=$(l1_calib "$P/$arm.query.log") "; done)"
# 5. dry run of the timed script (merge only), then release the timed queue line
if [ "$ROLE" = merge ]; then bash "$H/dry_pr10975.sh" || die "dry_pr10975.sh"; fi
bash "$H/release_pr10975.sh"; echo "$(date -Is) pr10975_cell $TAG OK"; exit 0
