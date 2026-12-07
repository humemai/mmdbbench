#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into DECISIONS #300.
# run.sh: the untimed SCREEN of jvector's math provider for the dense index build, native wheel against JVM wheel, cores 8-11, NO speed claim. Arms, sizes, cells and the decision rule are in README.md (written before any run).
# One FRESH PROCESS per cell (profile.py), REP-MAJOR: the outer loop is the repetition (3), inside it the dimension (96, 768) and the arm (the arm list ROTATED by the repetition, so no arm sits in a fixed slot).
# Every process creates its own fresh database under $WORK (removed afterwards), with ONE wheel tree (the released-pair trees of the result-transport study) first on sys.path, through
#   taskset -c 8-11 timeout uv run --no-project --offline --python 3.12 --with numpy==2.5.4 [--with JPype1==1.7.1 for the JVM wheel] python -I profile.py ...
# The provider is set per arm through ARCADEDB_VECTOR_PROVIDER (native wheel: unset, default, panama) or through -Djvector.vectorization_provider in ARCADEDB_JVM_ARGS (JVM wheel control); both wheels get -Xmx4g.
# The script asserts first that a process pinned to 8-11 sees exactly 4 cpus (the cell record columns cpus and runtime_cpus must be 4 too, else score.py makes the cell VOID), and before every cell waits for quiet:
# busy share of cores 8-11 over 3 s windows at most 0.05, up to 120 s (the pattern of repros/bindings-readpath-profile-20261109/run.sh); the seconds waited go to <label>.waited.txt, and <label>.foreign.txt stays empty when it got quiet.
# The exact top-10 answer of the 200 queries is computed ONCE per (dimension, n) before the first cell (profile.py --make-gt, results/gt/), and every cell checks its queries against the stored ones.
# A cell the time limit kills (N-panama: 600 s, all others 1800 s) keeps its RUNNING record, which score.py reads as CENSORED; the remaining repetitions of that arm at that dimension are skipped (<label>.skipped.txt) and count as not faster.
# Smoke (VPS_SMOKE=1, used by test.sh only): n 2,000 at both dimensions, 1 repetition, own output directory with a time suffix; the other VPS_* overrides are refused outside smoke.
# Output: results/cells/<label>.json (profile.py), .stdout, .err, .wrap.txt (rc), .foreign.txt, .waited.txt, .skipped.txt; results/gt/; results/RUN-INFO.txt; results/score.txt (score.py).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# ---- pinned inputs (checked at every start; copies of the result-transport study's env.sh of 2026-11-06, which this study reads and never modifies)
IN=${VPS_IN:-$HOME/build-scratch/result-transport-ab-pair-release-26.11.1}
TREE_N=$IN/x/native          # unzipped arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl, sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54 (bindings 2f28a328be, engine a3a5d12457); ships libjvector-x86_64.so
TREE_SHA_N=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9      # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_J=$IN/x/jvm             # unzipped arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl, sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934 (same bindings commit, engine jars a3a5d12457)
TREE_SHA_J=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74
PIN=8-11
PYV=3.12; NP=2.5.4; JP=1.7.1
ISO="-Xmx4g"
SMOKE=${VPS_SMOKE:-0}
DIMS="96 768"
ARMS="N-dflt N-scalar N-panama J-dflt J-scalar"
if [ "$SMOKE" = 1 ]; then
  REPS=1; N96=2000; N768=2000; TMO=600; TMO_PANAMA=300
  OUT=$HERE/smoke-$(date +%Y%m%d%H%M%S); SMOKEARG=--smoke
else
  for v in VPS_REPS VPS_N96 VPS_N768; do [ -z "${!v:-}" ] || { echo "run.sh: $v is only for VPS_SMOKE=1" >&2; exit 2; }; done
  REPS=3; N96=300000; N768=100000; TMO=1800; TMO_PANAMA=600
  OUT=$HERE/results; SMOKEARG=
  if [ -d "$OUT/cells" ] && [ -n "$(ls "$OUT/cells" 2> /dev/null)" ]; then echo "run.sh: $OUT/cells is not empty: move it aside first (one study, one result folder)" >&2; exit 2; fi
