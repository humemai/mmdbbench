#!/usr/bin/env bash
# jobC.sh: free-threaded Python 3.14t, native wheel only (the JVM wheel has no cp314t build: see results/jvm/p6_install_attempt_*.log)
R=$(dirname "$(readlink -f "$0")"); E=$HOME/build-scratch/concurrency-20261024
exec bash "$R/run_build.sh" native "$E/env-native-ft" "$R/results/native-ft" p2_overlap:p2_overlap.py:PYTHON_GIL=0,OPS=500 p3_asyncio:p3_asyncio.py:PYTHON_GIL=0,ITER=10 p1_threads_r4:p1_threads.py:PYTHON_GIL=0,N_READERS=4,DURATION=180 p5_faults:p5_faults.py:PYTHON_GIL=0,KILLS=5,REPS=2
