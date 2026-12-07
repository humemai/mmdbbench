#!/usr/bin/env bash
# REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 218.
# release.sh (NOT RUN): the release step, started through a MEASURE-QUEUE line (quiet_build), after pin.sh has pinned the main wheel: (1) prep.sh (trees pinned in pinned.env, the stored-value differential), (2) a dry run on the REAL trees (dry.sh: cores 14,15, untimed, OUT=$DRYN),
# (3) its gate: ALLDONE; every $DRYN/ab/ins.*.txt holds CHECK ok insertmany; arm B ran tree x/armB with PR 218's database.py and crossed arcadedb_n_insert_rows once per chunk and never arcadedb_n_exec_many; arms A and Z ran x/armA with main's database.py and crossed arcadedb_n_exec_many once per chunk and never
# arcadedb_n_insert_rows; libarcadedb.so is the same pinned file in both trees (arms.txt); the control load crossed the same entries on all arms; (4) only then removes the skip marker. Any failure keeps the marker and says why.
# The rule of ../laptop-night-queue-20261022 (CORES.md "Releasing a timed study"): the marker goes only after a dry run whose arms record shows every arm on its own tree.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/$SKIP_ID
undo() { echo "release: $1; skip marker kept"; exit 1; }
[ -n "${MAIN_SHA:-}" ] || undo "wheel.env is missing: pin.sh has not run (download the main CI wheel and pin it first)"
bash "$H/prep.sh" > "$H/prep-$DRYN.log" 2>&1 || undo "prep.sh failed (prep-$DRYN.log)"
rm -rf "$H/$DRYN"
bash "$H/dry.sh" > "$H/$DRYN.log" 2>&1 || undo "dry.sh failed ($DRYN.log)"
grep -a -q '^ALLDONE' "$H/$DRYN.log" || undo "$DRYN.log does not end ALLDONE"
n=0
for a in A B Z; do
  for f in "$H"/$DRYN/ab/ins.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok insertmany' "$f" || undo "$f has no CHECK ok insertmany"
    grep -a -q '^RESULT load_s ' "$f" && grep -a -q '^RESULT peak_rss_mib ' "$f" && grep -a -q '^RESULT ctl_load_s ' "$f" || undo "$f lacks a figure"
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/$DRYN/ab/ins.B.*.txt; do
  grep -a -q "INFO arm=B tree=.*/x/armB/ database.py .*/x/armB/arcadedb/_native/database.py sha256 $DATABASE_B\$" "$f" || undo "arm B did not run x/armB with PR 218's database.py ($f)"
  grep -a -q "INFO entries main load {'arcadedb_n_exec_many': 0, 'arcadedb_n_insert_rows': [1-9][0-9]*, 'arcadedb_n_insert_colp': 0}" "$f" || undo "arm B did not cross arcadedb_n_insert_rows only ($f)"
done
for a in A Z; do for f in "$H"/$DRYN/ab/ins.$a.*.txt; do
  grep -a -q "INFO arm=$a tree=.*/x/armA/ database.py .*/x/armA/arcadedb/_native/database.py sha256 $DATABASE_A\$" "$f" || undo "arm $a did not run x/armA with main's database.py ($f)"
  grep -a -q "INFO entries main load {'arcadedb_n_exec_many': [1-9][0-9]*, 'arcadedb_n_insert_rows': 0, 'arcadedb_n_insert_colp': 0}" "$f" || undo "arm $a did not cross arcadedb_n_exec_many only ($f)"
done; done
c=$(grep -a -h '^INFO entries control load' "$H"/$DRYN/ab/ins.*.0.txt | sort -u | wc -l)
[ "$c" = 1 ] || undo "the control load crossed different entries on the arms"
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so is not the pinned file in both trees"
grep -a -q "^libarcadedb.so sha256: A $SO_SHA, B $SO_SHA" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the one library hash for A and B"
grep -a -q "database.py sha256 $DATABASE_A" "$H/$DRYN/arms.txt" && grep -a -q "database.py sha256 $DATABASE_B" "$H/$DRYN/arms.txt" || undo "$DRYN/arms.txt does not record the two database.py hashes"
grep -a -h -E '^INFO (arm|entries|[ABZ] n=)' "$H/$DRYN/ab/ins.B.0.txt" > "$H/$DRYN-info.txt"
rm -f "$SK" && echo "release: trees pinned, dry run on the real trees passed (info in $DRYN-info.txt), skip marker removed"
