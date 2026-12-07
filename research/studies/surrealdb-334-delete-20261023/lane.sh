#!/usr/bin/env bash
# Alternating-version study of the SurrealDB 3.3.4 l2 OLTP delete leftover, through the REAL benchmark cell
# (runner.py --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g: the olap cell and then the oltp cell,
# exactly as the #483 smoke/rerun ran it), untimed (correctness, not timing).
# Versions alternate 3.2.4, 3.3.4, ... starting with 3.2.4 (base runs >= head runs). RUNS per version (default 12).
# One LANE line per run -> lane-results.txt and stdout. Exits nonzero after 3 consecutive runs without a LANE line.
# Nothing from docker, uv or the runner is filtered: all stderr stays in the output.
# Leftover check: res_graph_delete_n, res_graph_delete_digest, res_graph_delete_edges_digest must be those of an empty scan
# (n 0 and digests 1c61013c3df4605c / 675d5fdb5291e4e4, taken from a clean 3.3.4 row). leftover_ids come from res_graph_delete_sample.
# Launch: NEED_GB=8 setsid nohup bash .../tools/quiet_build.sh bash lane.sh > lane.out 2>&1 < /dev/null &
# Env: RUNS, ONLY_VERSION (3.2.4|3.3.4: one version only, for timing), RES (results file), EXP (checkout's benchmarks/experiments).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
RUNS=${RUNS:-12}
EXP=${EXP:-$BUILD_SCRATCH/wt-lane-334/benchmarks/experiments}   # worktree of origin/main e49424326e
RES=${RES:-$HERE/lane-results.txt}
OUT=${OUT:-$BUILD_SCRATCH/lane-334-out}; mkdir -p "$OUT"
IMG_324=surrealdb/surrealdb@sha256:6a5002363ff5b000b72a55f985203e951e3175e578002954b0e38f113e48a698   # v3.2.4 (runner.py pin on main)
IMG_334=surrealdb/surrealdb@sha256:0d25256bbbe25235beb0ae8d785065fbafade32169956c5b468daebc67de31df   # v3.3.4 amd64 (#483 branch pin)
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=${BENCH_CPUSET:-8-11}
VERSIONS=(3.2.4 3.3.4); [ -n "${ONLY_VERSION:-}" ] && VERSIONS=("$ONLY_VERSION")
miss=0; n=0
for r in $(seq 1 "$RUNS"); do
  for v in "${VERSIONS[@]}"; do
    img=$IMG_324; [ "$v" = 3.3.4 ] && img=$IMG_334
    n=$((n + 1)); jf=lane-$v-$r-$$.jsonl; log=$OUT/run-$v-$r-$$.log
    : > "$log"; t0=$(date +%s); line=""
    for t in $(seq 1 1000); do   # another runner on the host holds the one-runner lock: wait, as the rerun scripts did
      SURREAL_IMAGE=$img python3 -u "$HERE/lane_wrap.py" "$EXP" --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 \
        --mem 4g --results-file "$jf" > "$log" 2>&1; rc=$?
      grep -q "another runner already holds" "$log" && { cat "$log"; sleep 30; t0=$(date +%s); continue; }
      break
    done
    secs=$(( $(date +%s) - t0 ))
    cat "$log"
    line=$(python3 - "$EXP/results/$jf" "$v" "$r" "$secs" <<'PY'
import json, re, sys
f, v, r, secs = sys.argv[1:5]
EMPTY = ("1c61013c3df4605c", "675d5fdb5291e4e4")
try:
    rows = [json.loads(l) for l in open(f)]
except OSError:
    sys.exit(0)
rows = [x for x in rows if x.get("workload") == "oltp"]
if len(rows) != 1 or rows[0].get("error") or rows[0].get("res_graph_delete_n") is None:
    sys.exit(0)
x = rows[0]
want = f"surrealdb-server:{v}"   # the server reports e.g. 3.2.4+20260803.93ab219
if not str(x.get("engine_version")).startswith(want + "+") and x.get("engine_version") != want:
    print(f"engine_version {x.get('engine_version')!r} != {want!r}", file=sys.stderr); sys.exit(0)
n = x["res_graph_delete_n"]; ne = x.get("res_graph_delete_edges_n")
ids = re.findall(r"\((\d+),", x.get("res_graph_delete_sample") or "")
clean = n == 0 and ne == 0 and x.get("res_graph_delete_digest") == EMPTY[0] and x.get("res_graph_delete_edges_digest") == EMPTY[1]
print(f"LANE version={v} run={r} delete_n={n} edges_n={ne} leftover_ids={','.join(ids) if ids else ('none' if clean else 'unknown')} "
      f"clean={'yes' if clean else 'NO'} delete_ops={x.get('delete_ops')} secs={secs}")
PY
)
    if [ -n "$line" ]; then miss=0; echo "$line" | tee -a "$RES"
    else
      miss=$((miss + 1)); echo "NO LANE LINE for version=$v run=$r (rc=$rc, log $log); consecutive misses $miss"
      [ "$miss" -ge 3 ] && { echo "FATAL: 3 consecutive runs without a LANE line"; exit 1; }
    fi
  done
done
for v in "${VERSIONS[@]}"; do
  echo "LANE-SUMMARY version=$v runs=$(grep -c "^LANE version=$v " "$RES") runs_with_leftovers=$(grep "^LANE version=$v " "$RES" | grep -vc ' clean=yes ')"
done
echo "LANE DONE $(date -Is)"
