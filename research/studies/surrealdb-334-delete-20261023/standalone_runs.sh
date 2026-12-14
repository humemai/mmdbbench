#!/usr/bin/env bash
# Standalone reproducer, alternating versions: per pair one fresh 3.2.4 container, then one fresh 3.3.4 container, each run
# standalone_repro.py (host client, surrealdb==2.0.0 via uv) against the container's published port. PAIRS pairs => PAIRS runs per version
# (base 3.2.4 >= head 3.3.4 always: it runs first in each pair). Env: PAIRS=24, READS=<comma list> (default: standalone_reads.txt, else all four).
# One RESULT line per run -> standalone-runs.txt and stdout. Stops nonzero after 3 consecutive runs without a RESULT line. Nothing is filtered:
# the client's stderr (warm-up lines, tracebacks) goes to the output. Server logs of runs with leftovers: ~/build-scratch/bisect-334-logs/.
# Server command = the one in standalone_repro.py's header. Launch: NEED_GB=7 setsid nohup bash .../tools/quiet_build.sh bash standalone_runs.sh > standalone_runs.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PAIRS=${PAIRS:-24}; RES=${RES:-$HERE/standalone-runs.txt}; : > "$RES"
READS=${READS:-$(cat "$HERE/standalone_reads.txt" 2>/dev/null || echo point,hop1,hop2,hop3f)}
IMG_324=surrealdb/surrealdb@sha256:6a5002363ff5b000b72a55f985203e951e3175e578002954b0e38f113e48a698
IMG_334=surrealdb/surrealdb@sha256:0d25256bbbe25235beb0ae8d785065fbafade32169956c5b468daebc67de31df
LOGS=$BUILD_SCRATCH/bisect-334-logs; mkdir -p "$LOGS"
UVRUN=(uv run --no-project --with surrealdb==2.0.0 python -I)
cid=""; cleanup() { [ -n "$cid" ] && docker rm -f -v "$cid" >/dev/null; }; trap cleanup EXIT
echo "standalone start $(date -Is): pairs=$PAIRS reads=$READS"
"${UVRUN[@]}" -c "import surrealdb; print('surrealdb client import ok')" || { echo "FATAL client env failed"; exit 1; }
miss=0; declare -A bad=([3.2.4]=0 [3.3.4]=0) good=([3.2.4]=0 [3.3.4]=0) nores=([3.2.4]=0 [3.3.4]=0)
for p in $(seq 1 "$PAIRS"); do
  for v in 3.2.4 3.3.4; do
    img=$IMG_334; [ "$v" = 3.2.4 ] && img=$IMG_324
    name="s334-$$-$p-$v"; line=""
    cid=$(docker run -d --rm --name "$name" -p 127.0.0.1::8000 --memory 4g --memory-swap 4g --shm-size 4g --cpuset-cpus 8-11 "$img" \
          start --user root --pass root --log info "rocksdb:/tmp/surreal/db?sync=never")
    if [ -n "$cid" ]; then
      ok=0; for _ in $(seq 1 120); do docker logs "$cid" 2>&1 | grep -q "Started web server" && { ok=1; break; }; sleep 0.5; done
      if [ "$ok" = 1 ]; then
        port=$(docker port "$cid" 8000/tcp | head -1 | sed 's/.*://')
        line=$("${UVRUN[@]}" "$HERE/standalone_repro.py" "ws://127.0.0.1:$port/rpc" "$v" "$p" --reads "$READS" | grep '^RESULT ')
      else echo "server $v pair $p not ready; logs follow" >&2; docker logs "$cid" >&2; fi
    fi
    if [ -n "$line" ] && ! echo "$line" | grep -q 'leftover_persons=0 leftover_edges=0'; then docker logs "$cid" > "$LOGS/standalone-$v-run$p.serverlog" 2>&1; bad[$v]=$((bad[$v] + 1)); fi
    [ -n "$cid" ] && docker rm -f -v "$cid" >/dev/null 2>&1; cid=""
    if [ -n "$line" ]; then miss=0; good[$v]=$((good[$v] + 1)); echo "$line" | tee -a "$RES"
    else
      miss=$((miss + 1)); nores[$v]=$((nores[$v] + 1)); echo "NO RESULT version=$v run=$p (consecutive misses: $miss)" >&2
      [ "$miss" -ge 3 ] && { echo "STUDY FAILED: 3 consecutive runs without a result line" >&2; exit 1; }
    fi
  done
done
for v in 3.2.4 3.3.4; do echo "SUMMARY version=$v reads=$READS runs=${good[$v]} runs_with_leftovers=${bad[$v]} no_result=${nores[$v]}" | tee -a "$RES"; done
echo "STANDALONE-DONE $(date -Is)"
