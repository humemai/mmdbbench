# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh / release.sh. REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS.
# Arms: A and Z = the native wheel CI built at main 317ae30766 (src/ and native/ must be that main: prep.sh checks _native/database.py and records.py against the sha256 of main), B = A's tree with ONLY src/arcadedb/_native/database.py and records.py
# replaced by the files of PR 202 (SECOND RUN, OUT=ab2: narrowed head; database.py equals main, so B differs from A in records.py only; the first head 185ef1f26b is kept in pr-ab1/ and pinned.env.ab1) at head 3256b013e5433a3f0a4a2fd4e5fc32da8626665b (saved in pr/; libarcadedb.so is byte-identical in A and B, so the image is not a confound; the PR changes Python only).
BASE=$HOME/build-scratch/native-rid-param-ab-laptop-20261103
WHEEL_A=$(ls "$BASE"/dl/arcadedb-*.whl 2> /dev/null | head -n 1)     # the CI artifact native-wheel-linux-x86_64 of the main run, unzipped into dl/ (README, section Wheels)
DB_A=d16376bc215e2823a21446ce409623cff571f1a6128f3a0892a971189a3dc4e5   # sha256 of _native/database.py at main 317ae30766
REC_A=84b843980954eb52de99bc7ec657a7ddba702aa93487c98ec74269a8b9605964   # sha256 of _native/records.py at main 317ae30766
DB_B=d16376bc215e2823a21446ce409623cff571f1a6128f3a0892a971189a3dc4e5   # PR head 3256b013e5 (pr/database.py): equal to main (DB_A), the narrowed PR no longer changes database.py
REC_B=68b90cac9fa5e2b3ca7da10044cea92d8aa6056a92a5888d6fc0dedc32070ed5
FILE_SHA_A=84b843980954eb52de99bc7ec657a7ddba702aa93487c98ec74269a8b9605964; FILE_SHA_B=68b90cac9fa5e2b3ca7da10044cea92d8aa6056a92a5888d6fc0dedc32070ed5   # of _native/records.py, the file bench.py checks inside the running process
# SHA_WHEEL_A, SO_SHA, TREE_SHA_A, TREE_SHA_B come from pinned.env, written ONCE by `PIN=1 bash prep.sh` after the wheel of main is in dl/
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PYV=3.12
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # as in native-save-token env.sh
PROG=$H/bench.py
WORK=$BASE/work
RUN=ab   # default OUT of run_ab.sh (the copied script reads $RUN)
