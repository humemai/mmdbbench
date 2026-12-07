# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 225 / PR 226 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel, unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py replaced by the file of PR 226 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>` after the main wheel is downloaded; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-tx-glue-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=92124320100f116439c562bd140165f304c4d70e           # ArcadeData/arcadedb-python PR 226 head (branch perf/native-tx-glue), based on main 1b315c1318157a321f1f17a2c9c9475657e8418e (src/ and native/ identical to 7e64c5e5de, the commit of the CI wheel: git diff --stat 7e64c5e origin/main -- src native is empty)
LABEL_A="main 7e64c5e"; LABEL_B="PR 226 9212432"
BASE=$HOME/build-scratch/native-tx-glue-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr226.py        # git show $PR_HEAD:src/arcadedb/_native/database.py (checkout: ~/build-scratch/wt-tx-glue)
DATABASE_B=4fc26e38a51ecddd225c39bd8fa7fd1d87b760c7f25971f3166cb922129e9169
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags)
PROG=$H/tx_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
