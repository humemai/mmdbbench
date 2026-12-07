#!/usr/bin/env bash
# Swap in the memory-pressure sampler at a run boundary (coordinator: between
# cells, never mid-cell): wait for the dense_fp32_tiny -> dense_int8_tiny
# boundary, then replace the sampler process. Deadline 30 min.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
deadline=$(( $(date +%s) + 1800 ))
until grep -q 'START dense_int8_tiny pin r1' $N/driver.log; do
  [ $(date +%s) -gt $deadline ] && { echo "restart_sampler: deadline passed" >> $N/side_sampler.out; exit 1; }
  sleep 1
done
old=$(pgrep -f 'python3 -u side_sampler[.]py')
[ -n "$old" ] && kill $old
cd $N && setsid nohup taskset -c 12-15 python3 -u side_sampler.py >> side_sampler.out 2>&1 &
echo "[$(date -Iseconds)] restart_sampler: replaced pid(s) $old with memory-pressure sampler (cores 12-15)" >> $N/side_sampler.out
