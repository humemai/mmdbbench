# sourced by run_ab.sh / run_one.sh / prep.sh / pin.sh / dry.sh / release.sh. REMOVE WHEN: the native-sparse-columnar-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 231 / PR 232 and folded into DECISIONS.
# TWO wheels (native), three arms. A = the main CI native wheel, unzipped; B = the CI native wheel of PR 232 at its pinned head, unzipped; Z = A again (A/A). Wheel vs wheel: libarcadedb.so differs between A and B (B has arcadedb_n_colp_lists), so the control load (a plain-column insert_many that crosses the same columnar entry on both wheels) says whether the new library alone moves the numbers.
# The wheel facts (WHEEL_A/B, SHA_WHEEL_A/B, MAIN_SHA, CI_RUN_A/B, SO_SHA_A/B) come from wheel.env, written ONCE by `bash pin.sh <wheel A> <main sha> <run A> <wheel B> <pr head> <run B>` after both wheels are downloaded; the tree hashes come from pinned.env, written ONCE by `PIN=1 bash prep.sh` (pin.sh calls it).
RUN=ab                                                     # default OUT of run_ab.sh, the skip marker id, the dry-run folder is $DRYN
SKIP_ID=native-sparse-columnar-ab-laptop-20261104@$RUN
DRYN=dry
PR_HEAD=f91cf142aa2b9c21f9c28611b18c0ad2560e8f06           # ArcadeData/arcadedb-python PR 232 head (branch perf/native-sparse-columnar), based on origin/main 1b315c1 (native/ and src/ identical to main 7e64c5e5de); re-pin if the head moves
LABEL_A="main 7e64c5e"; LABEL_B="PR 232 f91cf14"
BASE=${BASE_OVERRIDE:-$HOME/build-scratch/native-sparse-columnar-ab-20261104}
PYV=3.12
NP_=2.5.4                                                  # numpy in the uv cache
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native isolate -Xmx = 80% of RAM, no -Xms (GraalVM defaults written as flags)
PROG=$H/sc_ab.py
WORK=$BASE/work
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
HERE_=$(dirname "${BASH_SOURCE[0]}")
if [ -s "$HERE_/wheel.env" ]; then . "$HERE_/wheel.env"; fi
if [ -s "$HERE_/pinned.env" ]; then . "$HERE_/pinned.env"; fi   # if, not &&: a false test as the last line made `. env.sh` fail under set -e
