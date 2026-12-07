#!/usr/bin/env bash
# REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 246.
# release.sh (NOT RUN; started by release_if_survive.sh, itself started through a MEASURE-QUEUE line (quiet_build), only when the step-0 probe printed VERDICT survive): (1) prep.sh (trees checked against pinned.env), (2) a dry run on the REAL trees (dry.sh: cores 14,15, untimed, a smaller shape, OUT=$DRYN),
# (3) its gate: ALLDONE; every $DRYN/ab/sve.*.txt holds CHECK ok nativesave and every figure; arm B ran tree x/armB with PR 246's records.py (pinned sha256, marker present, the probe saw the UPDATE carry exactly the changed values); arms A and Z ran x/armA with PR 194's records.py (marker absent, the UPDATE carried every value);
# the stale save was refused on every arm; libarcadedb.so is the same pinned file in both trees (arms.txt); (4) only then removes the skip marker (rm -f: a no-op when the queue keeps no marker for this id). Any failure keeps the marker and says why.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/$SKIP_ID
undo() { echo "release: $1; skip marker kept"; exit 1; }
[ -n "${MAIN_SHA:-}" ] || undo "wheel.env is missing: pin.sh has not run"
bash "$H/prep.sh" > "$H/prep-$DRYN.log" 2>&1 || undo "prep.sh failed (prep-$DRYN.log)"
rm -rf "${H:?}/${DRYN:?}"
bash "$H/dry.sh" > "$H/$DRYN.log" 2>&1 || undo "dry.sh failed ($DRYN.log)"
grep -a -q '^ALLDONE' "$H/$DRYN.log" || undo "$DRYN.log does not end ALLDONE"
n=0
for a in A B Z; do
  for f in "$H"/$DRYN/ab/sve.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok nativesave' "$f" || undo "$f has no CHECK ok nativesave"
    for fig in save_us save_medium_us save_vec_us insert_save_us insert_save_medium_us ctl_first_us; do grep -a -q "^RESULT $fig " "$f" || undo "$f lacks $fig"; done
    grep -a -q '^INFO probe stale_refused=True ' "$f" || undo "the stale-save probe of $f did not see the refusal"
    grep -a -q '^INFO readback ok=True ' "$f" || undo "the read-back of $f is not ok"
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/sve.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ records.py .*/x/armB/arcadedb/_native/records.py sha256 $RECORDS_B database.py sha256 $DATABASE_A " "$f" || undo "arm B did not run x/armB with PR 246's records.py and PR 194's database.py ($f)"
  grep -a -q 'INFO arm=B pr246_marker_in_records=True ' "$f" || undo "arm B's records.py lacks the PR 246 marker ($f)"
  grep -a -q "INFO probe update_keys medium=\['name'\] small=\['n'\] arm=B" "$f" || undo "arm B's UPDATE did not carry exactly the changed value ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/sve.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ records.py .*/x/armA/arcadedb/_native/records.py sha256 $RECORDS_A database.py sha256 $DATABASE_A " "$f" || undo "arm $a did not run x/armA with PR 194's records.py and database.py ($f)"
  grep -a -q "INFO arm=$a pr246_marker_in_records=False " "$f" || undo "arm $a's records.py has the PR 246 marker ($f)"
  grep -a -q "INFO probe update_keys medium=2[0-9] small=\['id', 'n'\] arm=$a" "$f" || undo "arm $a's UPDATE did not carry every value ($f)"
done; done
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -h -E '^INFO (arm|probe|readback)' "$H/$DRYN/ab/sve.B.0.txt" "$H/$DRYN/ab/sve.A.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
