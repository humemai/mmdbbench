#!/usr/bin/env bash
# followup-vertices.sh: README amendment 1 (2026-11-10 12:5x KST, written before any cycle of it). The main run had 1 failure in 290 kill cycles of the candidate JVM arm
# (path vertices, seed 9: stored 36332, a contiguous prefix 0..36331 that is not a multiple of 5000, no duplicates, values right, reopen ok) and 0 in the released JVM arm.
# This follow-up runs ONLY the JVM `vertices` path, released and candidate, 200 new seeded cycles per arm (seeds 101 to 300), arms alternated per seed, and prints the
# distribution of the stored counts. Output: results-followup/<arm>.jsonl and results-followup/score.txt. Same trees and rules as run.sh.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
REL=$HOME/build-scratch/result-transport-ab-pair-release-26.11.1/x
CAND=$HOME/build-scratch/bindings-post1-glue-ab-20261109/x
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
declare -A TREE=([rel_jvm]=$REL/jvm [cand_jvm]=$CAND/B-jvm)
declare -A SHA=([rel_jvm]=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74 [cand_jvm]=01845e6e3e59f7581ffd771e2ff3ddb677eaa080b18f4d4c9768cb1e39d4614b)
for a in rel_jvm cand_jvm; do [ "$(th "${TREE[$a]}")" = "${SHA[$a]}" ] || { echo "followup: tree of $a does not match its pinned hash: stop" >&2; exit 2; }; done
OUT=$HERE/results-followup
[ -z "$(ls "$OUT" 2> /dev/null)" ] || { echo "followup: $OUT is not empty: move it aside first" >&2; exit 2; }
mkdir -p "$OUT"
{ echo "date: $(date -Is)"; echo "path vertices only, seeds 101..300, arms rel_jvm cand_jvm"; for a in rel_jvm cand_jvm; do echo "tree $a: ${TREE[$a]} sha ${SHA[$a]}"; done; } > "$OUT/RUN-INFO.txt"
WORK=$HOME/build-scratch/ingest-crash-followup-work
for seed in $(seq 101 300); do
  for ai in 0 1; do
    a=$([ $(((ai + seed) % 2)) = 0 ] && echo rel_jvm || echo cand_jvm)
    uv run --no-project --python 3.12 --with numpy==2.5.0 --with pandas==3.0.3 --with pyarrow==25.0.1 --with JPype1==1.7.1 python -I "$HERE/crash.py" run --tree "${TREE[$a]}" --wheel jvm --path vertices --seed "$seed" --work "$WORK/$a" --out "$OUT/$a.jsonl" || echo "cycle failed to run: $a $seed" >> "$OUT/run-errors.txt"
  done
done
rm -rf "$WORK"
uv run --no-project --python 3.12 python -I - "$OUT" > "$OUT/score.txt" << 'PY'
import json, sys, collections
d = sys.argv[1]
for arm in ("rel_jvm", "cand_jvm"):
    rows = [json.loads(l) for l in open(d + "/" + arm + ".jsonl")]
    mid = [r for r in rows if r.get("killed") and not r.get("completed")]
    st = sorted(r["stored"] for r in mid)
    odd = [r for r in mid if r["stored"] % 50000 != 0]
    bad = [r for r in rows if not r.get("reopen") or r.get("values") is not True or r.get("dups")]
    print("%s: %d cycles, %d killed mid-load, stored count not a multiple of 50000 in %d, corruption (no reopen, wrong value or duplicate) in %d" % (arm, len(rows), len(mid), len(odd), len(bad)))
    print("   stored counts of the non-multiples:", [(r["seed"], r["stored"], "prefix" if r.get("prefix") else "NOT a prefix") for r in odd])
PY
cat "$OUT/score.txt"
