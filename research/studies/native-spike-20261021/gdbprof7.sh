#!/usr/bin/env bash
# phase 7 poor-man's profiler for the image's graph build: usage gdbprof7.sh PIDFILE OUTFILE SAMPLES DELAY_S. Needs vc7.py with VC_PTRACE=1 (PR_SET_PTRACER ANY).
# One gdb attach per sample (the target stops for the attach, so this is for WHERE the time goes, never for timings). Run on cores 14-15.
pidfile=$1 out=$2 n=$3 delay=$4
while [ ! -s "$pidfile" ]; do sleep 1; done
pid=$(cat "$pidfile"); sleep "$delay"; : > "$out"
for i in $(seq 1 "$n"); do
  kill -0 "$pid" 2>/dev/null || break
  taskset -c 14,15 gdb -batch -nx -ex "set pagination off" -ex "attach $pid" -ex "thread apply all bt 10" -ex "detach" >> "$out" 2>/dev/null
  echo "=== SAMPLE_END $i" >> "$out"
  sleep 1
done
