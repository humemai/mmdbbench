# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the native-streaming-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 239 / PR 242 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel, unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py replaced by the file of PR 242 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <wheel commit> <ci run id>`; the tree hashes come from pinned.env (same step); the template database hash comes from tmpl.env, written ONCE by the first prep.sh that builds the template.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-streaming-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=5111419832c0a6e43857b1bbe412a977389c0ea9  # ArcadeData/arcadedb-python PR 242 head (branch perf/native-streaming-drain), based on main 1b315c1318157a321f1f17a2c9c9475657e8418e (src/ and native/ equal to 7e64c5e, the commit of the CI wheel; pin.sh checks it)
LABEL_A="main 7e64c5e"; LABEL_B="PR 242 5111419"
BASE=$HOME/build-scratch/native-streaming-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr242-5111419.py        # git show $PR_HEAD:src/arcadedb/_native/database.py (checkout: ~/build-scratch/wt-stream)
DATABASE_B=96abcf50255f00dca29e23ff1a43319882b8397098d6ae8bec3b24fbc70899d4   # re-pinned 2026-11-04 07:4x: the first pin hashed `git show SHA path` output (commit text, no colon); the arm-B differential caught it
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
# heap = what users get: the native wheel's default is -XX:MaximumHeapSizePercent=50 (lib.py HEAP_PERCENT); written out as the same explicit flag on every arm so a queue run and a run inside quiet_build's memory scope agree
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"
PROG=$H/sb_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
TMPL=$BASE/template                                        # $TMPL/db = the template database (T, SB_ROWS rows), built once on tree A by prep.sh
SB_ROWS=${SB_ROWS:-1000000}; export SB_ROWS
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
if [ -s "$HERE_/tmpl.env" ]; then . "$HERE_/tmpl.env"; fi
