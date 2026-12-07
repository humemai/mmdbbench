# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the json-list-untagged-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 217 / PR 223 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel, unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py and codec.py replaced by the files of PR 223 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, CODEC_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>` after the main wheel is downloaded; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=json-list-untagged-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=88aafa51b24e57b6f35a0be38477398c9b5c3c85           # ArcadeData/arcadedb-python PR 223 head (branch perf/native-json-list-untagged), based on main 1b315c1318157a321f1f17a2c9c9475657e8418e (src/ and native/ identical to 413f54ffe1, the commit of the CI wheel)
LABEL_A="main 413f54f"; LABEL_B="PR 223 88aafa5"
BASE=$HOME/build-scratch/json-list-untagged-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr223-88aafa5.py        # git show $PR_HEAD:src/arcadedb/_native/database.py (checkout: ~/build-scratch/wt-json-list)
DATABASE_B=08396eeaea4c8441dce7f4ebe161cbbd3a412e78c7b4eabfa2be965290ff6141
CODEC_B_FILE=$BASE/src/codec.pr223-88aafa5.py              # git show $PR_HEAD:src/arcadedb/_native/codec.py
CODEC_B=3a58f8c7033435859989b61a0cab7b29a1370aa7805f5c20c3e1dbbf5c81920f
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags)
PROG=$H/jl_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
