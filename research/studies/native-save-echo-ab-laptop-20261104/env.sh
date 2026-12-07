# shellcheck shell=bash disable=SC2034
# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh / release_if_survive.sh. REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 245 / PR 246 and folded into DECISIONS.
# ONE library, three arms. A = the main CI native wheel (7e64c5e, whose src/ and native/ equal origin/main 1b315c1), unzipped, with _native/records.py and _native/database.py of PR 194 head ea2b429 overlaid (so A = main plus #194, the base of PR 246);
# B = a copy of A's tree with ONLY _native/records.py replaced by the file of PR 246 at its pinned head (the UPDATE of save() merges the changed values only); Z = A again (A/A). libarcadedb.so is the same file in A and B.
# The wheel facts (WHEEL_A, SHA_WHEEL_A, MAIN_SHA, CI_RUN, DATABASE_MAIN, RECORDS_MAIN, SO_SHA) come from wheel.env, written ONCE by `bash pin.sh <wheel> <main sha> <ci run id>`; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh`.
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-save-echo-ab-laptop-20261104@$RUN
DRYN=dry
BASE=$HOME/build-scratch/native-save-echo-ab-20261104
BASE_HEAD=ea2b429e52de447b52f40a1caa39d2bd62964262         # ArcadeData/arcadedb-python PR 194 head (branch fix/native-save-version): the overlay of arm A (stacked base of PR 246)
PR_HEAD=324e41dd6e0a99dd9b016c064933c0bba0079788           # ArcadeData/arcadedb-python PR 246 head (branch feat/native-save-echo, base fix/native-save-version): one commit on ea2b429
LABEL_A="main 7e64c5e + PR 194 ea2b429"; LABEL_B="PR 246 324e41d"
RECORDS_A_FILE=$BASE/src/records.pr194-ea2b429.py          # git show "${BASE_HEAD}:src/arcadedb/_native/records.py"   (checkout: ~/build-scratch/ta5-save-echo)
RECORDS_A=ce860491302bcb4a23180cc3993502a14a8892251e14dc097ddeadcff6cb733d
DATABASE_A_FILE=$BASE/src/database.pr194-ea2b429.py        # git show "${BASE_HEAD}:src/arcadedb/_native/database.py"
DATABASE_A=0b3586e428f2ecc7e41ec0283b5c6a53e756a82c9e72d243d09c9db37fa867d8   # the same sha256 the PR 194 study (ab4) pinned for ea2b429
RECORDS_B_FILE=$BASE/src/records.ta5-324e41d.py            # git show "${PR_HEAD}:src/arcadedb/_native/records.py"
RECORDS_B=a98f3093411a515945e64665968b6c198feba7917679fd292ef4e776fc9cf94d
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (as the TA-2 study)
PROG=$H/save_echo_ab.py
WORK=${WORK:-$BASE/work}                                   # dry.sh sets its own: a run never shares a database path with another job
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
