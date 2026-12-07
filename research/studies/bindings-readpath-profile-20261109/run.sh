#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/native-wheel-large-result-analysis-20261109.md.
# run.sh: the untimed profile study of the native wheel's result-read path, cores 8-11, descriptive, NO speed claim. Cells, rules and the decision rule are in README.md (written before any run).
# One FRESH PROCESS per cell (profile.py), REP-MAJOR: the outer loop is the repetition (3), inside it rows (100000, 1000000), the path, and the mode (the mode list ROTATED by the repetition, so no mode sits in a fixed slot).
# Every process starts on a fresh cp -r of the template database (not timed, removed afterwards), with ONE wheel tree (the released-pair native wheel of the result-transport study) on sys.path, through
#   taskset -c 8-11 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with pyarrow==26.0.0 --with pandas==3.1.0 --with polars==2.1.0 python -I profile.py ...
# The script asserts first that a process pinned to 8-11 sees exactly 4 cpus (the cell row column cpus must be 4 too, else score.py makes the cell VOID), and before every cell waits for quiet:
# busy share of cores 8-11 over 3 s windows at most 0.05, up to 120 s (the pattern of repros/own-vector-20261107/native-rung/run_native_rung.sh); the seconds waited go to <label>.waited.txt, and <label>.foreign.txt stays empty when it got quiet.
# Smoke (RP_SMOKE=1, used by test.sh only): 10,000 rows, 2 paths, 1 repetition, 5 first() calls per block, own output directory with a time suffix; the other RP_* overrides are refused outside smoke.
# Output: results/cells/<label>.json (profile.py), .stdout (Java GC log + PHASE markers), .err, .wrap.txt (rc), .foreign.txt, .waited.txt; results/RUN-INFO.txt; results/score.txt (score.py).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# ---- pinned inputs (checked at every start; the values are copies of the result-transport study's env.sh and template/*.sha256 of 2026-11-06, which this study reads and never modifies)
IN=${RP_IN:-$HOME/build-scratch/result-transport-ab-pair-release-26.11.1}
TREE=$IN/x/native            # unzipped arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl, sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54 (bindings 2f28a328be, engine a3a5d12457)
TREE_SHA=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9      # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TMPL=$IN/template            # $TMPL/<width>/db, 1,000,000 documents of type D
SHA_NARROW=f14a2d88e28d48c3172d271352895132723c9414b946457f3f4a558af8ab8843   # find . -type f | sort | sha256sum | sha256sum, of $TMPL/narrow/db
SHA_WIDE=f4a04ff9006a9465f872f7af84e1cea92698ab897ec88a228b627e826318ba97
PIN=8-11
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; PL=2.1.0
SMOKE=${RP_SMOKE:-0}
if [ "$SMOKE" = 1 ]; then
  ROWS=${RP_ROWS:-10000}; PATHS=${RP_PATHS:-"to_arrow to_dataframe"}; MODES=${RP_MODES:-"split nogc jgc jxms kind1"}; REPS=${RP_REPS:-1}; FIRSTCALLS=${RP_FIRST_CALLS:-5}
  OUT=$HERE/smoke-$(date +%Y%m%d%H%M%S); SMOKEARG=--smoke
else
  for v in RP_ROWS RP_PATHS RP_MODES RP_REPS RP_FIRST_CALLS; do [ -z "${!v:-}" ] || { echo "run.sh: $v is only for RP_SMOKE=1" >&2; exit 2; }; done
  ROWS="100000 1000000"; PATHS="to_arrow to_columns to_dataframe to_polars"; MODES="split nogc jgc jxms kind1"; REPS=3; FIRSTCALLS=50
  OUT=$HERE/results; SMOKEARG=
  if [ -d "$OUT/cells" ] && [ -n "$(ls "$OUT/cells" 2> /dev/null)" ]; then echo "run.sh: $OUT/cells is not empty: move it aside first (one study, one result folder)" >&2; exit 2; fi
