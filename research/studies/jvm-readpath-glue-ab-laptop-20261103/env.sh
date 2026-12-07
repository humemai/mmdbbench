# sourced by run_one.sh / run_ab.sh / py.sh / prep.sh / dry.sh. REMOVE WHEN: the jvm-readpath-glue-ab-laptop-20261103 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 214 and folded into DECISIONS.
# Two CI wheels of ONE toolchain (the test-jvm.yml workflow_dispatch on ArcadeData/arcadedb-python, same arcadedb image tag), nothing rebuilt locally:
#   A (and Z, the A/A control) = the wheel of main 413f54ffe1 (run 41647422811), B = the wheel of PR 214 head bfe397b0c2 (branch perf/jvm-read-crossings, run 41647390268).
# The wheel is py3-none-<platform>: prep.sh unzips each into its own tree (x/armA, x/armB) and the runs put the tree on PYTHONPATH, so uv never sees two wheels of one name and version (it would reuse one for the other).
# The wheel files go to $BASE/dl/a and $BASE/dl/b (README, section Wheels); SHA_WHEEL_A, SHA_WHEEL_B, JARS_SHA, TREE_SHA_A, TREE_SHA_B come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
BASE=$HOME/build-scratch/jvm-readpath-glue-ab-laptop-20261103
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
WHEEL_B=$(ls "$BASE"/dl/b/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
MAIN_SHA=413f54ffe1fda275927e3d5988e46dd7141e7049                # main at the time of the A run: prep.sh checks tree A's three changed files against it
PR_HEAD=bfe397b0c2fee9560f97f0cbec685250ad659369                 # PR 214 head
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.0; JP=1.7.1                                  # numpy and JPype1 pinned, uv --offline (as ../jvm-flags-ab-laptop-20261025)
WORK0=${RP_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                                    # database directories, removed by every run
ARMS_ALL="A B Z"
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: the bridge jar has DbCalls.lookupFirstKey), printed on every RESULT row
export RP_ND=${RP_ND:-200000} RP_NLOOK=${RP_NLOOK:-100000} RP_NFIRST=${RP_NFIRST:-100000} RP_NONE=${RP_NONE:-50000} RP_NCOUNT=${RP_NCOUNT:-20000} RP_COUNTK=${RP_COUNTK:-20} RP_NDOC=${RP_NDOC:-30000} RP_NTX=${RP_NTX:-20000} RP_MIX_S=${RP_MIX_S:-30} RP_NV=${RP_NV:-20000} RP_NE=${RP_NE:-40000}   # bench.py sizes (dry.sh sets small ones)
# sha256 of the three changed Python files at main 413f54ffe1 (tree A) and at PR 214 head bfe397b0c2 (tree B): `git show <sha>:src/arcadedb/<f>.py | sha256sum` in the ArcadeData/arcadedb-python clone, 2026-11-03
PYSHA_A_core=0bef2a4dde46f572eab843f0f9c630fe8ae3c486cf0138586437a0fa5565fcef;    PYSHA_B_core=6865cf2f5861b0ffb06f2a579208aeca2101de93573e0026ced8e02b228b36ec
PYSHA_A_results=d6d130f44f2d74ae30a9078221f5b62dcaef30777841cdcb32583ce3edf07bb3; PYSHA_B_results=a090ffc83b2c6982a2f1350578e67603a235c8223abc358e8c1d21a6475e9a02
PYSHA_A_graph=9c4e2ad28d092a803b5a8015e72f72a92d9a842fd4993a9ab7f41d8a9644eff9;   PYSHA_B_graph=a80217a024ca361038de7b3bec63aab8e792be129624609b93e12c0099a83166
