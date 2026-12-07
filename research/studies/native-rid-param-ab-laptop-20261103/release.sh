#!/usr/bin/env bash
# REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS.
# release.sh (NOT RUN): the release step of the timed study, started through a MEASURE-QUEUE line (quiet_build): (1) pin the wheel and the two trees (PIN=1 prep.sh the first time), (2) a dry run on the REAL trees (dry.sh: cores 14,15, untimed, rounds 0..1),
# (3) its gate: ALLDONE, every dry/ab/rc.*.txt holds CHECK ok bench and the arm's INFO line, A/Z ran x/armA and B ran x/armB, the two libarcadedb.so are one file, (4) only then removes the skip marker. Any failure keeps the marker and says why.
# The rule of CORES.md "Releasing a timed study": the marker goes only after a dry run whose arms record shows every arm on its own tree.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
OUTN=${1:-ab}   # the OUT of the timed run this release is for: ab (first run, done), ab2 (second run)
SK=$H/../laptop-night-queue-20261022/skip/native-rid-param-ab-laptop-20261103@$OUTN
undo() { echo "release: $1; skip marker kept"; exit 1; }
if [ -s "$H/pinned.env" ]; then bash "$H/prep.sh" > "$H/prep-dry.log" 2>&1 || undo "prep.sh failed (prep-dry.log)"
else PIN=1 bash "$H/prep.sh" > "$H/prep-dry.log" 2>&1 || undo "prep.sh PIN=1 failed (prep-dry.log)"; fi
rm -rf "$H/dry"
bash "$H/dry.sh" > "$H/dry.log" 2>&1 || undo "dry.sh failed (dry.log)"
grep -a -q '^ALLDONE' "$H/dry.log" || undo "dry.log does not end ALLDONE"
n=0
for a in A B Z; do for f in "$H"/dry/ab/rc.$a.*.txt; do
  [ -e "$f" ] || undo "no dry output for arm $a"
  grep -a -q '^CHECK ok bench' "$f" || undo "$f has no CHECK ok bench"
  case $a in B) grep -a -q 'INFO arm=B tree=.*/x/armB/arcadedb' "$f" || undo "arm B did not run x/armB ($f)";; *) grep -a -q "INFO arm=$a tree=.*/x/armA/arcadedb" "$f" || undo "arm $a did not run x/armA ($f)";; esac
  n=$((n + 1)); done; done
[ "$n" = 6 ] || undo "expected 6 dry outputs, got $n"
[ "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] && [ "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || undo "libarcadedb.so differs from the pin"
rm -f "$SK" && echo "release: pinned, dry run on the real trees passed, skip marker removed"
