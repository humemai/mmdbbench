#!/bin/bash
# REMOVE WHEN: the replies to surrealdb#7542, #7543 and #7544 are posted (or dropped).
# Runs the three issue scripts on one SurrealDB image tag per server, pinned to cores 4,5,8,9, nice 10.
# Usage: run.sh v3.3.4 v3.3.0
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$D/out"
CORES=4,5,8,9
run() { # tag test storage cmd...
  local tag=$1 test=$2 store=$3; shift 3
  local name="surreal-hnsw334-${tag//./}-$test"
  docker rm -f -v "$name" >/dev/null 2>&1
  docker run -d --name "$name" -p 127.0.0.1:8000:8000 --cpus 4 --cpuset-cpus $CORES \
    surrealdb/surrealdb:$tag start --user root --pass root $store >/dev/null
  sleep 3
  pid=$(docker inspect -f '{{.State.Pid}}' "$name")
  for t in /proc/$pid/task/*; do renice -n 10 -p "${t##*/}" >/dev/null 2>&1; done
  for i in $(seq 30); do curl -sf http://127.0.0.1:8000/health >/dev/null && break; sleep 1; done
  docker exec "$name" /surreal version 2>/dev/null || docker run --rm surrealdb/surrealdb:$tag version
  nice -n 10 taskset -c $CORES uv run --no-project python "$@"
  docker rm -f -v "$name" >/dev/null
}
for tag in "$@"; do
  { run $tag 7542 rocksdb:/tmp/db "$D/concurrent_trace.py" 50000 64 40
  } > "$D/out/$tag-7542.log" 2>&1
  for mode in before concurrent; do
    { run $tag 7543-$mode rocksdb:/tmp/db "$D/repro.py" $mode
    } > "$D/out/$tag-7543-$mode.log" 2>&1
  done
  for rep in 1 2 3 4; do
    { run $tag 7544-$rep memory "$D/f11_repro.py" --secs 60 --arms knn-reader
    } > "$D/out/$tag-7544-$rep.log" 2>&1
  done
done
echo done > "$D/out/DONE"
