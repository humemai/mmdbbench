#!/usr/bin/env bash
# REMOVE WHEN: the native-sparse-columnar-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 232.
# release.sh (NOT RUN): the release step, started through a MEASURE-QUEUE line (quiet_build), after pin.sh has pinned the two CI wheels: (1) prep.sh (trees pinned in pinned.env, library facts), (2) a dry run on the REAL trees (dry.sh: cores 14,15, NIGHT_DRY=1, a smaller DOCS_N, rounds 0..1),
# (3) its gate: ALLDONE; every $DRYN/ab/spc.*.txt holds CHECK ok sparsecol and the figures; arm B ran tree x/armB at the PR's commit with the PR's library and sent the two sparse loads through arcadedb_n_insert_colp (never arcadedb_n_insert_rows or arcadedb_n_exec_many); arms A and Z ran x/armA at main's commit with main's library and sent them through arcadedb_n_insert_rows
# only; the plain control crossed arcadedb_n_insert_colp only on all arms; the two libraries are the pinned, different files (arms.txt); (4) only then removes the skip marker. Any failure keeps the marker and says why.
# The rule of ../laptop-night-queue-20261022 (CORES.md "Releasing a timed study"): the marker goes only after a dry run whose arms record shows every arm on its own tree.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/$SKIP_ID
undo() { echo "release: $1; skip marker kept"; exit 1; }
[ -n "${MAIN_SHA:-}" ] || undo "wheel.env is missing: pin.sh has not run (download the two CI wheels and pin them first)"
bash "$H/prep.sh" > "$H/prep-$DRYN.log" 2>&1 || undo "prep.sh failed (prep-$DRYN.log)"
rm -rf "${H:?}/${DRYN:?}"
DOCS_N=${DOCS_N:-30000} bash "$H/dry.sh" > "$H/$DRYN.log" 2>&1 || undo "dry.sh failed ($DRYN.log)"
grep -a -q '^ALLDONE' "$H/$DRYN.log" || undo "$DRYN.log does not end ALLDONE"
n=0
for a in A B Z; do
  for f in "$H"/$DRYN/ab/spc.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok sparsecol' "$f" || undo "$f has no CHECK ok sparsecol"
    for fig in sparse30_load_s ragged_load_s plain_load_s peak_rss_mib; do grep -a -q "^RESULT $fig " "$f" || undo "$f lacks the figure $fig"; done
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/spc.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ commit $PR_HEAD libarcadedb.so .*/x/armB/arcadedb/_native/libarcadedb.so sha256 $SO_SHA_B " "$f" || undo "arm B did not run x/armB at the PR commit with the PR's library ($f)"
  for s in sparse30 ragged; do
    grep -a -q "INFO $s entries insert_many {'insert_colp': [1-9][0-9]*, 'insert_rows': 0, 'exec_many': 0}" "$f" || undo "arm B did not send the $s load through arcadedb_n_insert_colp only ($f)"
  done
done
for a in A Z; do for f in "$H"/$DRYN/ab/spc.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ commit $MAIN_SHA libarcadedb.so .*/x/armA/arcadedb/_native/libarcadedb.so sha256 $SO_SHA_A " "$f" || undo "arm $a did not run x/armA at main's commit with main's library ($f)"
  for s in sparse30 ragged; do
    grep -a -q "INFO $s entries insert_many {'insert_colp': 0, 'insert_rows': [1-9][0-9]*, 'exec_many': 0}" "$f" || undo "arm $a did not send the $s load through arcadedb_n_insert_rows only ($f)"
  done
done; done
for f in "$H"/$DRYN/ab/spc.*.0.txt; do
  grep -a -q "INFO plain entries insert_many {'insert_colp': [1-9][0-9]*, 'insert_rows': 0, 'exec_many': 0}" "$f" || undo "the plain control load did not cross arcadedb_n_insert_colp only ($f)"
done
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA_A" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA_B" ] || undo "libarcadedb.so is not the pinned file in a tree"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA_A, B $SO_SHA_B " "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the two library hashes"
grep -a -h -E '^INFO (arm|[a-z0-9]+ entries)' "$H/$DRYN/ab/spc.B.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