fi
CELLS=$OUT/cells
GTD=$OUT/gt
WORK=${VPS_WORK:-$HOME/build-scratch/vector-provider-screen-20261109/work}
mkdir -p "$CELLS" "$GTD" "$WORK"
[ "$(taskset -c "$PIN" nproc)" = 4 ] || { echo "run.sh: a process pinned to $PIN does not see exactly 4 cpus" >&2; exit 4; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(th "$TREE_N")" = "$TREE_SHA_N" ] || { echo "run.sh: the native wheel tree $TREE_N does not match its pinned hash $TREE_SHA_N: stop" >&2; exit 2; }
[ "$(th "$TREE_J")" = "$TREE_SHA_J" ] || { echo "run.sh: the JVM wheel tree $TREE_J does not match its pinned hash $TREE_SHA_J: stop" >&2; exit 2; }
nof() { case "$1" in 96) echo "$N96";; 768) echo "$N768";; *) echo "run.sh: no size for dimension $1" >&2; return 1;; esac; }

busy_sample() { awk '$1 ~ /^cpu(8|9|10|11)$/ { t = 0; for (i = 2; i <= 9; i++) t += $i; tot += t; idle += $5 + $6 } END { print tot, idle }' /proc/stat; }
foreign_check() { # foreign_check FILE WAITFILE: wait until the busy share of cores 8-11 over a 3 s window is at most 0.05 (up to 120 s); FILE stays empty when it got quiet
  local t0=$SECONDS a b sh
  : > "$1"
  while :; do
    a=$(busy_sample); sleep 3; b=$(busy_sample)
    sh=$(awk -v a="$a" -v b="$b" 'BEGIN { split(a, x, " "); split(b, y, " "); dt = y[1] - x[1]; di = y[2] - x[2]; printf "%.3f", (dt > 0) ? 1 - di / dt : 1 }')
    if awk -v s="$sh" 'BEGIN { exit !(s <= 0.05) }'; then echo "waited $((SECONDS - t0)) s, last busy share $sh" > "$2"; return 0; fi
    if [ $((SECONDS - t0)) -ge 120 ]; then
      echo "busy share $sh of cores 8-11 in the last 3 s window; never at most 0.05 within 120 s" > "$1"
      echo "waited $((SECONDS - t0)) s, never quiet (last busy share $sh)" > "$2"
      return 0
    fi
  done
}
rotate() { # rotate "a b c" REP: the list rotated left by REP-1
  local -a l; read -r -a l <<< "$1"; local n=${#l[@]} k=$(( ($2 - 1) % ${#l[@]} )) i out=()
  for ((i = 0; i < n; i++)); do out+=("${l[$(( (i + k) % n ))]}"); done
  echo "${out[*]}"
}
# ---- the exact answer, once per (dimension, n): a brute force over all rows in float64 (no wheel is loaded)
for dim in $DIMS; do
  n=$(nof "$dim")
  gt=$GTD/gt-$dim-$n.npz
  rm -f "$gt"
  ( cd "$WORK" && env PYTHONDONTWRITEBYTECODE=1 taskset -c "$PIN" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" \
      python -I "$HERE/profile.py" --make-gt --dim "$dim" --n "$n" --out "$gt" > "$GTD/gt-$dim.log" 2>&1 < /dev/null ) || { echo "run.sh: the exact answer for dimension $dim failed, read $GTD/gt-$dim.log" >&2; exit 5; }
  [ -s "$gt" ] || { echo "run.sh: $gt was not written" >&2; exit 5; }
done
declare -A CENS=()
FAILED=0
EXPECT=0
runcell() { # runcell ARM DIM REP
  local arm=$1 dim=$2 rep=$3 rc=0 w tree wheel tmo n label gt
  local -a envv=() deps=()
  label="$arm-d$dim-r$rep"
  n=$(nof "$dim")
  gt=$GTD/gt-$dim-$n.npz
  if [ -n "${CENS[$arm/$dim]:-}" ]; then
    echo "skipped: $arm at $dim dimensions was killed by its time limit in an earlier repetition (CENSORED); it counts as not faster" > "$CELLS/$label.skipped.txt"
    return 0
  fi
  EXPECT=$((EXPECT + 1))
  tmo=$TMO
  case "$arm" in
    N-dflt) wheel=native; tree=$TREE_N; envv=("ARCADEDB_NATIVE_ISOLATE_ARGS=$ISO");;
    N-scalar) wheel=native; tree=$TREE_N; envv=("ARCADEDB_NATIVE_ISOLATE_ARGS=$ISO" "ARCADEDB_VECTOR_PROVIDER=default");;
    N-panama) wheel=native; tree=$TREE_N; tmo=$TMO_PANAMA; envv=("ARCADEDB_NATIVE_ISOLATE_ARGS=$ISO" "ARCADEDB_VECTOR_PROVIDER=panama");;
    J-dflt) wheel=jvm; tree=$TREE_J; deps=(--with "JPype1==$JP"); envv=("ARCADEDB_JVM_ARGS=$ISO");;
    J-scalar) wheel=jvm; tree=$TREE_J; deps=(--with "JPype1==$JP"); envv=("ARCADEDB_JVM_ARGS=$ISO -Djvector.vectorization_provider=default");;
    *) echo "run.sh: unknown arm $arm" >&2; return 1;;
  esac
  w=$WORK/$label; rm -rf "$w"; mkdir -p "$w"
  foreign_check "$CELLS/$label.foreign.txt" "$CELLS/$label.waited.txt"
  ( cd "$w" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_VECTOR_PROVIDER -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 "${envv[@]}" \
      taskset -c "$PIN" timeout -k 20 "$tmo" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" ${deps[@]+"${deps[@]}"} \
      python -I "$HERE/profile.py" --tree "$tree" --wheel "$wheel" --arm "$arm" --dim "$dim" --n "$n" --rep "$rep" --gt "$gt" --db "$w/db" --out "$CELLS/$label.json" $SMOKEARG \
      > "$CELLS/$label.stdout" 2> "$CELLS/$label.err" < /dev/null ) || rc=$?
  printf 'rc=%s\n' "$rc" > "$CELLS/$label.wrap.txt"
  rm -rf "$w"
  if [ "$rc" = 124 ] || [ "$rc" = 137 ]; then
    CENS[$arm/$dim]=1                                  # a time-limit kill is a result (CENSORED), not a failure of the script
    echo "run.sh: $label hit its ${tmo} s limit (CENSORED)"
  elif [ "$rc" != 0 ]; then
    echo "run.sh: $label exited $rc" >&2; FAILED=$((FAILED + 1))
  fi
  return 0
}
{
  echo "date: $(date -Is)"; echo "host: $(hostname)"; echo "kernel: $(uname -r)"; echo "uv: $(uv --version)"
  echo "trees: native $TREE_N sha $TREE_SHA_N; jvm $TREE_J sha $TREE_SHA_J"
  echo "pin: $PIN, heap flag $ISO in both wheels, dims: $DIMS, n: 96 -> $N96, 768 -> $N768, arms: $ARMS, reps: $REPS, smoke: $SMOKE, limits: ${TMO} s, N-panama ${TMO_PANAMA} s"
  echo "cgroup of this script: $(cat /proc/self/cgroup | tr '\n' ' ')"
  for f in run.sh profile.py score.py README.md; do [ ! -e "$HERE/$f" ] || echo "file: $f $(sha256sum "$HERE/$f" | cut -d' ' -f1)"; done
  for f in "$GTD"/*.npz; do echo "gt: $(basename "$f") $(sha256sum "$f" | cut -d' ' -f1)"; done
} > "$OUT/RUN-INFO.txt"
for rep in $(seq 1 "$REPS"); do
  for dim in $DIMS; do
    for arm in $(rotate "$ARMS" "$rep"); do
      runcell "$arm" "$dim" "$rep"
    done
  done
done
# empty runs fail loudly: the number of result files against the number of cells started; a nonempty foreign-load file is reported (score.py makes that cell VOID)
BAD=0
got=$( { ls "$CELLS"/*.json 2> /dev/null || true; } | wc -l)
[ "$got" = "$EXPECT" ] || { echo "run.sh: $got result files, expected $EXPECT" >&2; BAD=1; }
for f in "$CELLS"/*.foreign.txt; do [ ! -s "$f" ] || echo "run.sh: FOREIGN LOAD before $(basename "$f" .foreign.txt): $(cat "$f")"; done
[ "$FAILED" = 0 ] || { echo "run.sh: $FAILED processes exited nonzero" >&2; BAD=1; }
uv run --no-project python -I "$HERE/score.py" --results "$OUT" $SMOKEARG > "$OUT/score.txt" 2>&1 || echo "run.sh: score.py exited nonzero, read $OUT/score.txt"
[ "$BAD" = 0 ] || exit 3
echo "run.sh: done $(date -Is), $EXPECT cells; table and verdict in $OUT/score.txt"
