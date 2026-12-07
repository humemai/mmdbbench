# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 217 / PR 218 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel, unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py replaced by the file of PR 218 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>` after the main wheel is downloaded; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=insert-many-temporal-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=ab207e667e7e6270def0efb0fec70e4a1d3aa38f           # ArcadeData/arcadedb-python PR 218 head (branch perf/native-insert-many-tagged), based on main 7e64c5e5de29e12665015cab4dd7865230e4a131
LABEL_A="main 7e64c5e"; LABEL_B="PR 218 ab207e6"
BASE=$HOME/build-scratch/insert-many-temporal-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr218-ab207e6.py        # git show ab207e667e7e6270def0efb0fec70e4a1d3aa38f:src/arcadedb/_native/database.py (checkout: ~/build-scratch/wt-532)
DATABASE_B=53e5fa137c00ee38ab0c150f9a35164a5ecb0e152dd37f2f2015b574b166ee51
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags)
PROG=$H/insert_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
