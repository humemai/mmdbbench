#!/usr/bin/env bash
# Bisect study for the SurrealDB 3.3.4 l2 OLTP delete leftover: ONE configuration, N runs, fresh server container per run.
# One RESULT line per run -> $RES and stdout. Stops nonzero after 3 consecutive runs without a RESULT line.
# Nothing from docker, uv or the client is filtered: all stderr stays in the output. Correctness only (untimed).
# Configuration, all by environment (defaults = the plain reproducer of run.sh):
#   VERSION=3.3.4|3.2.4   RUNS=12
#   MEM=2g|4g             server --memory and --memory-swap (the lane: 4g; also --shm-size, as runner.py sets it)
#   CPUSET=               server and client --cpuset-cpus (the lane: 8-11, 4 cores); empty = no pinning. Never 6,7.
#   NET=0|1               1: user-defined docker network, client reaches the server by container name (the lane's topology)
#   CLIENT=host|container container: client runs in dbbench:client (python 3.12, surrealdb 2.0.0, websockets 17.2) as the lane does; needs NET=1
#   READS=0|1|MODE        repro.py --oltp-reads (1 = all: the lane's read phase before the writes, about 5 min); MODE = warmup|warmup-point|warmup-hop1|warmup-hop2|warmup-hop3f|timed|timed-nohop3f|hop3f|visited|sleep
#   SCANS=0|1             repro.py --scans
#   TAG=name              copied into the RESULT line
# "ALL ON" = MEM=4g CPUSET=8-11 NET=1 CLIENT=container READS=1 SCANS=1.
# The lane's server command is already the one used here (runner.py BACKENDS surrealdb_graph_server).
# Launch: NEED_GB=7 setsid nohup bash .../tools/quiet_build.sh bash bisect.sh > OUT 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
VERSION=${VERSION:-3.3.4}; RUNS=${RUNS:-12}; MEM=${MEM:-2g}; CPUSET=${CPUSET:-}; NET=${NET:-0}; CLIENT=${CLIENT:-host}
READS=${READS:-0}; SCANS=${SCANS:-0}; TAG=${TAG:-custom}
IMG_324=surrealdb/surrealdb@sha256:6a5002363ff5b000b72a55f985203e951e3175e578002954b0e38f113e48a698   # v3.2.4
IMG_334=surrealdb/surrealdb@sha256:0d25256bbbe25235beb0ae8d785065fbafade32169956c5b468daebc67de31df   # v3.3.4 amd64 (the #483 pin)
case "$VERSION" in 3.2.4) img=$IMG_324;; 3.3.4) img=$IMG_334;; *) echo "FATAL VERSION must be 3.2.4 or 3.3.4"; exit 1;; esac
if [ -n "$CPUSET" ]; then python3 -c 'import sys; c=set()
for p in sys.argv[1].split(","):
    a,_,b=p.partition("-"); c.update(range(int(a), int(b or a)+1))
sys.exit(1 if c & {6, 7} else 0)' "$CPUSET" || { echo "FATAL CPUSET must not include cores 6,7"; exit 1; }; fi
[ "$CLIENT" = container ] && [ "$NET" != 1 ] && { echo "FATAL CLIENT=container needs NET=1"; exit 1; }
RES=${RES:-$HERE/bisect-$TAG.txt}; : > "$RES"
LOGS=${LOGS:-$BUILD_SCRATCH/bisect-334-logs}; mkdir -p "$LOGS"
NETNAME=bisect334-$$
srv_args=(--memory "$MEM" --memory-swap "$MEM" --shm-size "$MEM"); cli_args=(--memory 1g --memory-swap 1g)
[ -n "$CPUSET" ] && { srv_args+=(--cpuset-cpus "$CPUSET"); cli_args+=(--cpuset-cpus "$CPUSET"); }
rargs=(); [ "$READS" = 1 ] && rargs+=(--oltp-reads all); case "$READS" in 0|1) ;; *) rargs+=(--oltp-reads "$READS");; esac; [ "$SCANS" = 1 ] && rargs+=(--scans); rargs+=(--tag "$TAG")
UVRUN=(uv run --no-project --with surrealdb==2.0.0 python -I)
cid=""; netmade=0
cleanup() { [ -n "$cid" ] && docker rm -f -v "$cid" >/dev/null; [ "$netmade" = 1 ] && docker network rm "$NETNAME" >/dev/null; }
trap cleanup EXIT
echo "bisect start $(date -Is): tag=$TAG version=$VERSION runs=$RUNS mem=$MEM cpuset=${CPUSET:-none} net=$NET client=$CLIENT reads=$READS scans=$SCANS"
if [ "$NET" = 1 ]; then docker network create "$NETNAME" >/dev/null || { echo "FATAL network create failed"; exit 1; }; netmade=1; fi
if [ "$CLIENT" = host ]; then "${UVRUN[@]}" -c "import surrealdb; print('surrealdb client import ok')" || { echo "FATAL client env failed"; exit 1; }; fi
miss=0; total_miss=0; bad=0
for r in $(seq 1 "$RUNS"); do
  name="b334-$$-$r"
  if [ "$NET" = 1 ]; then net_args=(--network "$NETNAME"); else net_args=(-p 127.0.0.1::8000); fi
  cid=$(docker run -d --rm --name "$name" "${net_args[@]}" "${srv_args[@]}" "$img" \
        start --user root --pass root --log info "rocksdb:/tmp/surreal/db?sync=never")
  line=""
  if [ -n "$cid" ]; then
    ok=0
    for _ in $(seq 1 120); do docker logs "$cid" 2>&1 | grep -q "Started web server" && { ok=1; break; }; sleep 0.5; done
    if [ "$ok" = 1 ]; then
      if [ "$CLIENT" = container ]; then
        line=$(docker run --rm --network "$NETNAME" "${cli_args[@]}" -v "$HERE:/work:ro" -w /work dbbench:client \
               python -B -I repro.py "ws://$name:8000/rpc" "$VERSION" "$r" "${rargs[@]}" | grep '^RESULT ')
      else
        port=$(docker port "$cid" 8000/tcp | head -1 | sed 's/.*://')
        line=$("${UVRUN[@]}" "$HERE/repro.py" "ws://127.0.0.1:$port/rpc" "$VERSION" "$r" "${rargs[@]}" | grep '^RESULT ')
      fi
    else
      echo "server $VERSION run $r not ready; logs follow" >&2; docker logs "$cid" >&2
    fi
  fi
  if [ -n "$line" ] && ! echo "$line" | grep -q 'leftover_persons=0 leftover_edges=0'; then
    docker logs "$cid" > "$LOGS/$TAG-$VERSION-run$r.serverlog" 2>&1; bad=$((bad + 1))
  fi
  docker rm -f -v "$cid" >/dev/null 2>&1; cid=""
  if [ -n "$line" ]; then miss=0; echo "$line" | tee -a "$RES"
  else
    miss=$((miss + 1)); total_miss=$((total_miss + 1)); echo "NO RESULT tag=$TAG version=$VERSION run=$r (consecutive misses: $miss)" >&2
    [ "$miss" -ge 3 ] && { echo "STUDY FAILED: 3 consecutive runs without a result line" >&2; exit 1; }
  fi
done
echo "SUMMARY tag=$TAG version=$VERSION runs=$((RUNS - total_miss)) runs_with_leftovers=$bad no_result=$total_miss"
echo "BISECT DONE $(date -Is)"
