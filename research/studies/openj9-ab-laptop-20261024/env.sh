# sourced by run_one.sh / run_ab.sh / mkcache.sh / py.sh / prep.sh. REMOVE WHEN: the openj9-ab-laptop study (README in this folder) is finished and its ratios are in the report.
# A = published 26.10.2 JVM wheel (Temurin 25 jlink JRE, HotSpot). B = the same wheel with jre/ replaced by a jlink of IBM Semeru open 25.0.4.15 (OpenJ9 0.61.0) + a warmed shared class cache
# (../openj9-wheel-20261024/make_semeru_wheel.sh). Same jars, same Python bindings, same engine 26.10.2; only the JRE and its options differ. Ratio B/A above 1 = OpenJ9 is worse (all figures are lower-is-better).
BASE=$HOME/build-scratch/openj9-ab
WHEEL_A=$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl   # sha256 b6d8a3ab...
WHEEL_B=$BASE/wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl                                                                      # sha256 7ba34836... (copy of ~/build-scratch/openj9/wheels/, so a rebuild there cannot change the study)
TREE=$BASE/x                                  # $TREE/A, $TREE/B: the unzipped wheels, put on PYTHONPATH (both wheels are 26.10.2 and uv caches installs by name+version; the SCC also records absolute jar paths and jar mtimes, so the paths must be fixed)
TREE_SHA_A=04f40679df2f89d01c0e045a5f4db9bdde418fcc8d428b47fcef8427e14a8628   # find . -type f (no .pyc) | sort | xargs sha256sum | sha256sum
TREE_SHA_B=334f263011efa56b02463846cc56459ed788f5f03cc08d1f7fe0006ef12032ca
PYV=3.12; NP=2.5.0; JP=1.7.1                  # JPype1 and numpy pinned, uv --offline
SEMERU_JDK=$HOME/build-scratch/openj9/jdk/jdk-25.0.4.15   # only for printStats of the cache (the arms run the JRE inside the wheel tree)
SCC_DIR=${SCC_DIR:-$BASE/scc}                 # OpenJ9 shared class cache directory: created ONCE before round 0 (marker $SCC_DIR/READY), the same directory for every B run, never rebuilt once a round exists
SCC_WARM_ARGS="-Xshareclasses:cacheDir=$SCC_DIR,name=arcadedb -Xscmx200m"   # untimed warm-up: writable, 200 MB
SCC_RUN_ARGS="-Xshareclasses:cacheDir=$SCC_DIR,name=arcadedb,readonly"      # timed runs: the cache is read-only, so every B run sees the same cache contents (a shipped cache sits in a read-only wheel directory)
WORKLOADS="cold oltp sql graph vec"
export BENCH_WORK=$BASE/work
