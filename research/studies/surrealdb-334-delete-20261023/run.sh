#!/usr/bin/env bash
# Alternating-version study of the SurrealDB 3.3.4 l2 OLTP delete leftover (correctness, untimed).
# Fresh container per run; versions alternate 3.2.4, 3.3.4, 3.2.4, ... RUNS each (default 30; base runs >= head runs).
# One RESULT line per run goes to results.txt and stdout. Stops nonzero after 3 consecutive runs without a RESULT line.
# Nothing from docker, uv or the client is filtered: all stderr stays in the output.
# Usage: RUNS=30 bash run.sh      (launch through tools/quiet_build.sh, see README in the PR comment)
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
RUNS=${RUNS:-30}
IMG_324=surrealdb/surrealdb@sha256:6a5002363ff5b000b72a55f985203e951e3175e578002954b0e38f113e48a698   # v3.2.4 (lane pin before #483)
IMG_334=surrealdb/surrealdb@sha256:0d25256bbbe25235beb0ae8d785065fbafade32169956c5b468daebc67de31df   # v3.3.4 amd64 (the #483 pin)
RES=${RES:-$HERE/results.txt}; : > "$RES"
UVRUN=(uv run --no-project --with surrealdb==2.0.0 python -I)
cid=""
cleanup() { [ -n "$cid" ] && docker rm -f -v "$cid" >/dev/null; }
trap cleanup EXIT
echo "study start $(date -Is): $RUNS runs per version, alternating"
"${UVRUN[@]}" -c "import surrealdb; print('surrealdb client import ok')" || { echo "FATAL client env failed"; exit 1; }
miss=0; total_miss=0; n=0
for r in $(seq 1 "$RUNS"); do
  for v in 3.2.4 3.3.4; do
    img=$IMG_324; [ "$v" = 3.3.4 ] && img=$IMG_334
    n=$((n + 1)); name="s334-$$-$n"
    # same server command as runner.py BACKENDS surrealdb_graph_server; only --memory is added to bound the container
    cid=$(docker run -d --rm --name "$name" -p 127.0.0.1::8000 --memory 2g --memory-swap 2g "$img" \
          start --user root --pass root --log info "rocksdb:/tmp/surreal/db?sync=never")
    line=""
    if [ -n "$cid" ]; then
      ok=0
      for _ in $(seq 1 120); do docker logs "$cid" 2>&1 | grep -q "Started web server" && { ok=1; break; }; sleep 0.5; done
      if [ "$ok" = 1 ]; then
        port=$(docker port "$cid" 8000/tcp | head -1 | sed 's/.*://')
        line=$("${UVRUN[@]}" "$HERE/repro.py" "ws://127.0.0.1:$port/rpc" "$v" "$r" | grep '^RESULT ')
      else
        echo "server $v run $r not ready; logs follow" >&2; docker logs "$cid" >&2
      fi
    fi
    docker rm -f -v "$cid" >/dev/null 2>&1; cid=""
    if [ -n "$line" ]; then miss=0; echo "$line" | tee -a "$RES"
    else
      miss=$((miss + 1)); total_miss=$((total_miss + 1)); echo "NO RESULT version=$v run=$r (consecutive misses: $miss)" >&2
      [ "$miss" -ge 3 ] && { echo "STUDY FAILED: 3 consecutive runs without a result line" >&2; exit 1; }
    fi
  done
done
for v in 3.2.4 3.3.4; do
  awk -v v="$v" '$2=="version="v {n++; if ($6!="leftover_persons=0" || $7!="leftover_edges=0") bad++} END {printf "SUMMARY version=%s runs=%d runs_with_leftovers=%d\n", v, n, bad+0}' "$RES"
done
echo "STUDY DONE $(date -Is): $((RUNS * 2)) runs, $total_miss without a result line; results in $RES"