fi
CELLS=$OUT/cells
WORK=${RP_WORK:-$HOME/build-scratch/bindings-readpath-profile-20261109/work}
HEAPMB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)   # the wheel's default 50% of RAM written out, as the result-transport study does (Serial GC, no -Xms in the base arms)
mkdir -p "$CELLS" "$WORK"
[ "$(taskset -c "$PIN" nproc)" = 4 ] || { echo "run.sh: a process pinned to $PIN does not see exactly 4 cpus" >&2; exit 4; }
dh() { ( cd "$1" && find . -type f | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(th "$TREE")" = "$TREE_SHA" ] || { echo "run.sh: the wheel tree $TREE does not match its pinned hash $TREE_SHA: stop" >&2; exit 2; }
[ "$(dh "$TMPL/narrow/db")" = "$SHA_NARROW" ] || { echo "run.sh: template narrow changed since it was pinned: stop" >&2; exit 2; }
[ "$(dh "$TMPL/wide/db")" = "$SHA_WIDE" ] || { echo "run.sh: template wide changed since it was pinned: stop" >&2; exit 2; }
CPROF_ROWS=${ROWS%% *}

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
FAILED=0
EXPECT=0
runcell() { # runcell LABEL MODE PATH ROWS REP WIDTH
  local label=$1 mode=$2 path=$3 rows=$4 rep=$5 width=$6 rc=0 iso w
  local -a extra=()
  EXPECT=$((EXPECT + 1))
  w=$WORK/$label; rm -rf "$w"; mkdir -p "$w"; cp -r "$TMPL/$width/db" "$w/db"; sync
  iso="-Xmx${HEAPMB}m"
  case "$mode" in
    jgc) iso="$iso -XX:+PrintGC -XX:+VerboseGC";;
    jxms) iso="$iso -XX:+PrintGC -XX:+VerboseGC -Xms256m";;
  esac
  [ "$mode" != first ] || extra=(--first-calls "$FIRSTCALLS")
  foreign_check "$CELLS/$label.foreign.txt" "$CELLS/$label.waited.txt"
  ( cd "$w" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$iso" \
      taskset -c "$PIN" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" --with "polars==$PL" \
      python -I "$HERE/profile.py" --tree "$TREE" --db "$w/db" --mode "$mode" --path "$path" --rows "$rows" --rep "$rep" --width "$width" --out "$CELLS/$label.json" ${extra[@]+"${extra[@]}"} \
      > "$CELLS/$label.stdout" 2> "$CELLS/$label.err" < /dev/null ) || rc=$?
  printf 'rc=%s\n' "$rc" > "$CELLS/$label.wrap.txt"
  rm -rf "$w"
  [ "$rc" = 0 ] || { echo "run.sh: $label exited $rc" >&2; FAILED=$((FAILED + 1)); }
}
{
  echo "date: $(date -Is)"; echo "host: $(hostname)"; echo "kernel: $(uname -r)"; echo "uv: $(uv --version)"
  echo "tree: $TREE sha $TREE_SHA"; echo "templates: narrow $SHA_NARROW wide $SHA_WIDE"
  echo "pin: $PIN, heap flag -Xmx${HEAPMB}m, rows: $ROWS, paths: $PATHS, modes: $MODES, reps: $REPS, smoke: $SMOKE"
  for f in run.sh profile.py score.py README.md; do [ ! -e "$HERE/$f" ] || echo "file: $f $(sha256sum "$HERE/$f" | cut -d' ' -f1)"; done
} > "$OUT/RUN-INFO.txt"
for rep in $(seq 1 "$REPS"); do
  for rows in $ROWS; do
    for path in $PATHS; do
      for mode in $(rotate "$MODES" "$rep"); do
        if [ "$mode" = kind1 ] && [ "$path" = to_dataframe ]; then continue; fi   # pandas does not call columns._kind
        runcell "$mode-$path-$rows-r$rep" "$mode" "$path" "$rows" "$rep" narrow
      done
    done
  done
  for width in narrow wide; do runcell "first-$width-r$rep" first "" 0 "$rep" "$width"; done
  if [ "$rep" = 1 ]; then
    for path in $PATHS; do runcell "cprof-$path-$CPROF_ROWS-r1" cprof "$path" "$CPROF_ROWS" 1 narrow; done
  fi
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
