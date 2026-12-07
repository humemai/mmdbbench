#!/usr/bin/env bash
# prep.sh CELL: UNTIMED prep of the pr11319 study for one cell (default dbpedia-openai3-1536-100000), cores 14,15, MEASURE 0 (NEED_GB=6 JOB_MEM_GB=7 at 1536-d).
# WHY A FRESH DATABASE (README "Index and database"): the PR changes no write path and no on-disk format (read-side classes only), but the jvgap databases were built by main 614090f38f and the A engine of this study (992333cb60, the merge's first parent) is 56
# commits later, including LSMVectorIndex +288 lines, LocalBucket, PageManager, LocalSchema and in-place index rebuild, so opening an older database under the new engine is not proven equivalent. Both engines, arms A, B and Z,
# open the SAME database built here by the BASE engine (jars A). Steps: identity check; jv-BQ LINKED read-only from the f8ae3a8e7f main variant when its jvector jar is byte-identical (as prep_jvgap_cell.sh), else prepared fresh;
# ad-BINARY (L1BINRR=1, rerank grid 0,2,5,10,20,50) and ad-NONE built and swept by Layer1Main on the base classpath; the pre-registered settings (env.sh arm_set) must reach recall@10 >= 0.95 in the sweep rows (waived in a dry run);
# findNeighbors and the rerank argument must be in force. Writes prep-<cell>.OK (MARK_DIR, default this folder). Fails loudly: exit 1 with a FAILED line. Env: HEAP, NQ (1000), DRY=1 (dry run: recall waived).
set -u; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; CELL=${1:-dbpedia-openai3-1536-100000}; MARK_DIR=${MARK_DIR:-$H}; NQ=${NQ:-1000}; REF=f8ae3a8e7f; DRY=${DRY:-}
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *) HEAP=${HEAP:-5g};; esac
die() { echo "$(date -Is) prep.sh FAILED: $*" >&2; exit 1; }
bash "$H/identity.sh" check || die "identity check"
[ -e "$CLS/vq/Layer1Main.class" ] && [ -e "$CLS/vq/AnswerCheck.class" ] || die "no classes in $CLS (run build.sh first)"
D=$DATA/$CELL; W=$WORK/$CELL; P=$OUT/$CELL; mkdir -p "$P" "$W" || die mkdir; [ -f "$D/meta.json" ] || die "no dataset $D"
log=$P/prep.out; echo "$(date -Is) prep.sh cell=$CELL jars=$JARS_A engine=$(sha256sum < "$ENGINE_A" | cut -c1-16) heap=$HEAP nq=$NQ dry=${DRY:-0}" | tee "$log"
# 1. jv-BQ: link from the main variant (same jvector jar, its prep marker, calibration reached, work files), else fresh
RJ=$HOME/build-scratch/jars-$REF/arcadedb-lib; RO=$SCR/layer1-out-main-$REF/$CELL; RW=$SCR/layer1-work-main-$REF/$CELL; arm=jv-BQ; link=1
a=$(sha256sum "$JARS_A"/jvector-*.jar | awk '{print $1}' | sort -u | tr '\n' ' '); b=$(sha256sum "$RJ"/jvector-*.jar 2> /dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')
[ -n "$a" ] && [ "$a" = "$b" ] && [ -e "$JL/main-prep-$REF-$CELL.OK" ] || link=0
for f in $arm.done $arm.build.log $arm.query.log; do [ -s "$RO/$f" ] || { [ "$f" = "$arm.done" ] && [ -e "$RO/$f" ]; } || link=0; done
grep -q '"reached":true' "$RO/$arm.query.log" 2> /dev/null || link=0; ls "$RW/$arm."* > /dev/null 2>&1 || link=0
FRESH="ad-BINARY ad-NONE"; LINKED=
if [ $link -eq 1 ]; then
  for f in $arm.done $arm.build.log $arm.query.log; do [ -e "$P/$f" ] || [ -L "$P/$f" ] || ln -s "$RO/$f" "$P/$f" || die "link $f"; done
  for f in "$RW/$arm."*; do bn=${f##*/}; [ -e "$W/$bn" ] || [ -L "$W/$bn" ] || ln -s "$f" "$W/$bn" || die "link $bn"; done
  LINKED=$arm; echo "linked $arm read-only from the main variant $REF (same jvector jar sha256: $a)" | tee -a "$log"
else FRESH="$FRESH $arm"; echo "jv-BQ prepared fresh (no valid link source for $CELL)" | tee -a "$log"; fi
# 2. build + sweep (resumable: a done arm is skipped); the databases are built by the BASE engine (jars A)
for arm in $FRESH; do
  [ -e "$P/$arm.done" ] && { echo "skip $arm (done)" | tee -a "$log"; continue; }
  echo "$(date +%T) prep $arm" | tee -a "$log"
  l1_java -Xmx$HEAP vq.Layer1Main build --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$P/$arm.build.log" 2>&1
  l1_java -Xmx$HEAP vq.Layer1Main query --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$P/$arm.query.log" 2>&1
  if grep -q 'BUILD ok' "$P/$arm.build.log" && grep -q 'QUERY ok' "$P/$arm.query.log"; then touch "$P/$arm.done"; echo "$(date +%T) ok $arm" | tee -a "$log"; else die "arm $arm (logs in $P)"; fi
done
# 3. in force and at the pre-registered settings
Q=$P/ad-NONE.query.log; grep -q '"has_findNeighbors":true' "$Q" || die "ad-NONE: the engine has no findNeighbors"
Q=$P/ad-BINARY.query.log; grep -q '"binary_rerank_passed":true' "$Q" || die "ad-BINARY: L1BINRR was not in force"
nrr=$(grep -h '"phase":"query"' "$Q" | sed -E 's/.*"rerank":(-?[0-9]+).*/\1/' | sort -u | wc -l); [ "$nrr" -ge 6 ] || die "ad-BINARY swept $nrr rerank values, expected 6"
mark=$MARK_DIR/prep-$CELL.OK; { echo "$(date -Is) pr11319 prep $CELL ok; engine A sha256 $(sha256sum < "$ENGINE_A" | cut -c1-64); fresh: $FRESH; linked: ${LINKED:-none}"; } > "$mark.tmp" || die "marker"
for arm in ad-BINARY ad-NONE jv-BQ; do
  read -r ef rr <<< "$(arm_set "$arm")"; r=$(grep -h '"phase":"query"' "$P/$arm.query.log" | grep "\"ef\":$ef,\"rerank\":$rr," | sed -E 's/.*"recall10":([0-9.]+).*/\1/' | tail -1)
  [ -n "$r" ] || die "$arm: the sweep has no row at ef=$ef rerank=$rr"
  echo "setting $arm ef=$ef rerank=$rr recall10=$r" >> "$mark.tmp"
  [ -n "$DRY" ] || awk -v r="$r" 'BEGIN { exit !(r >= 0.95) }' || die "$arm: recall@10 $r < 0.95 at its pre-registered setting ef=$ef rerank=$rr (README: the study is redesigned in a new section, not recalibrated here)"
done
mv "$mark.tmp" "$mark" && cat "$mark" && echo "$(date -Is) prep.sh $CELL OK" | tee -a "$log"
