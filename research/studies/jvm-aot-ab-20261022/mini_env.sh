# REMOVE WHEN: the jvm-aot-ab study (README in this folder) is finished and its figure is in the report. Sourced by mini_driver.sh, mini_run_one.sh, mini_mkcache.sh, mini_py.sh ON MINI (folder ~/ab-2610/repros/jvm-aot-ab-20261022).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STUDY=jvm-aot-ab-20261022; TAG=jvm-aot; LANE=3; RUN_ONE=$H/mini_run_one.sh        # lane 3 = E cores 12,13: its ratios are hints for P-core claims (README)
. "$H/lane_lib.sh"
WHEEL=$H/wheels/arcadedb_embedded-26.11.1.dev0-cp314-cp314-manylinux_2_34_x86_64.whl   # merged-main wheel (Corretto 25.0.4.1 jlink JRE), same file as ~/build-scratch/wheel-main-2817fd1c3f on the laptop
PYV=3.14
CACHE_DIR=$AB/scratch/aot-ab                          # created on mini by mini_mkcache.sh: a JEP 483 cache needs the same JDK, OS, arch and jar paths/mtimes, so it is never shipped
export BENCH_WORK=$AB/scratch/aot-ab-work
