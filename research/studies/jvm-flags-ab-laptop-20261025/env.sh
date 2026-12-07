# sourced by run_one.sh / run_ab.sh / py.sh / smoke.sh. REMOVE WHEN: the jvm-flags-ab-laptop study (README in this folder) is finished and its verdicts are in DECISIONS / the bindings docs.
# One wheel, four configurations of the SAME JVM, chosen only through ARCADEDB_JVM_ARGS (jvm.py merges them before its own defaults; a flag already present is not added again).
# The wheel's own defaults (jvm.py, read 2026-10-25): -XX:+UseCompactObjectHeaders (added unconditionally, JDK 25 product flag) and -XX:MaxRAMPercentage=50 when no heap flag is given. GC = the JVM's own choice: G1 (2 CPUs seen, 31 GB RAM).
# RE-PINNED 2026-11-06 [repin-pair 2f28a328be-a3a5d12457]: the RELEASED arcadedb-jvm 26.11.1 wheel (PyPI sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; bindings tag 26.11.1 2f28a328be, engine a3a5d12457); copy in $HOME/build-scratch/jvmflags-ab-laptop-pair-release-26.11.1/wheel. Arms A B Z only (arm C ParallelGC and D ZGC dropped, README amendment).
WHEEL=$HOME/build-scratch/jvmflags-ab-laptop-pair-release-26.11.1/wheel/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
WANT_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
PYV=3.12; NP=2.5.0; JP=1.7.1                                  # numpy and JPype1 pinned, uv --offline (as ../openj9-ab-laptop-20261024)
WORK0=${JF_WORK0:-$HOME/build-scratch/jvmflags-ab-laptop-work}
export BENCH_WORK=$WORK0/db                                    # database directories, removed by every run
ARMS_ALL="A B Z"                                             # D (ZGC) is a smoke/dry-run arm only: ARMS_RUN="A B C Z D"
arm_args() { case $1 in A|Z) echo "";; B) echo "-XX:-UseCompactObjectHeaders";; C) echo "-XX:+UseParallelGC";; D) echo "-XX:+UseZGC";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "g1+coh";; B) echo "g1";; C) echo "parallel+coh";; D) echo "zgc+coh";; *) return 1;; esac; }   # read INSIDE the process (HotSpotDiagnosticMXBean), printed on every RESULT row
export MIX_ND=${MIX_ND:-2000000} MIX_NVEC=${MIX_NVEC:-50000} MIX_NV=${MIX_NV:-500000} MIX_NE=${MIX_NE:-1500000}   # mix.py sizes: docs, 128-d vectors, graph vertices, graph edges
