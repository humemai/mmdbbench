# sourced by run_one.sh / run_ab.sh / mkcache.sh. REMOVE WHEN: the jvm-aot-ab study (README in this folder) is finished and its figure is in the report.
WHEEL=$HOME/build-scratch/wheel-main-2817fd1c3f/arcadedb_embedded-26.11.1.dev0-cp314-cp314-manylinux_2_34_x86_64.whl   # merged-main wheel, Corretto 25.0.4.1 jlink JRE (the A arm of the untimed repros/jvm-aot-cache-20261022)
PYV=3.14
CACHE_DIR=$HOME/build-scratch/aot-ab                 # user cache dir: the cache records absolute jar paths and jar mtime+size, so it is created here, from the installed wheel, never shipped
