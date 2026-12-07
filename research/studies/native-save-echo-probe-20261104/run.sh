#!/usr/bin/env bash
# REMOVE WHEN: the TA-5 verdict (native save() echo, PR 246) is recorded in BACKLOG-bindings.md and the study native-save-echo-ab-laptop-20261104 is finished or dropped.
# run.sh: the step-0 probe of TA-5, UNTIMED (MEASURE job: runs alone, cores 8-15 only). Four forms (insert_small, insert_medium, update_small, update_medium) on two trees (A = main CI wheel + PR 194, B = A + PR 246; the trees of ../native-save-echo-ab-laptop-20261104, built by its pin.sh),
# ONE fresh process per (form, arm), then score.py prints the VERDICT line. Start it only through MEASURE-QUEUE.txt (quiet_build.sh), never by hand on the laptop (CORES.md). The stdout of this script (the queue redirect) is queue.out; ../native-save-echo-ab-laptop-20261104/release_if_survive.sh reads its VERDICT line.
# Env (defaults): OUT=$H/out-<UTC date>  WORK=$HOME/build-scratch/tmp/native-save-echo-probe  N=1500  REPS=5  K=400  CPUS=8-15 (only 8..15 accepted)  PYV=3.12  NP=2.5.4  PROC_TIMEOUT=600  SMOKE=1 (N=200, REPS=2, K=100: plumbing only)
# Exit: 0 only when every process exited 0 with CHECK ok probe and score.py printed a VERDICT line (survive or drop); 1 otherwise (all cells still run); 2 bad arguments or environment.
set -u
H=$(cd "$(dirname "$0")" && pwd); S=$H/../native-save-echo-ab-laptop-20261104
[ -s "$S/pinned.env" ] || { echo "run.sh: $S/pinned.env is missing: run the study's pin.sh first" >&2; exit 2; }
. "$S/env.sh" || exit 2
for t in "$TREE_A" "$TREE_B"; do [ -d "$t/arcadedb" ] || { echo "run.sh: tree $t is missing: run the study's prep.sh" >&2; exit 2; }; done
SMOKE=${SMOKE:-0}
if [ "$SMOKE" = 1 ]; then N=${N:-200}; REPS=${REPS:-2}; K=${K:-100}; else N=${N:-1500}; REPS=${REPS:-5}; K=${K:-400}; fi
CPUS=${CPUS:-8-15}; PROC_TIMEOUT=${PROC_TIMEOUT:-600}; NP=${NP:-$NP_}
OUT=${OUT:-$H/out-$([ "$SMOKE" = 1 ] && echo smoke || date -u +%Y%m%d)}
WORK=${WORK:-$HOME/build-scratch/tmp/native-save-echo-probe}
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed for this job (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null || { echo "run.sh: uv not found" >&2; exit 2; }
command -v taskset > /dev/null || { echo "run.sh: taskset not found" >&2; exit 2; }
taskset -c "$CPUS" true || { echo "run.sh: taskset -c $CPUS failed" >&2; exit 2; }
[ -s "$H/probe.py" ] && [ -s "$H/score.py" ] || { echo "run.sh: probe.py or score.py is missing next to run.sh" >&2; exit 2; }
mkdir -p "$OUT" "$WORK" || exit 2
TMPD=$(mktemp -d "$WORK/run.XXXXXX") || exit 2
sha256sum "$TREE_A/arcadedb/_native/records.py" "$TREE_B/arcadedb/_native/records.py" "$TREE_A/arcadedb/_native/database.py" > "$OUT/FILES.sha256"
rc=0
for form in insert_small insert_medium update_small update_medium; do
  for arm in A B; do
    if [ "$arm" = A ]; then tree=$TREE_A; else tree=$TREE_B; fi
    log=$OUT/$form-$arm.log
    echo "== $form $arm ($(date -u +%H:%M:%S))"
    env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_NATIVE_BIN_REPLY -u ARCADEDB_NATIVE_LAZY_CMD ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$tree" PYTHONHASHSEED=0 TMPDIR="$TMPD" BENCH_WORK="$TMPD" N="$N" REPS="$REPS" K="$K" \
      timeout "$PROC_TIMEOUT" taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$H/probe.py" "$form" "$arm" > "$log" 2>&1 < /dev/null; st=$?
    echo "   exit=$st $(grep -a -c '^RESULT' "$log") results"
    if [ "$st" -ne 0 ]; then echo "   FAIL exit $st (see $log)"; rc=1; fi
    grep -a -q '^CHECK ok probe' "$log" || { echo "   FAIL no 'CHECK ok probe' in $log"; rc=1; }
    case "$arm:$form" in B:*) grep -a -q 'pr246_marker=True' "$log" || { echo "   FAIL arm B tree has no PR 246 marker ($log)"; rc=1; };; A:*) grep -a -q 'pr246_marker=False' "$log" || { echo "   FAIL arm A tree has the PR 246 marker ($log)"; rc=1; };; esac
  done
done
uv run --no-project --offline --python "$PYV" python -I "$H/score.py" "$OUT" | tee "$OUT/SUMMARY.txt"
grep -q '^VERDICT \(survive\|drop\)' "$OUT/SUMMARY.txt" || { echo "   FAIL no VERDICT survive|drop line (score.py)"; rc=1; }
[ -d "$TMPD" ] && case $TMPD in "$WORK"/run.*) rm -rf -- "$TMPD";; esac
exit $rc
