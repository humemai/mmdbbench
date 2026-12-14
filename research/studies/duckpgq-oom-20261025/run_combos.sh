#!/usr/bin/env bash
# one probe per (image, query set); same container flags as runner.py's client: cpuset, 8g cap = swap cap, instrument, ldbc sf1 data
S=/tmp/claude-1000/-home-tk-repos-humemai/9ddf08ad-d601-495c-934c-07d3adde9144/scratchpad
for combo in "$@"; do
  img=${combo%%:*}; q=${combo##*:}
  log=$S/probe_${img}_${q}.log
  docker rm -f -v probe-$img-$q >/dev/null 2>&1
  date -Is > $log
  timeout 2700 docker run --rm --name probe-$img-$q --cpuset-cpus 8-15 --memory 8g --memory-swap 8g \
    -e BENCH_INSTRUMENT=2026-11 -e BENCH_DURABILITY=relaxed -e BENCH_GRAPH_SOURCE=ldbc -e BENCH_GRAPH_DATA=/data/ldbc -e QSET=$q \
    -v $S/exp:/work -w /work -v $HOME/bench-data:/data:ro dbbench:$img python -u probe_oom.py >> $log 2>&1
  echo "EXIT $? $(date -Is)" >> $log
done
