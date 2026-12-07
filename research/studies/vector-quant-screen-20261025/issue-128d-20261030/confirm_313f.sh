#!/usr/bin/env bash
# confirm_313f.sh: UNTIMED confirmation (cores 14,15, no timed lock, no noise gates) of the 128-dimension full-precision gap on upstream main 313f23e234: ArcadeDB `NONE` vs jvector full precision, sift128-100000,
# the java-layer harness of ../java-layer (main variant, L1MAIN=313f23e234, private out/work trees, so the campaign trees are not touched). Used by make_issue_128d.py (reads $D/out/$CELL/ab/ab.txt).
# Steps: (1) check the jars, (2) compile the layer against them (build-main-layer.sh), (3) prep: ad-NONE is built FRESH by this engine (the float storage format changed in #10904, an old database is not valid);
# jv-FP32 is LINKED from the f8ae3a8e7f main variant only when the jvector jar is byte-identical (sha256) and its prep is complete (jvector's graph file does not depend on the engine), else prepared fresh,
# (4) time: run_ab_java.sh time with NIGHT_DRY=1, private lock, cores 14,15, rounds 0..8 (round 0 is the warm-up ab.py drops) and up to two more until every figure has 7 clean pairs, metrics lat and qps1,
# JMH settings of the timed cell (-f 1 -wi 3 -w 2s -i 5 -r 2s), heap 4g as in the timed cell. No number of it is a measurement of record: laptop cores 14,15 are not the timed pair.
# Run through the measure queue (MEASURE 0, cores 14,15). Exit 0 only when ab.txt holds a median ratio for lat50 and qps1 of jv-FP32 vs ad-NONE. REMOVE WHEN: the 128-dimension issue is posted and answered.
set -u; H=$(cd "$(dirname "$0")" && pwd); JL=$(cd "$H/../java-layer" && pwd)
SHA=${SHA:-313f23e234}; REF=${REF:-f8ae3a8e7f}; CELL=${CELL:-sift128-100000}; D=${D:-$HOME/build-scratch/confirm-$SHA}; JARS=$HOME/build-scratch/jars-$SHA/arcadedb-lib
die() { echo "$(date -Is) confirm_313f FAILED: $*" >&2; exit 1; }
[ -d "$JARS" ] || die "no jars dir $JARS"
bc=$(sed -n 's/^commit: //p' "$JARS/../BUILD-INFO.txt" 2> /dev/null); case $bc in "$SHA"*) ;; *) die "BUILD-INFO.txt commit '$bc' does not start with $SHA";; esac
[ "$(ls "$JARS"/arcadedb-engine-*.jar 2> /dev/null | wc -l)" -eq 1 ] && [ "$(ls "$JARS"/jvector-*.jar 2> /dev/null | wc -l)" -eq 1 ] || die "expected one engine jar and one jvector jar in $JARS"
mkdir -p "$D" || die "mkdir $D"
export L1MAIN=$SHA L1OUT=$D/out L1WORK=$D/work HEAP=4g NQ=1000 ARMS="ad-NONE jv-FP32"
. "$JL/env.sh" || die "env.sh"
[ "$MJARS" = "$JARS" ] || die "env.sh MJARS '$MJARS' != $JARS"
[ -d "$DATA/$CELL" ] || die "no data $DATA/$CELL"
P=$OUT/$CELL; W=$WORK/$CELL; mkdir -p "$P" "$W" || die mkdir
echo "$(date -Is) confirm_313f sha=$SHA commit=$bc cell=$CELL out=$P"
# 1. classes against THIS build's jars
bash "$JL/build-main-layer.sh" > "$D/build.out" 2>&1 && grep -q '^COMPILE ok' "$D/build.out" || die "build-main-layer.sh (see $D/build.out)"
# 2. jv-FP32: link from the REF main variant when the jvector jar is the same file content, else fresh
RJ=$HOME/build-scratch/jars-$REF/arcadedb-lib; RO=$SCR/layer1-out-main-$REF/$CELL; RW=$SCR/layer1-work-main-$REF/$CELL
a=$(sha256sum "$JARS"/jvector-*.jar | awk '{print $1}'); b=$(sha256sum "$RJ"/jvector-*.jar 2> /dev/null | awk '{print $1}'); link=1
[ -n "$a" ] && [ "$a" = "$b" ] || link=0
for f in jv-FP32.done jv-FP32.build.log jv-FP32.query.log jv-FP32.vecgraph; do [ -e "$RO/$f" ] || [ -e "$RW/$f" ] || link=0; done
grep -q '"phase":"calib"' "$RO/jv-FP32.query.log" 2> /dev/null && grep -q '"reached":true' "$RO/jv-FP32.query.log" || link=0
if [ $link -eq 1 ]; then
  for f in jv-FP32.done jv-FP32.build.log jv-FP32.query.log; do [ -e "$P/$f" ] || [ -L "$P/$f" ] || ln -s "$RO/$f" "$P/$f" || die "link $f"; done
  [ -e "$W/jv-FP32.vecgraph" ] || [ -L "$W/jv-FP32.vecgraph" ] || ln -s "$RW/jv-FP32.vecgraph" "$W/jv-FP32.vecgraph" || die "link vecgraph"
  echo "linked jv-FP32 from $REF (same jvector jar sha256 $a)"
else echo "jv-FP32 prepared fresh here (jvector jar differs from $REF's or its prep is incomplete)"; fi
# 3. prep (resumable): ad-NONE always built by this engine
bash "$JL/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1; rc=$?
[ $rc -eq 0 ] && grep -q "^ALLDONE prep $CELL" "$D/prep.out" && ! grep -q '^FAILED' "$D/prep.out" || die "prep rc=$rc (see $D/prep.out)"
for arm in ad-NONE jv-FP32; do [ -e "$P/$arm.done" ] && grep -q '"reached":true' "$P/$arm.query.log" || die "arm $arm not prepared or recall target not reached (see $P/$arm.query.log)"; done
# in force, not only written: the ArcadeDB arm reports which engine commit ran
grep -q "^engine commit (BUILD-INFO.txt): $SHA" "$D/build.out" || die "build.out does not name engine commit $SHA"
echo "calib: ad-NONE $(l1_calib "$P/ad-NONE.query.log") jv-FP32 $(l1_calib "$P/jv-FP32.query.log")"
# 4. time, untimed-quality: private lock, no gates, cores 14,15
NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 10800 )) CPUS=14,15 NROUNDS=8 MAXR=10 MINCLEAN=7 METRICS="lat qps1" \
  bash "$JL/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$P/ab
[ $rc -eq 0 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] || die "time rc=$rc (see $D/time.out)"
for fig in lat50 qps1; do awk -v k="== $fig-jv-FP32-vs-ad-NONE" '$0==k{f=1;next} /^== /{f=0} f&&/median ratio B vs A/{ok=1} END{exit !ok}' "$A/ab.txt" || die "no median ratio for $fig-jv-FP32-vs-ad-NONE in $A/ab.txt (fewer than 7 clean pairs?)"; done
echo "$(date -Is) confirm_313f OK"; grep -E '^(== |median ratio|clean pairs)' "$A/ab.txt" | paste - - -; exit 0
