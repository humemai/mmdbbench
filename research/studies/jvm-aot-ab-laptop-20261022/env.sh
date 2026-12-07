# sourced by run_one.sh / run_ab.sh / mkcache.sh. REMOVE WHEN: the jvm-aot-ab-laptop study (README in this folder) is finished and its figure is in the report.
WHEEL=$HOME/build-scratch/wheel-main-2817fd1c3f/arcadedb_embedded-26.11.1.dev0-cp314-cp314-manylinux_2_34_x86_64.whl   # merged-main wheel, Corretto 25.0.4.1 jlink JRE (as ../jvm-aot-ab-20261022)
PYV=3.14
CACHE_DIR=${CACHE_DIR:-$HOME/build-scratch/aot-ab-laptop}          # the cache records absolute jar paths and jar mtime+size: created here, from the installed wheel, ONCE per study (READY marker), never shipped
export BENCH_WORK=$HOME/build-scratch/aot-ab-laptop-work
JP=1.7.1                                             # JPype1 pinned (the wheel asks >= 1.5.0); resolved online once on 2026-10-22, uv --offline afterwards
