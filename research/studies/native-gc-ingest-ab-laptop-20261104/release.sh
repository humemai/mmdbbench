#!/usr/bin/env bash
# REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 240.
# release.sh (NOT RUN): the release step, started through a MEASURE-QUEUE line (quiet_build), after pin.sh has pinned the main wheel: (1) prep.sh (trees pinned in pinned.env), (2) a dry run on the REAL trees (dry.sh: cores 14,15, untimed, a smaller shape, OUT=$DRYN),
# (3) its gate: ALLDONE; every $DRYN/ab/gcn.*.txt holds CHECK ok nativegc and every figure; arm B ran tree x/armB with PR 240's database.py, gc_pause_in_source=True, and the probe saw the collector DISABLED inside the call for a list and ENABLED for a generator; arms A and Z ran x/armA with main's database.py, gc_pause_in_source=False, probe ENABLED;
# the control load kept the caller's disabled collector disabled on every arm; libarcadedb.so is the same pinned file in both trees (arms.txt); (4) only then removes the skip marker (rm -f: a no-op when the queue keeps no marker for this id). Any failure keeps the marker and says why.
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
  for f in "$H"/$DRYN/ab/gcn.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok nativegc' "$f" || undo "$f has no CHECK ok nativegc"
    for fig in docs_insert_s docs_load_s docs_peak_rss_mib docs_gc_insert_n ctl_insert_s ctl_load_s; do grep -a -q "^RESULT $fig " "$f" || undo "$f lacks $fig"; done
    grep -a -q '^INFO control n=.* caller_disabled_stayed_disabled=True$' "$f" || undo "the control load of $f did not keep the caller's disabled collector disabled"
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/gcn.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ database.py .*/x/armB/arcadedb/_native/database.py sha256 $DATABASE_B\$" "$f" || undo "arm B did not run x/armB with PR 240's database.py ($f)"
  grep -a -q 'INFO arm=B insert_many gc_pause_in_source=True' "$f" || undo "arm B's insert_many does not pause in its source ($f)"
  grep -a -q 'INFO probe in_call_enabled list=\[False\] generator=\[True\] gc_enabled_after=True' "$f" || undo "arm B's probe did not see the pause for a list and none for a generator ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/gcn.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ database.py .*/x/armA/arcadedb/_native/database.py sha256 $DATABASE_A\$" "$f" || undo "arm $a did not run x/armA with main's database.py ($f)"
  grep -a -q "INFO arm=$a insert_many gc_pause_in_source=False" "$f" || undo "arm $a's insert_many pauses in its source ($f)"
  grep -a -q 'INFO probe in_call_enabled list=\[True\] generator=\[True\] gc_enabled_after=True' "$f" || undo "arm $a's probe saw a paused collector ($f)"
done; done
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -h -E '^INFO (arm|probe|control)' "$H/$DRYN/ab/gcn.B.0.txt" "$H/$DRYN/ab/gcn.A.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
