#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194 and folded into DECISIONS.
# release2.sh (NOT RUN): the release step of the second and third run (RUN in env2.sh: ab3 now; skip marker $SKIP_ID, dry output $DRYN), after build-dbs2.sh: (1) prep2.sh (the trees are pinned in pinned2.env; the databases of build-dbs2.sh must exist), (2) a dry run on the REAL trees (dry2.sh: cores 14,15, untimed, OUT=dry2),
# (3) its gate: ALLDONE, every dry2/ab/rc.*.txt holds CHECK ok readcost AND CHECK ok savecost and both save figures, arm B ran tree x/armB with records.py and database.py = PR 194 head 3492acb (second run) or 200309d (third run) (fingerprint present; from ea2b429 for the fourth run: snap=True), A and Z ran x/armA with records.py and database.py of main (87ecaf0 or 317ae30; no fingerprint),
# the record meta has 3 members in every arm, the stale-save probe raised on B and not on A and Z, libarcadedb.so is the same pinned file in both trees (dry2/arms.txt), the row totals of A, B and Z are identical, (4) only then removes the skip marker. Any failure keeps the marker and says why.
# The rule of ../laptop-night-queue-20261022 (CORES.md "Releasing a timed study"): the marker goes only after a dry run whose arms record shows every arm on its own tree.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/$SKIP_ID
undo() { echo "release2: $1; skip marker kept"; exit 1; }
bash "$H/prep2.sh" > "$H/prep-$DRYN.log" 2>&1 || undo "prep2.sh failed (prep-$DRYN.log)"
rm -rf "$H/$DRYN"
bash "$H/dry2.sh" > "$H/$DRYN.log" 2>&1 || undo "dry2.sh failed ($DRYN.log)"
grep -a -q '^ALLDONE' "$H/$DRYN.log" || undo "$DRYN.log does not end ALLDONE"
n=0
for a in A B Z; do
  for f in "$H"/$DRYN/ab/rc.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok readcost' "$f" || undo "$f has no CHECK ok readcost"
    grep -a -q '^CHECK ok savecost' "$f" || undo "$f has no CHECK ok savecost"
    grep -a -q '^RESULT save_small_us ' "$f" && grep -a -q '^RESULT save_medium_us ' "$f" || undo "$f lacks a save figure"
    grep -a -q 'INFO meta small.first len3$' "$f" && grep -a -q 'INFO meta medium.select10k len3$' "$f" || undo "arm $a: record meta is not len3 ($f)"
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/rc.B.*.txt; do
  grep -a -q 'INFO arm=B tree=.*/x/armB/arcadedb ' "$f" && grep -a -q -E "INFO records .*/x/armB/arcadedb/_native/records.py sha256 $RECORDS_B fingerprint=(True|False snap=True)" "$f" || undo "arm B did not run x/armB with the PR 194 records.py ($f)"
  grep -a -q "INFO database .*/x/armB/arcadedb/_native/database.py sha256 $DATABASE_B\$" "$f" || undo "arm B did not run x/armB with the PR 194 database.py ($f)"
  grep -a -q 'INFO probe small stale save raised=[A-Za-z]' "$f" && grep -a -q 'INFO probe medium stale save raised=[A-Za-z]' "$f" || undo "arm B: the stale-save probe did not raise ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/rc.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/arcadedb " "$f" && grep -a -q "INFO records .*/x/armA/arcadedb/_native/records.py sha256 $RECORDS_A fingerprint=False" "$f" || undo "arm $a did not run x/armA with the main records.py ($f)"
  grep -a -q "INFO database .*/x/armA/arcadedb/_native/database.py sha256 $DATABASE_A\$" "$f" || undo "arm $a did not run x/armA with the main database.py ($f)"
  grep -a -q 'INFO probe small stale save raised=None' "$f" && grep -a -q 'INFO probe medium stale save raised=None' "$f" || undo "arm $a: the stale-save probe raised ($f)"
done; done
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -q "records.py sha256 $RECORDS_B" "$H/$DRYN/arms.txt" && grep -a -q "records.py sha256 $RECORDS_A" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the two records.py hashes"
grep -a -q "database.py sha256 $DATABASE_B" "$H/$DRYN/arms.txt" && grep -a -q "database.py sha256 $DATABASE_A" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the two database.py hashes"
t0=$(grep -a -h '^INFO totals' "$H"/$DRYN/ab/rc.A.0.txt | sort | sha256sum); tb=$(grep -a -h '^INFO totals' "$H"/$DRYN/ab/rc.B.0.txt | sort | sha256sum); tz=$(grep -a -h '^INFO totals' "$H"/$DRYN/ab/rc.Z.0.txt | sort | sha256sum)
[ "$t0" = "$tb" ] && [ "$t0" = "$tz" ] && grep -a -q '^INFO totals' "$H"/$DRYN/ab/rc.A.0.txt || undo "the row totals of A, B and Z differ (the arms read different data?)"
grep -a -h -E '^INFO (meta|xcheck|totals|records|database|probe|savetoken|save |savecheck)' "$H/$DRYN/ab/rc.B.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release2: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
