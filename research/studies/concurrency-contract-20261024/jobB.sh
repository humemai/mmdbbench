#!/usr/bin/env bash
# jobB.sh BUILD: process and fault probes (p4 processes, p5 faults: 20 kill -9, 5 each of SIGTERM/SIGINT variants)
R=$(dirname "$(readlink -f "$0")"); E=$HOME/build-scratch/concurrency-20261024; B=$1
exec bash "$R/run_build.sh" "$B" "$E/env-$B" "$R/results/$B" p4_procs:p4_procs.py p5_faults:p5_faults.py:KILLS=20,REPS=5
