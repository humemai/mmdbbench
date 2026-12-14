#!/usr/bin/env bash
# The runner of the first-repetition study (README.md has the pre-registration). The host's Worker starts it as `bash ./run_ab.sh` with OUT=main
# (or OUT=smoke: one block, one rep, no result) on a timed lane without a cell class. Output in ./out/<OUT>/. Needs docker (the served arm) and uv.
# Exit: 0 all repetitions ran, 2 usage or an open pin, 3 a repetition failed.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
. "$HERE/config.env"
OUT="${OUT:?OUT is main or smoke}"
case "$OUT" in main|smoke) ;; *) echo "unknown OUT=$OUT" >&2; exit 2 ;; esac
for v in KIT_REPO_COMMIT KIT_SERVER_IMAGE; do
  case "${!v}" in ""|PENDING*) echo "$v is not pinned" >&2; exit 2 ;; esac
done
D="$HERE/out/$OUT"
# a folder that already holds files would mix an old record with this run: refuse it (move or delete it first)
if [ -n "$(ls -A "$D" 2>/dev/null)" ]; then echo "$D is not empty; move it away first" >&2; exit 2; fi
mkdir -p "$D"
BLOCKS=$KIT_BLOCKS; REPS=$KIT_REPS
[ "$OUT" = smoke ] && { BLOCKS=1; REPS=2; }   # two consecutive repetitions: the second one is what a stale work folder broke
CK="$HERE/checkout"
if [ ! -d "$CK/.git" ]; then git clone --quiet "$KIT_REPO" "$CK"; fi
git -C "$CK" fetch --quiet origin "$KIT_REPO_COMMIT" 2>/dev/null || true
git -C "$CK" checkout --quiet "$KIT_REPO_COMMIT"
mkdir -p "$D/work"
export KIT_SCALE ARCADEDB_HEAP=6g BENCH_DURABILITY=relaxed BENCH_ARCADEDB_HTTP_CLIENT=lean
FAIL=0; LAST_RC=0
CONTAINER=firstrep-srv; ACTIVE_WD=""
cleanup() {   # whatever ended the script: no work folder and no container left behind; the exit status is kept
  local rc=$?
  [ -z "$ACTIVE_WD" ] || rm -rf "$ACTIVE_WD"
  docker rm -f -v "$CONTAINER" >/dev/null 2>&1 || true
  exit "$rc"
}
trap cleanup EXIT
trap "exit 130" INT
trap "exit 143" TERM
uvrun() {   # ARM: the packages of the arm, as the guide's e2 blocks name them
  case "$1" in
    arcadedb_e2) echo "--with arcadedb-jvm==$KIT_ARCADEDB_JVM --with numpy==$KIT_NUMPY" ;;
    duckdb_e2) echo "--with duckdb==$KIT_DUCKDB --with numpy==$KIT_NUMPY --with pyarrow==$KIT_PYARROW" ;;
    arcadedb_e2_server) echo "--with numpy==$KIT_NUMPY" ;;
  esac
}
rep() {     # ARM COND BLOCK REP EVICT: one fresh process (and for the served arm one fresh container) with its own page-cache record
  local arm=$1 cond=$2 block=$3 n=$4 ev=$5 name=$CONTAINER
  LAST_RC=0
  if [ "$arm" = arcadedb_e2_server ]; then
    docker rm -f -v "$name" >/dev/null 2>&1 || true
    docker run -d --name "$name" -p 127.0.0.1:2480:2480 -e ARCADEDB_OPTS_MEMORY=-Xmx6g -e ARCADEDB_OPTS_GC= \
      -e JAVA_OPTS="-Darcadedb.server.rootPassword=dbbenchpass -Darcadedb.server.defaultDatabases=bench[root] -Darcadedb.queryMaxHeapElementsAllowedPerOp=5000000" \
      "$KIT_SERVER_IMAGE" >/dev/null
    timeout 120 sh -c 'until curl -sf http://127.0.0.1:2480/api/v1/ready; do sleep 1; done'
    [ -f "$D/settings_server.json" ] || docker inspect --format '{{json .Config.Env}} {{json .HostConfig}}' "$name" > "$D/settings_server.json"
    export BENCH_SERVER_HOST=127.0.0.1 BENCH_SERVER_PORT=2480
  fi
  # a private work folder per repetition under the run's own output (not /tmp, which is RAM), empty at the start and removed at the end whatever the outcome
  local wd="$D/work/${arm}_${block}_${cond}_${n}"
  rm -rf "$wd" && mkdir -p "$wd"; ACTIVE_WD="$wd"
  # shellcheck disable=SC2046
  BENCH_WORKDIR="$wd" uv run --no-project --quiet --python "$KIT_PYTHON" $(uvrun "$arm") python -I -B "$HERE/rep.py" "$arm" "$cond" "$block" "$n" "$ev" "$D" "$CK" > "$D/log_${arm}_${block}_${cond}_${n}.txt" 2>&1 || { FAIL=1; LAST_RC=1; }
  rm -rf "$wd"; ACTIVE_WD=""
  if [ "$arm" = arcadedb_e2_server ]; then docker rm -f -v "$name" >/dev/null 2>&1 || true; fi
  mv -f "$D/rep_${block}_${cond}_${n}.json" "$D/rep_${arm}_${block}_${cond}_${n}.json" 2>/dev/null || true
  mv -f "$D/row_${block}_${cond}_${n}.json" "$D/row_${arm}_${block}_${cond}_${n}.json" 2>/dev/null || true
}
cond() {    # ARM COND BLOCK: U (evict once before repetition 1, then reps), W (one untimed prime run, then reps), E (prime, evict before every rep)
  local arm=$1 c=$2 block=$3 r
  case "$c" in
    U) for r in $(seq 1 "$REPS"); do rep "$arm" U "$block" "$r" $([ "$r" = 1 ] && echo 1 || echo 0); done ;;
    W|E)   # a failed prime run (rep 0) leaves the condition unmeasured: a marker for score.py, which then writes no reading for the arm
      rep "$arm" "$c" "$block" 0 0
      if [ "$LAST_RC" != 0 ]; then : > "$D/prime_failed_${arm}_${block}_${c}"; return 0; fi
      for r in $(seq 1 "$REPS"); do rep "$arm" "$c" "$block" "$r" $([ "$c" = E ] && echo 1 || echo 0); done ;;
  esac
}
orders=("U W E" "W E U" "E U W")
for b in $(seq 1 "$BLOCKS"); do
  for arm in arcadedb_e2_server arcadedb_e2 duckdb_e2; do
    for c in ${orders[$(( (b - 1) % 3 ))]}; do
      # the served arm's files are in the image, not reachable for eviction: it runs U and W only (U there is just the first runs of a block)
      [ "$arm" = arcadedb_e2_server ] && [ "$c" = E ] && continue
      cond "$arm" "$c" "$b"
    done
  done
done
# no repetition may leave a work folder behind
if [ -n "$(ls -A "$D/work")" ]; then echo "work folders left behind: $(ls "$D/work")" >&2; FAIL=1; fi
rmdir "$D/work" 2>/dev/null || true
uv run --no-project --quiet python -I -B "$HERE/score.py" "$D" | tee "$D/score.txt"
exit $(( FAIL ? 3 : 0 ))
