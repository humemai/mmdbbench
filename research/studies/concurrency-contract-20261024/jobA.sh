#!/usr/bin/env bash
# jobA.sh BUILD: the long probes (p2, p3, p1 with 1/4/16 readers, 10 minutes each) in the build's uv project
R=$(dirname "$(readlink -f "$0")"); E=$HOME/build-scratch/concurrency-20261024; B=$1
exec bash "$R/run_build.sh" "$B" "$E/env-$B" "$R/results/$B" p2_overlap:p2_overlap.py p3_asyncio:p3_asyncio.py p1_threads_r1:p1_threads.py:N_READERS=1,DURATION=600 p1_threads_r4:p1_threads.py:N_READERS=4,DURATION=600 p1_threads_r16:p1_threads.py:N_READERS=16,DURATION=600
