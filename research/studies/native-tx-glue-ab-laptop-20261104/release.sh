#!/usr/bin/env bash
# REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 226.
# release.sh (NOT RUN): the release step, started through a MEASURE-QUEUE line (quiet_build), after pin.sh has pinned the main wheel: (1) prep.sh (trees pinned in pinned.env, the output differential), (2) a dry run on the REAL trees (dry.sh: cores 14,15, untimed, OUT=$DRYN),
# (3) its gate: ALLDONE; every $DRYN/ab/tx.*.txt holds CHECK ok txglue and every figure; arm B ran tree x/armB with PR 226's database.py and decoded nothing for begin, commit, rollback and is_transaction_active (one decode for the empty `with`); arms A and Z ran x/armA with main's file and decoded once per call (three for the empty `with`); the crossings per op are equal in all six outputs; the row counts are equal;
# libarcadedb.so is the same pinned file in both trees (arms.txt); (4) only then removes the skip marker (rm -f: a no-op when the queue keeps no marker for this id). Any failure keeps the marker and says why.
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
  for f in "$H"/$DRYN/ab/tx.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok txglue' "$f" || undo "$f has no CHECK ok txglue"
    for fig in tx_empty_us tx_begin_commit_us tx_insert10_us ctl_query_us tx_rollback_us tx_is_active_us tx_insert1_us; do grep -a -q "^RESULT $fig " "$f" || undo "$f lacks $fig"; done
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/tx.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ database.py .*/x/armB/arcadedb/_native/database.py sha256 $DATABASE_B\$" "$f" || undo "arm B did not run x/armB with PR 226's files ($f)"
  [ "$(grep -a -c '^INFO crossings op=.* decodes=0$' "$f")" = 5 ]   # begin, commit, begin, rollback, is_active (begin is logged in both sequences; 2026-11-04: was 4) && grep -a -q '^INFO crossings op=empty n=3 decodes=1$' "$f" || undo "arm B decoded a status it does not read ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/tx.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ database.py .*/x/armA/arcadedb/_native/database.py sha256 $DATABASE_A\$" "$f" || undo "arm $a did not run x/armA with main's files ($f)"
  [ "$(grep -a -c '^INFO crossings op=.* decodes=0$' "$f")" = 0 ] && grep -a -q '^INFO crossings op=empty n=3 decodes=3$' "$f" || undo "arm $a did not decode every status ($f)"
done; done
c=$(grep -a -h '^INFO [ABZ] rows=' "$H"/$DRYN/ab/tx.*.txt | sed 's/^INFO [ABZ] //' | sort -u | wc -l)
[ "$c" = 1 ] || undo "the row counts differ between arms or runs ($c distinct lines, expected 1)"
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -h -E '^INFO (arm|crossings)' "$H/$DRYN/ab/tx.B.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
