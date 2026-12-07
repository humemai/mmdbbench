# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / py.sh / prep.sh / pin.sh / dry.sh. REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 221 (issue 220) and folded into DECISIONS.
# ONE library: the JVM wheel's engine jars and bridge jar are identical in both arms (the PR changes one Python file). Arm A (and Z, the A/A control) = the unzipped main CI JVM wheel of 413f54ffe1 (tree $TREE_A);
# arm B = a copy of tree A with ONLY src/arcadedb/type_conversion.py of the PR head overlaid (tree $TREE_B). Pattern of ../find-nearest-native-ab-laptop-20261103 (one library, overlay) and ../jvm-readpath-glue-ab-laptop-20261103 (JVM wheel
# trees on PYTHONPATH, uv run --no-project --offline with numpy and JPype1 pinned, rounds with all arms in one hold of the shared timed lock).
BASE=$HOME/build-scratch/jvm-create-vertices-jarray-ab-laptop-20261104
WHEEL_SRC=$HOME/build-scratch/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # the file the paper-ingest probe ran on; pin.sh copies it to $BASE/dl/a and pins its sha256
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
MAIN_SHA=413f54ffe1fda275927e3d5988e46dd7141e7049     # the commit the wheel was built from (see README "Wheel identity")
PR_BASE=1b315c1318157a321f1f17a2c9c9475657e8418e     # origin/main when the PR branch was cut; its src/arcadedb/type_conversion.py equals the one of $MAIN_SHA (pin.sh checks)
PR_HEAD=15a11effaa99de720556b0ffe1d5ddbd88b81b23     # PR 221 head (branch perf/jvm-create-vertices-jarray)
PRREPO=$HOME/repos/humemai/arcadedb-python           # read-only git object source (git show); the working tree is never touched
OVERLAY_FILE=type_conversion.py                       # the ONLY file arm B differs in (src/arcadedb/$OVERLAY_FILE of PR_HEAD)
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # SHA_WHEEL_A, JARS_SHA, JRE_SHA, TREE_SHA_A, TREE_SHA_B, SHA_MAIN_FILE, SHA_PR_FILE (written ONCE by `PIN=1 bash pin.sh`)
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.4; JP=1.7.1                          # numpy and JPype1 pinned (the paper-ingest probe ran numpy 2.5.4, JPype 1.7.1), uv --offline
WORK0=${BV_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                            # database directories, removed by every run
ARMS_ALL="A B Z"
UNITS_ALL="l3d_sift l3d_deep e2_64"                    # the probe's three create_vertices shapes (bench.py SHAPES)
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: is_vector_candidate accepts a JPype float[]), printed on every RESULT row
export BV_SCALE=${BV_SCALE:-1} BV_REPS=${BV_REPS:-5}   # bench.py: vertices per shape = probe's n x BV_SCALE; timed passes per variant (after one untimed warm-up pass)
