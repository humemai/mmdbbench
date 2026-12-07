#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
# release.sh (NOT RUN): the release step of the timed study, after build/01..04 and smoke.sh: (1) smoke.out ends SMOKE OK, (2) pin the two wheels (PIN=1 prep.sh, first time only; the databases from build-dbs.sh must exist),
# (3) a dry run on the REAL wheels (dry.sh: cores 14,15, untimed), (4) its gate: ALLDONE, every dry/ab/rc.*.txt holds CHECK ok readcost, arm B ran tree x/armB with meta len4+token, A and Z ran x/armA with meta len3,
# the two libarcadedb.so differ, the row totals of A, B and Z are identical (same databases, same ids), (5) only then removes the skip marker. Any failure keeps the marker and says why.
# The rule of ../laptop-night-queue-20261022 (CORES.md "Releasing a timed study"): the marker goes only after a dry run whose arms record shows every arm on its own tree.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/native-save-token-ab-laptop-20261101@ab
undo() { echo "release: $1; skip marker kept"; exit 1; }
[ "$(tail -n 1 "$H/smoke.out" 2> /dev/null)" = "SMOKE OK" ] || undo "smoke.out does not end with SMOKE OK"
if [ -s "$H/pinned.env" ]; then bash "$H/prep.sh" > "$H/prep-dry.log" 2>&1 || undo "prep.sh failed (prep-dry.log)"
else PIN=1 bash "$H/prep.sh" > "$H/prep-dry.log" 2>&1 || undo "prep.sh PIN=1 failed (prep-dry.log)"; fi
rm -rf "$H/dry"
bash "$H/dry.sh" > "$H/dry.log" 2>&1 || undo "dry.sh failed (dry.log)"
grep -a -q '^ALLDONE' "$H/dry.log" || undo "dry.log does not end ALLDONE"
n=0
for a in A B Z; do
  for f in "$H"/dry/ab/rc.$a.*.txt; do
    [ -e "$f" ] || undo "no dry output for arm $a"
    grep -a -q '^CHECK ok readcost' "$f" || undo "$f has no CHECK ok readcost"
    n=$((n + 1))
  done
done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
for f in "$H"/dry/ab/rc.B.*.txt; do grep -a -q 'INFO arm=B tree=.*/x/armB/arcadedb ' "$f" && grep -a -q 'INFO meta small.first len4+token' "$f" || undo "arm B did not run x/armB with record meta len4+token ($f)"; done
for a in A Z; do for f in "$H"/dry/ab/rc.$a.*.txt; do grep -a -q "INFO arm=$a tree=.*/x/armA/arcadedb " "$f" && grep -a -q 'INFO meta small.first len3' "$f" || undo "arm $a did not run x/armA with record meta len3 ($f)"; done; done
la=$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1); lb=$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)
[ "$la" != "$lb" ] || undo "tree A and tree B hold the same libarcadedb.so"
grep -a -q "^libarcadedb.so sha256: A $la, B $lb" "$H/dry/arms.txt" || undo "dry/arms.txt does not record the two library hashes"
t0=$(grep -a -h '^INFO totals' "$H"/dry/ab/rc.A.0.txt | sort | sha256sum); tb=$(grep -a -h '^INFO totals' "$H"/dry/ab/rc.B.0.txt | sort | sha256sum); tz=$(grep -a -h '^INFO totals' "$H"/dry/ab/rc.Z.0.txt | sort | sha256sum)
[ "$t0" = "$tb" ] && [ "$t0" = "$tz" ] && grep -a -q '^INFO totals' "$H"/dry/ab/rc.A.0.txt || undo "the row totals of A, B and Z differ (the arms read different data?)"
grep -a -h -E '^INFO (meta|xcheck|totals)' "$H/dry/ab/rc.B.0.txt" > "$H/dry-info.txt"
rm -f "$SK" && echo "release: pinned, dry run on the real wheels passed (info in dry-info.txt), skip marker removed"
