# sourced by run_one.sh / run_ab.sh / py.sh / dry.sh. REMOVE WHEN: the jvm-readpath-glue-ab-laptop study (README in this folder) is finished and its verdict is in the PR and DECISIONS.
# Two wheels, everything else equal. A (and Z, the A/A control) = the main CI wheel of 78e97b1cff (JVM wheel, 26.11.1.dev0, cp312), copied to $BASE/wheels/a. B = A with ONLY the bindings of the branch perf/jvm-read-crossings
# (the changed .py files + the bridge jar rebuilt from the branch's Java sources), built by make_arm_b.py into $BASE/wheels/b; the entries of B that differ from A are listed in README.md.
BASE=$HOME/build-scratch/jvm-readpath-ab
WHEEL_A=$BASE/wheels/a/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
WHEEL_B=$BASE/wheels/b/arcadedb_embedded-26.11.1.dev0+readpath-cp312-cp312-manylinux_2_34_x86_64.whl
WANT_SHA_A=88ace8b0953eb4dcaa6eb8f565449ef1798dd9050ef51fb64916f0b3411ae600
WANT_SHA_B=292ffdfd0b772c58ae03928a8ee954373958e7068a4b46b84e1cbcbdd22672bc
PYV=3.12; NP=2.5.0; JP=1.7.1                                  # numpy and JPype1 pinned, uv --offline (as ../jvm-flags-ab-laptop-20261025)
WORK0=${RP_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                                    # database directories, removed by every run
ARMS_ALL="A B Z"
arm_wheel() { case $1 in A|Z) echo "$WHEEL_A";; B) echo "$WHEEL_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: the bridge jar has DbCalls.lookupFirstKey), printed on every RESULT row
export RP_ND=${RP_ND:-200000} RP_NLOOK=${RP_NLOOK:-100000} RP_NFIRST=${RP_NFIRST:-100000} RP_NONE=${RP_NONE:-50000} RP_NDOC=${RP_NDOC:-30000} RP_NTX=${RP_NTX:-20000} RP_MIX_S=${RP_MIX_S:-30} RP_NV=${RP_NV:-20000} RP_NE=${RP_NE:-40000}   # bench.py sizes (dry.sh sets small ones)
