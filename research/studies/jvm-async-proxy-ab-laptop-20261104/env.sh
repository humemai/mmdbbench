# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / py.sh / prep.sh / pin.sh / dry.sh. REMOVE WHEN: the jvm-async-proxy-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 241 (issue 238) and folded into DECISIONS.
# ONE library: the JVM wheel's engine jars and bridge jar are identical in both arms (the PR changes one Python file). Arm A (and Z, the A/A control) = the unzipped main CI JVM wheel of 413f54ffe1 (tree $TREE_A);
# arm B = a copy of tree A with ONLY src/arcadedb/async_executor.py of the PR head overlaid (tree $TREE_B). Pattern of ../jvm-create-vertices-jarray-ab-laptop-20261104 (one library, overlay; this folder is a copy of it with the workload, the figures and the pins changed).
BASE=$HOME/build-scratch/jvm-async-proxy-ab-laptop-20261104
WHEEL_SRC=$HOME/build-scratch/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # the main CI JVM wheel of the paper-ingest probe; pin.sh copies it to $BASE/dl/a and pins its sha256
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl 2> /dev/null | head -n 1)
MAIN_SHA=413f54ffe1fda275927e3d5988e46dd7141e7049     # the commit the wheel was built from (README "Wheel identity")
PR_BASE=1b315c1318157a321f1f17a2c9c9475657e8418e     # origin/main when the PR branch was cut; src/arcadedb and src/java equal those of $MAIN_SHA (pin.sh checks; the commits between are tests and docs)
PR_HEAD=02ae1f689d7f438588ec05ca2736dbda2c3a34a0     # PR 241 head (branch perf/jvm-async-proxy-cache)
PRREPO=$HOME/repos/humemai/arcadedb-python           # read-only git object source (git show); the working tree is never touched; the worktree ~/build-scratch/wt-async-proxy shares its objects
OVERLAY_FILE=async_executor.py                        # the ONLY file arm B differs in (src/arcadedb/$OVERLAY_FILE of PR_HEAD)
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"   # SHA_WHEEL_A, JARS_SHA, JRE_SHA, TREE_SHA_A, TREE_SHA_B, SHA_MAIN_FILE, SHA_PR_FILE (written ONCE by `PIN=1 bash prep.sh`)
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12; NP=2.5.4; JP=1.7.1                          # numpy and JPype1 pinned (as the paper-ingest probe and the jarray study), uv --offline
WORK0=${AP_WORK0:-$BASE/work}
export BENCH_WORK=$WORK0/db                            # database directories, removed by every run
ARMS_ALL="A B Z"
UNITS_ALL="create_record command"                      # bench.py UNITS: the two callback kinds that carry a result (new-record proxy, result-set proxy)
arm_tree() { case $1 in A|Z) echo "$TREE_A";; B) echo "$TREE_B";; *) return 1;; esac; }
arm_cfg()  { case $1 in A|Z) echo "main";; B) echo "new";; *) return 1;; esac; }   # read INSIDE the process (bench.py: async_executor has the per-process proxy cache `_proxy_class` or not), printed on every RESULT row
export AP_CONTROL=${AP_CONTROL:-nocb} AP_SYNC_N=${AP_SYNC_N:-40000}   # ab-r3 (2026-11-05): the CONTROL variant: nocb (ab, ab-r2; the default, so earlier runs stay reproducible) or sync (a synchronous insert loop outside async_executor.py; AP_SYNC_N records x AP_SCALE)
# ab-r4 (2026-11-05): sync_proc = the same synchronous loop in its OWN process (a third unit `sync`, one fresh process per round and arm); create_record and command then run only their cb figure
case $AP_CONTROL in nocb|sync) ;; sync_proc) UNITS_ALL="$UNITS_ALL sync";; *) echo "env.sh: AP_CONTROL must be nocb, sync or sync_proc, got '$AP_CONTROL'" >&2; return 1;; esac
export AP_SCALE=${AP_SCALE:-1} AP_REPS=${AP_REPS:-5}   # bench.py: records per unit = n x AP_SCALE; timed passes per variant (after one untimed warm-up pass)
