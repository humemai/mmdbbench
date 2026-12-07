# shellcheck shell=bash disable=SC2034
# sourced by run_one.sh / run_ab.sh / py.sh / prep.sh / pin.sh / dry.sh, and by the step-0 probe ../jvm-crossings-concurrency-probe-20261104/run.sh. REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 214 (or the study is dropped by its probe).
# The SAME two CI wheels as ../jvm-readpath-glue-ab-laptop-20261103 (TA-3), reused BY PATH and by sha256, nothing downloaded or rebuilt: A (and Z, the A/A control) = the wheel of main 413f54ffe1 (workflow_dispatch run 41647422811), B = the wheel of PR 214 head bfe397b0c2 (branch perf/jvm-read-crossings, run 41647390268).
# This study unzips them into ITS OWN trees ($BASE/x/armA, $BASE/x/armB): TA-3's trees are never touched (its prep.sh may rebuild them while ab3 runs). Every hash below is TA-3's pin (its pinned.env, written 2026-11-03); prep.sh checks that unzipping reproduces TA-3's tree hashes, so "same trees" is proved, not assumed.
BASE=$HOME/build-scratch/jvm-crossings-concurrency-ab-laptop-20261104
TA3=$HOME/build-scratch/jvm-readpath-glue-ab-laptop-20261103
WHEEL_A=$(ls "$TA3"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
WHEEL_B=$(ls "$TA3"/dl/b/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
MAIN_SHA=413f54ffe1fda275927e3d5988e46dd7141e7049                # main at the time of the A run
PR_HEAD=bfe397b0c2fee9560f97f0cbec685250ad659369                 # PR 214 head (open, draft; unchanged at 2026-11-04 08:50 KST: gh pr view 214 headRefOid)
PR_REPO=ArcadeData/arcadedb-python; PR_NUM=214
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # SHA_WHEEL_A SHA_WHEEL_B JARS_SHA JRE_SHA TREE_SHA_A TREE_SHA_B: a COPY of ../jvm-readpath-glue-ab-laptop-20261103/pinned.env (pin.sh checks they are equal)
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.0; JP=1.7.1                                      # as TA-3: numpy and JPype1 pinned, uv --offline
WORK0=${CX_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                                        # database directories, removed by every run
ARMS_ALL="A B Z"
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: the bridge jar has DbCalls.lookupFirstKey or not), printed on every RESULT row
# sha256 of the three changed Python files at main 413f54ffe1 (tree A) and at PR 214 head bfe397b0c2 (tree B): TA-3's env.sh, from `git show <sha>:src/arcadedb/<f>.py | sha256sum`
PYSHA_A_core=0bef2a4dde46f572eab843f0f9c630fe8ae3c486cf0138586437a0fa5565fcef;    PYSHA_B_core=6865cf2f5861b0ffb06f2a579208aeca2101de93573e0026ced8e02b228b36ec
PYSHA_A_results=d6d130f44f2d74ae30a9078221f5b62dcaef30777841cdcb32583ce3edf07bb3; PYSHA_B_results=a090ffc83b2c6982a2f1350578e67603a235c8223abc358e8c1d21a6475e9a02
PYSHA_A_graph=9c4e2ad28d092a803b5a8015e72f72a92d9a842fd4993a9ab7f41d8a9644eff9;   PYSHA_B_graph=a80217a024ca361038de7b3bec63aab8e792be129624609b93e12c0099a83166
# bench.py: the units of one process (CX_UNITS, in this order), window and warm-up seconds, graph size, count range. UNIT = <mix>_t<T>: mix cut|d1, T = Python threads in the window (README, Workload)
export CX_UNITS=${CX_UNITS:-"cut_t1 cut_t2 d1_t2"} CX_S=${CX_S:-20} CX_WARM_S=${CX_WARM_S:-5} CX_NV=${CX_NV:-20000} CX_NE=${CX_NE:-40000} CX_COUNTK=${CX_COUNTK:-20}
