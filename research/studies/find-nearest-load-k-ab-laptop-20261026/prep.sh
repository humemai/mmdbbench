#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. prep.sh: (1) both wheels and trees match the pins of env.sh (A and B unzipped under $BASE/x), data.sha256 matches the screen's four .npy files;
# (2) TREE IDENTITY: A and B differ in exactly vector.py and the bridge jar (dist-info and version stamps aside); A's and B's vector.py equal `git show <sha>:src/arcadedb/vector.py`; the bridge jar of A has no GraphCalls.topHits, B's has it;
# (3) the CORRECTNESS DIFFERENTIAL (check.py, untimed, cores 14,15): ties across buckets, k = 1/5/10/50 and k above the index size, an allowed_rids filter: find_nearest must equal the old algorithm (stable merge of the raw per-bucket lists) on A and on B; A twice
# (two builds) and B once: when the two A builds agree, B's digest must equal them. A stamp remembers a pass for these hashes. Prints "trees ok" or exits 1: the study REFUSES to run on a failed differential.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ -n "$SHA_WHEEL_A" ] && [ -n "$SHA_WHEEL_B" ] && [ -n "$WANT_TREE_A" ] && [ -n "$WANT_TREE_B" ] || { echo "wheels are not built/pinned: run wheels.sh A and wheels.sh B first (MEASURE-QUEUE lines fnk-wheel-A / fnk-wheel-B)"; exit 1; }
[ -s "$H/data.sha256" ] || { echo "data.sha256 missing: dry.sh writes it the first time"; exit 1; }
( cd "$FNK_DATA_DIR" && sha256sum -c --quiet "$H/data.sha256" ) || { echo "screen data changed: stop"; exit 1; }
mkdir -p "$BASE/x" "$WORK"
for X in A B; do
  eval "NAME=\$WHEEL_${X}_NAME; PIN=\$SHA_WHEEL_${X}; WT=\$WANT_TREE_${X}"; W=$BASE/wheels/$X/$NAME
  [ "$(sha "$W")" = "$PIN" ] || { echo "wheel $X does not match its pinned hash: stop"; exit 1; }
  if [ "$(th "$(tree_of $X)" 2> /dev/null)" != "$WT" ]; then rm -rf "$(tree_of $X)"; mkdir -p "$(tree_of $X)"; unzip -q "$W" -d "$(tree_of $X)" || exit 1; fi
  [ "$(th "$(tree_of $X)")" = "$WT" ] || { echo "tree $X does not match the pinned hash: stop"; exit 1; }
done
A=$(tree_of A); B=$(tree_of B)
RV=$(cd "$A" && find . -path '*/arcadedb/vector.py' | head -1 | sed 's|^\./||'); RJ=$(cd "$A" && find . -name 'arcadedb-python-bridge*.jar' | head -1 | sed 's|^\./||')
[ -n "$RV" ] && [ -n "$RJ" ] || { echo "tree identity: vector.py or the bridge jar not found in the wheel: stop"; exit 1; }
GOT=$(diff -rq "$A" "$B" 2>&1 | grep -v -E 'dist-info|__pycache__|\.pyc|_version|version\.py' | sed -E 's/^Files (.*) and .* differ$/\1/; s/^Only in /ONLY /' | sed "s|^$A/||" | sort)
WANTD=$(printf '%s\n%s\n' "$RV" "$RJ" | sort)
[ "$GOT" = "$WANTD" ] || { echo "tree identity FAILED: A and B must differ in exactly $RV and $RJ, got:"; echo "$GOT"; exit 1; }
git -C "$REPO" show "$SHA_BASE:src/arcadedb/vector.py" | cmp -s - "$A/$RV" || { echo "A's vector.py is not $SHA_BASE's: stop"; exit 1; }
git -C "$REPO" show "$SHA_HEAD:src/arcadedb/vector.py" | cmp -s - "$B/$RV" || { echo "B's vector.py is not $SHA_HEAD's: stop"; exit 1; }
[ "$(unzip -p "$A/$RJ" 'com/arcadedb/python/GraphCalls.class' | grep -a -c topHits)" = 0 ] || { echo "A's bridge jar already has topHits: stop"; exit 1; }
[ "$(unzip -p "$B/$RJ" 'com/arcadedb/python/GraphCalls.class' | grep -a -c topHits)" -ge 1 ] || { echo "B's bridge jar has no topHits: stop"; exit 1; }
STAMP=$BASE/differential.ok; WANT="$(cat "$H/check.py" | sha256sum | cut -d' ' -f1) $WANT_TREE_A $WANT_TREE_B"
if [ "$(cat "$STAMP" 2> /dev/null)" != "$WANT" ]; then
  for R in A1:A A2:A B1:B; do
    L=${R%%:*}; X=${R##*:}; mkdir -p "$WORK/check.$L"
    env -u PYTHONPATH ARCADEDB_JVM_ARGS=-Xmx1g PYTHONPATH="$(tree_of $X)" BENCH_WORK="$WORK/check.$L" taskset -c 14,15 nice -n 10 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "jpype1==$JP" python "$H/check.py" "$L" 2>&1 < /dev/null \
      | grep -a -o 'DIFF {.*' | sed 's/^DIFF //' > "$WORK/check.$L.json"
    [ -s "$WORK/check.$L.json" ] || { echo "differential: no output for $L: stop (see uv run python check.py $L)"; exit 1; }
  done
  python3 -I - "$WORK" <<'PY' || { echo "correctness differential FAILED: the study refuses to run"; exit 1; }
import json, sys
w = sys.argv[1]; r = {k: json.load(open(f"{w}/check.{k}.json")) for k in ("A1", "A2", "B1")}; bad = 0
for k, v in r.items():
    print(f"{k}: {v['compared']} comparisons, {v['bad']} differ from the old algorithm, wraps {v['wraps']}")
    if v["bad"] or not v["ok"]: bad += 1
if r["A1"]["digest"] == r["A2"]["digest"]:
    same = r["B1"]["digest"] == r["A1"]["digest"]; print("A built twice gives the same answers; B equals A:", same); bad += 0 if same else 1
else: print("A built twice gives different answers (non-deterministic build): the cross-build comparison is void, the within-process comparison above is the gate")
sys.exit(1 if bad else 0)
PY
  echo "$WANT" > "$STAMP"
fi
echo "trees ok (identity and differential passed)"
