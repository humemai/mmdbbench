# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the native-point-op-glue-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 229 / PR 230 and folded into DECISIONS.
# ONE wheel (native), three arms. A = the main CI native wheel, unzipped; B = a copy of A's tree with ONLY src/arcadedb/_native/database.py, codec.py and records.py replaced by the files of PR 230 at its pinned head; Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_A, CODEC_A, RECORDS_A, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>`; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh` (pin.sh does both).
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-point-op-glue-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=2c1aa6af83fad471f7b95232e073da8a6329f4b3           # ArcadeData/arcadedb-python PR 230 head (branch perf/native-point-op-glue), based on main 1b315c1318157a321f1f17a2c9c9475657e8418e (src/ and native/ identical to 7e64c5e5de, the commit of the CI wheel)
LABEL_A="main 7e64c5e"; LABEL_B="PR 230 2c1aa6a"
BASE=$HOME/build-scratch/native-point-op-glue-ab-20261104
DATABASE_B_FILE=$BASE/src/database.pr230-2c1aa6a.py        # git show $PR_HEAD:src/arcadedb/_native/database.py (checkout: ~/build-scratch/wt-point-glue)
DATABASE_B=0016e8fbebb2497cbbaed7a09445084ee1e83f2c445bdef712a842abf756375c
CODEC_B_FILE=$BASE/src/codec.pr230-2c1aa6a.py              # git show $PR_HEAD:src/arcadedb/_native/codec.py
CODEC_B=5892487aa95dc4b365c58e1f595f5e2e7058d81b75ea2c9db1c520ed5557fc74
RECORDS_B_FILE=$BASE/src/records.pr230-2c1aa6a.py          # git show $PR_HEAD:src/arcadedb/_native/records.py
RECORDS_B=6269e479f449907b2f3a51744d1badbf0db493c0b6b734358acc25ae3d73edb9
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags)
PROG=$H/pa_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
