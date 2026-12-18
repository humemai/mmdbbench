#!/usr/bin/env bash
# The SurrealDB delete study on v4.1.0, with v3.2.6 as the control (humemai/mmdbbench#796; the study of humemai/arcadedb-embedded-python#483 on v3.3.4: 6 of 12 runs left a deleted person and its edge behind, 0 of 12 on v3.2.4).
# The Worker starts it as `bash ./run_ab.sh` with OUT=<phase> in the environment (default `study`); one claim per phase:
#   OUT=smoke   one run per version (2 cells, about 15 minutes): checks that the harness, the images and the row reader work. Never a result.
#   OUT=study   RUNS (12) runs per version, versions alternating, the control first in each pair: 24 cells of about 7 minutes, about 3 hours.
# Each run is the real l2 graph OLTP cell of the benchmark (`runner.py --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g --tier sweep --workers 1`), a fresh server container (and client container) per cell, untimed.
# One LANE line per run goes to results/$OUT/lane-results.txt; run.log ends with `FINAL PASS $OUT` (every run gave a LANE line) or `FINAL FAIL $OUT rc=N`. A run that LEFT a row behind is a finding, not a failure.
# Environment: HUMEM_HOST_CPUS (the cpus of the claim, default 8-11: four, both containers of the cell are confined to them), WORK_ROOT (where the harness checkout and the corpus root live; on disk, never /tmp), RUNS.
# Needs docker (it builds its own client image, config.env), git, python3 and network access to docker hub and PyPI for the images on the first run.
# Exit: 0 PASS, 1 FAIL (a step failed, or three runs in a row gave no row), 2 usage, SHA256SUMS differ, or HARNESS_SHA not set.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-study}"
case "$OUT" in study | smoke) ;; *) echo "OUT is study or smoke, got '$OUT'" >&2; exit 2 ;; esac
[ "$HARNESS_SHA" != "__SET_AT_SEAL__" ] || { echo "HARNESS_SHA is not set in config.env" >&2; exit 2; }
if [ -f SHA256SUMS ]; then sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }; fi
RES="$HERE/results/$OUT"
mkdir -p "$RES" "$WORK_ROOT" "$BENCH_DATA_DIR"
exec > >(tee -a "$RES/run.log") 2>&1
fail() { echo "FINAL FAIL $OUT rc=$1"; exit 1; }
runs=$RUNS; [ "$OUT" = smoke ] && runs=1
case "$runs" in '' | *[!0-9]*) echo "RUNS must be a positive integer, got '$runs'" >&2; exit 2 ;; esac
runs=$((10#$runs))  # 08 is eight, not an octal error
[ "$runs" -gt 0 ] || { echo "RUNS must be a positive integer" >&2; exit 2; }
CPUS="${HUMEM_HOST_CPUS:-8-11}"
echo "kit surrealdb-delete-4x-20261218c OUT=$OUT runs=$runs cpus=$CPUS harness=$HARNESS_SHA host=$(hostname -s) $(date -Is)"
# the harness at the pinned commit
if [ ! -d "$HARNESS/.git" ]; then git clone --quiet --no-checkout "$HARNESS_URL" "$HARNESS" || fail 1; fi
git -C "$HARNESS" cat-file -e "$HARNESS_SHA^{commit}" 2>/dev/null || git -C "$HARNESS" fetch --quiet origin || fail 1
git -C "$HARNESS" checkout --quiet --detach "$HARNESS_SHA" || fail 1
[ "$(git -C "$HARNESS" rev-parse HEAD)" = "$HARNESS_SHA" ] || fail 1
[ -z "$(git -C "$HARNESS" status --porcelain --untracked-files=no)" ] || { echo "the harness checkout has local changes" >&2; fail 1; }
EXP="$HARNESS/experiments"
# the images: pulled by digest, and asked what they are (the version the server prints is the one the study names)
for pair in "$OLD_VERSION $OLD_IMAGE" "$NEW_VERSION $NEW_IMAGE"; do
  set -- $pair
  docker pull --quiet "$2" > /dev/null || fail 1
  got="$(docker run --rm "$2" version 2>&1 | head -1)"
  case "$got" in "$1 "* | "$1+"*) echo "image $2 reports: $got" ;; *) echo "image $2 reports '$got', not $1" >&2; fail 1 ;; esac
done
mkdir -p "$EXP/docker-wheels"  # the Dockerfile copies it; git does not carry the empty folder
(cd "$EXP" && docker build -q -t "$CLIENT_IMAGE" --build-arg PIP_PACKAGES="$CLIENT_PACKAGES" -f Dockerfile.bench .) || { echo "the client image did not build" >&2; fail 1; }
echo "client image $CLIENT_IMAGE $(docker image inspect "$CLIENT_IMAGE" --format '{{.Id}}')"
sdk="$(docker run --rm "$CLIENT_IMAGE" python -c "import importlib.metadata as m; print(m.version('surrealdb'))")" || fail 1
echo "surrealdb SDK $sdk"; [ "$sdk" = "$CLIENT_SDK" ] || { echo "the client image holds SDK $sdk, not $CLIENT_SDK" >&2; fail 1; }
export BENCH_HOST="${HUMEM_HOST:-$(hostname -s)}" BENCH_DATA="$BENCH_DATA_DIR" BENCH_CPUSET="$CPUS"
{
  echo "harness $HARNESS_SHA"; echo "old $OLD_VERSION $OLD_IMAGE"; echo "new $NEW_VERSION $NEW_IMAGE"
  echo "client $(docker image inspect "$CLIENT_IMAGE" --format '{{.Id}}')"; uname -a; python3 --version
} > "$RES/env.txt"
LOG="$WORK_ROOT/out-$OUT"; mkdir -p "$LOG"
: > "$RES/lane-results.txt"
miss=0
for r in $(seq 1 "$runs"); do
  for v in "$OLD_VERSION" "$NEW_VERSION"; do
    img="$OLD_IMAGE"; [ "$v" = "$NEW_VERSION" ] && img="$NEW_IMAGE"
    jf="lane-$v-$r-$$.jsonl"; log="$LOG/run-$v-$r-$$.log"; t0=$(date +%s)
    SURREAL_IMAGE="$img" python3 -u "$HERE/lane_wrap.py" "$EXP" --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem "$CELL_MEM" --tier sweep --workers 1 --results-file "$jf" > "$log" 2>&1
    rc=$?
    secs=$(( $(date +%s) - t0 ))
    tail -3 "$log"
    line="$(python3 "$HERE/check_row.py" "$EXP/results/$jf" "$v" "$r" "$secs")"
    if [ -n "$line" ]; then miss=0; echo "$line" | tee -a "$RES/lane-results.txt"
    else
      miss=$((miss + 1)); echo "NO LANE LINE for version=$v run=$r (rc=$rc, log $log); consecutive misses $miss"
      [ "$miss" -ge 3 ] && fail 1
    fi
  done
done
for v in "$OLD_VERSION" "$NEW_VERSION"; do
  echo "LANE-SUMMARY version=$v runs=$(grep -c "^LANE version=$v " "$RES/lane-results.txt") runs_with_leftovers=$(grep "^LANE version=$v " "$RES/lane-results.txt" | grep -vc ' clean=yes ')" | tee -a "$RES/lane-results.txt"
done
want=$(( runs * 2 )); have=$(grep -c '^LANE version=' "$RES/lane-results.txt")
[ "$have" -eq "$want" ] || fail 1
echo "FINAL PASS $OUT"
