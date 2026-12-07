#!/usr/bin/env bash
# REMOVE WHEN: the agent-memory-20261028 study is reported or dropped. prep.sh [N0LIST [TMAX [QS]]]: UNTIMED. am.py data (insert stream, query set, plan, truth pieces) and am.py build for every database variant of every unit n<N0>
# (variants_of in env.sh) into $PREP. Never on the timed cores 6,7 (refused); cores PREP_CPUS (default 4,5). Refuses when $PREP/prep.txt exists. Online on purpose (UVFLAGS="" below): the first run fills the uv cache with the wheel file's dependencies (JPype1, numpy) that the timed runs use offline. Re-pinned 2026-10-29: prep data must be built by THIS engine (#10904 changed the float format).
# Defaults: N0LIST 10000,100000  TMAX 40000  QS 500. Writes $PREP/prep.txt, db.pins, data.sha256. Smoke: smoke.sh calls it with its own BASE and 2000 2000 50.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; N0S=${1:-10000,100000}; TMAX=${2:-40000}; QS=${3:-500}; PC=${PREP_CPUS:-4,5}
case $PC in 6,7|6|7) echo "prep.sh: never on the timed cores 6,7" >&2; exit 4;; esac
[ -f "$DATA768/base.npy" ] && [ -f "$DATA768/q.npy" ] && [ -f "$DATA1536M/base.npy" ] || { echo "prep.sh: data missing ($DATA768, $DATA1536M)" >&2; exit 1; }
[ -s "$PREP/prep.txt" ] && { echo "prep.sh: $PREP is already prepared (prep.txt exists): not rebuilding" >&2; exit 1; }
mkdir -p "$PREP/data" "$PREP/db" || exit 1
UVFLAGS="" ; UVRUN=(uv run --no-project --python "$PY" --with "$WHEELFILE" --with numpy python -I)
taskset -c "$PC" "${UVRUN[@]}" "$H/am.py" data "$PREP/data" "$N0S" "$TMAX" "$QS" 2>&1 | grep -a -E '^(INFO|DATA|CHECK|Traceback|[A-Za-z.]*(Error|Exception))|^\s+File|^\s+at ' | cut -c1-600
[ "${PIPESTATUS[0]}" = 0 ] && [ -s "$PREP/data/data.json" ] || { echo "prep.sh: data step failed" >&2; exit 1; }
for n0 in ${N0S//,/ }; do
  for v in $(variants_of "n$n0"); do
    d=$PREP/db/n$n0-$v; mbr=$(mbr_of "$v" "$n0")
    taskset -c "$PC" "${UVRUN[@]}" "$H/am.py" build "$d" "$n0" "$mbr" 2>&1 | grep -a -E '^(INFO|CHECK|Traceback|[A-Za-z.]*(Error|Exception))|^\s+File|^\s+at ' | cut -c1-600
    [ "${PIPESTATUS[0]}" = 0 ] && [ -d "$d" ] || { echo "prep.sh: build $d failed" >&2; exit 1; }
  done
done
( cd "$PREP/db" && find . -type f ! -name '*.lck' -printf '%P %s\n' | LC_ALL=C sort ) > "$PREP/db.pins"
( cd "$PREP/data" && sha256sum *.npy *.npz ) > "$PREP/data.sha256"
printf 'wheel %s python %s n0 %s tmax %s qs %s qpt %s ef %s heap %s\n' "$WHEEL" "$PY" "$N0S" "$TMAX" "$QS" "$AM_QPT" "$AM_EF" "$AM_HEAP" > "$PREP/prep.txt"
echo "PREP DONE $PREP"
