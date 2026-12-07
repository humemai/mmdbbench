#!/usr/bin/env bash
# REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 242.
# release.sh (NOT RUN): the release step, started through a MEASURE-QUEUE line (quiet_build), after pin.sh has pinned the main wheel: (1) prep.sh (trees pinned in pinned.env, the 1M-row template database built once on tree A, the output differential), (2) a dry run on the REAL trees and the real template (dry.sh: cores 14,15, untimed, OUT=$DRYN),
# (3) its gate: ALLDONE; every $DRYN/ab/sb.*.txt holds CHECK ok streaming and every figure; arm B ran tree x/armB with PR 242's database.py and the streaming method and still held an open cursor with rows to read after the first batch of 1000; arms A and Z ran x/armA with main's file, without the method, and had drained the cursor at that point;
# the canonical rows of a full read (INFO rows_sha ijb7777) are identical in all six outputs; libarcadedb.so is the same pinned file in both trees (arms.txt); (4) only then removes the skip marker (rm -f: a no-op when the queue keeps no marker for this id). Any failure keeps the marker and says why.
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
  for f in "$H"/$DRYN/ab/sb.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok streaming' "$f" || undo "$f has no CHECK ok streaming"
    for fig in rss_ijb_mib rssd_ijb_mib wall_ijb_s first_batch_ms ctl_tolist_small_us; do grep -a -q "^RESULT $fig " "$f" || undo "$f lacks $fig"; done
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/sb.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ database.py .*/x/armB/arcadedb/_native/database.py sha256 $DATABASE_B streaming_method=1\$" "$f" || undo "arm B did not run x/armB with PR 242's file ($f)"
  grep -a -q '^INFO stream arm=B first_batch_rows=1000 cursor_open_after_first_batch=1$' "$f" || undo "arm B drained the cursor for its first batch ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/sb.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ database.py .*/x/armA/arcadedb/_native/database.py sha256 $DATABASE_A streaming_method=0\$" "$f" || undo "arm $a did not run x/armA with main's file ($f)"
  grep -a -q "^INFO stream arm=$a first_batch_rows=1000 cursor_open_after_first_batch=0\$" "$f" || undo "arm $a did not drain the cursor for its first batch ($f)"
done; done
c=$(grep -a -h '^INFO rows_sha ' "$H"/$DRYN/ab/sb.*.txt | sort -u | wc -l)
[ "$c" = 1 ] || undo "the canonical rows differ between arms or runs ($c distinct rows_sha lines, expected 1)"
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -h -E '^INFO (arm|stream|rows_sha|rss_base)' "$H/$DRYN/ab/sb.B.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
