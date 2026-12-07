#!/usr/bin/env bash
# REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. step1.sh: STEP 1, UNTIMED (no speed claim): the Python GC time inside a 1,000,000-row insert_many (slices of 100,000), arm A (default) and arm B (gc.disable() around the call),
# two runs each, both wheels, cores 14,15. Launch: cd bench && NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/python-gc-ingest-ab-laptop-20261025/step1.sh
H=$(cd "$(dirname "$0")" && pwd); export WORK=${WORK:-$HOME/build-scratch/python-gc-ingest-ab/work-step1} CPUS=${CPUS:-14,15} DOCS_N=1000000 SLICE=100000
for kind in jvm native; do for arm in A B A B; do echo "== $kind $arm $(date +%T)"; "$H/run_one.sh" "$kind" "$arm"; done; done
