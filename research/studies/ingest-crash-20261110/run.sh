#!/usr/bin/env bash
# run.sh: the crash-mid-ingest study (README.md): 40 seeded kill cycles per (arm, path), 4 arms, 9 paths. Run as one MEASURE-QUEUE line (cores pinned by the runner); nothing else beside it.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
REL=$HOME/build-scratch/result-transport-ab-pair-release-26.11.1/x
CAND=$HOME/build-scratch/bindings-post1-glue-ab-20261109/x
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
declare -A TREE=([rel_native]=$REL/native [rel_jvm]=$REL/jvm [cand_native]=$CAND/B-native [cand_jvm]=$CAND/B-jvm)
declare -A SHA=([rel_native]=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9 [rel_jvm]=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74 [cand_native]=46169f6af8dc5fe61261b2ca3b7937446f0330ba9cb490f089584e4b97db54c7 [cand_jvm]=01845e6e3e59f7581ffd771e2ff3ddb677eaa080b18f4d4c9768cb1e39d4614b)
for a in "${!TREE[@]}"; do [ "$(th "${TREE[$a]}")" = "${SHA[$a]}" ] || { echo "run.sh: tree of $a does not match its pinned hash: stop" >&2; exit 2; }; done
OUT=${CR_OUT:-$HERE/results}; N=${CR_N:-40}
[ -z "$(ls "$OUT" 2> /dev/null)" ] || { echo "run.sh: $OUT is not empty: move it aside first (one study, one result folder)" >&2; exit 2; }
mkdir -p "$OUT"
{ echo "date: $(date -Is)"; echo "host: $(hostname)"; for a in rel_native rel_jvm cand_native cand_jvm; do echo "tree $a: ${TREE[$a]} sha ${SHA[$a]}"; done; echo "N=$N per (arm, path)"; } > "$OUT/RUN-INFO.txt"
PATHS=(many cols arrow df vertices many_par cols_par arrow_par df_par)
ARMS=(rel_native rel_jvm cand_native cand_jvm)
WORK=$HOME/build-scratch/ingest-crash-work
for seed in $(seq 1 "$N"); do
  for ((pi = 0; pi < ${#PATHS[@]}; pi++)); do
    p=${PATHS[$(((pi + seed) % ${#PATHS[@]}))]}
    for ((ai = 0; ai < ${#ARMS[@]}; ai++)); do
      a=${ARMS[$(((ai + seed) % ${#ARMS[@]}))]}
      w=${a#*_}
      uv run --no-project --python 3.12 --with numpy==2.5.0 --with pandas==3.0.3 --with pyarrow==25.0.1 --with JPype1==1.7.1 python -I "$HERE/crash.py" run --tree "${TREE[$a]}" --wheel "$w" --path "$p" --seed "$seed" --work "$WORK/$a" --out "$OUT/$a.jsonl" || echo "cycle failed to run: $a $p $seed" >> "$OUT/run-errors.txt"
    done
  done
done
rm -rf "$WORK"
uv run --no-project --python 3.12 python -I "$HERE/score.py" "$OUT" > "$OUT/score.txt"
cat "$OUT/score.txt"
