# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / py.sh / prep.sh / pin.sh / fetch.sh / dry.sh. REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 233 (issue 227) and folded into DECISIONS.
# WHEEL vs WHEEL (the PR ships a Java helper, ReaderCalls, in the bridge jar, so an overlay of one Python file cannot carry it). Arm A (and Z, the A/A control) = the unzipped main CI JVM wheel built from MAIN_SHA (tree $TREE_A, workflow_dispatch run $RUN_A);
# arm B = the unzipped CI JVM wheel of the PR head PR_HEAD (tree $TREE_B, workflow_dispatch run $RUN_B). Both runs were dispatched within a minute of each other on the same arcadedata/arcadedb:latest image, so the engine jars must be byte-identical
# (prep.sh proves it: every jar but the bridge jar, and the JRE's lib/modules). Pattern of ../jvm-create-vertices-jarray-ab-laptop-20261104 (trees on PYTHONPATH, uv run --no-project --offline with numpy and JPype1 pinned, rounds with all arms in one hold of the shared timed lock).
BASE=$HOME/build-scratch/jvm-reader-crossings-ab-laptop-20261104
REPO_GH=ArcadeData/arcadedb-python
RUN_A=41716288781                                    # workflow_dispatch of test-jvm.yml on main (headSha MAIN_SHA); artifact wheel-linux-amd64 (fetch.sh downloads it to $BASE/dl/a once)
RUN_B=41716185993                                    # workflow_dispatch of test-jvm.yml on branch perf/jvm-reader-crossings (headSha PR_HEAD); artifact wheel-linux-amd64 ($BASE/dl/b)
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
WHEEL_B=$(ls "$BASE"/dl/b/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
MAIN_SHA=1b315c1318157a321f1f17a2c9c9475657e8418e     # origin/main when the wheel of run A was built and when the PR branch was cut
PR_HEAD=3403dd276476faa9f13a24194ad94a130dd738b1     # PR 233 head (branch perf/jvm-reader-crossings): the commit of run B
PRREPO=$HOME/repos/humemai/arcadedb-python           # read-only git object source (git show, git diff); its working tree is never touched
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # SHA_WHEEL_A, SHA_WHEEL_B, JARS_SHA, BRIDGE_SHA_A, BRIDGE_SHA_B, JRE_SHA, TREE_SHA_A, TREE_SHA_B (written ONCE by `PIN=1 bash prep.sh`)
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.4; JP=1.7.1                          # numpy and JPype1 pinned (as the other JVM studies of 2026-11-04), uv --offline
WORK0=${BV_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                            # database directories, removed by every run
ARMS_ALL="A B Z"
UNITS_ALL="doc3 doc12 iter100 iter10000"               # bench.py UNITS
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: arcadedb.results has _loads_typed_row = the PR's readers), printed on every RESULT row
export BV_SCALE=${BV_SCALE:-1} BV_REPS=${BV_REPS:-7}   # bench.py: rows per unit x BV_SCALE; timed passes per figure (after one untimed warm-up pass)
export BV_CONTROL=${BV_CONTROL:-json}                # bench.py / run_ab.sh / score.py: json = the control json_list_us (ab, ab-r2), conv = conv_ctl_us (ab-r3, README "ab-r3"); recorded in arms.txt
