# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 237 / PR 240 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel (7e64c5e, whose src/ and native/ equal origin/main 1b315c1), unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py replaced by the file of PR 240 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>`; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-gc-ingest-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=3bc5f63090c4fef6df7dac9e97132d26506692b6           # ArcadeData/arcadedb-python PR 240 head (branch perf/native-insert-many-gc-pause), based on origin/main 1b315c1318157a321f1f17a2c9c9475657e8418e (src/ and native/ identical to 7e64c5e, the commit of the CI wheel)
LABEL_A="main 7e64c5e"; LABEL_B="PR 240 3bc5f63"
BASE=$HOME/build-scratch/native-gc-ingest-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr240-3bc5f63.py        # git show "${PR_HEAD}:src/arcadedb/_native/database.py" (checkout: ~/build-scratch/wt-gc-native)
DATABASE_B=18579bbe23d74617fdcb6a854bea97bbd6f9db55a33079df783e3b58260fd757
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags, as the TA-2 study)
PROG=$H/gc_native_ab.py
WORK=${WORK:-$BASE/work}                                   # dry.sh sets its own: a run never shares a database path with another job
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
