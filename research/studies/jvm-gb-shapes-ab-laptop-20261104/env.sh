# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / py.sh / prep.sh / pin.sh / dry.sh. REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 244 (issue 243) and folded into DECISIONS.
# ONE library: the engine jars and the JRE are the same files in both arms. Arm A (and Z, the A/A control) = the unzipped main CI JVM wheel of 413f54ffe1 (tree $TREE_A); arm B = a copy of tree A with ONLY three files of the PR head replaced:
# src/arcadedb/graph_batch.py, src/arcadedb/type_conversion.py (git show of the pinned head) and arcadedb/jars/arcadedb-python-bridge.jar (taken from the PR branch's own CI wheel, dl/b, a workflow_dispatch run on exactly that head).
# Pattern of ../jvm-create-vertices-jarray-ab-laptop-20261104 (overlay on one wheel tree, trees on PYTHONPATH, uv run --no-project --offline, rounds with all arms in one hold of the shared timed lock).
BASE=$HOME/build-scratch/jvm-gb-shapes-ab-laptop-20261104
WHEEL_SRC=$HOME/build-scratch/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # arm A's wheel (the discovery pin's file); pin.sh copies it to $BASE/dl/a and pins its sha256
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
WHEEL_B=$(ls "$BASE"/dl/b/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)   # the PR branch's CI wheel (BRANCH_RUN below); put there by hand with gh run download, then PIN=1 bash prep.sh pins its sha256
MAIN_SHA=413f54ffe1fda275927e3d5988e46dd7141e7049     # the commit arm A's wheel was built from (proved by content, see README "Identity")
PR_BASE=1b315c1318157a321f1f17a2c9c9475657e8418e     # origin/main when the PR branch was cut; src/arcadedb and src/java equal those of $MAIN_SHA (pin.sh checks)
PR_HEAD=690d0143c0fb375a8ec602dd02cc97c71b4794aa     # PR 244 head (branch perf/jvm-gb-tagged-shapes); the CI wheel of arm B must come from a run on exactly this commit
BRANCH_RUN=41741256851                                # workflow_dispatch run of test-jvm.yml on the branch at PR_HEAD (its wheel is dl/b)
PRREPO=$HOME/build-scratch/wt-gb-shapes              # read-only git object source (git show); a worktree of the arcadedb-python clone, never touched here
OVERLAY_FILES="arcadedb/graph_batch.py arcadedb/type_conversion.py arcadedb/jars/arcadedb-python-bridge.jar"   # the ONLY files arm B differs in
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # SHA_WHEEL_A, SHA_WHEEL_B, JARS_SHA (engine jars, bridge excluded), JRE_SHA, SHA_BRIDGE_A, SHA_BRIDGE_B, TREE_SHA_A, TREE_SHA_B (written ONCE by `PIN=1 bash prep.sh`)
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.4; JP=1.7.1                          # numpy and JPype1 pinned (as the paper-ingest probe), uv --offline
WORK0=${BV_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                            # database directories, removed by every run
ARMS_ALL="A B Z"
UNITS_ALL="list_floats list_strings dict datetime scalar"   # bench.py SHAPES: four gating shapes and the scalar control
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: type_conversion has json_bulk_tagged_ok), printed on every RESULT row
export BV_SCALE=${BV_SCALE:-1} BV_REPS=${BV_REPS:-5}   # bench.py: rows per unit = its n x BV_SCALE; timed passes per unit (after one untimed warm-up pass)
