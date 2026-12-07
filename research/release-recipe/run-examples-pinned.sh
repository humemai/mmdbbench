#!/bin/bash
# Everything below runs under taskset -c 4-5 with thread-pool caps; see run-examples.sh for what it runs.
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 RAYON_NUM_THREADS=2 \
  TOKENIZERS_PARALLELISM=false UV_CONCURRENT_DOWNLOADS=2 MAKEFLAGS=-j2 KMP_AFFINITY=disabled OMP_PROC_BIND=false PYTHONUNBUFFERED=1
exec taskset -c 4-5 $BUILD_SCRATCH/release-rehearsal-26101/run-examples.sh
