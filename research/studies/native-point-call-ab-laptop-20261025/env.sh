# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh. REMOVE WHEN: the native-point-call-ab-laptop study (README in this folder) is finished and its verdict is folded into the native-preview PR thread and DECISIONS.
# Arms: A = the published 26.10.2.dev1 wheel tree, B = A + the four Python files of the PR (patched/, made from point-call.patch), Z = A again (the A/A control). Same libarcadedb.so in all three (B's tree is hard links of A's).
BASE=$HOME/build-scratch/native-point-call-ab
WHEEL_DEV1=$HOME/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
SHA_DEV1=b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6
TREE_SHA_A=d30480214e486880b7cfdffab8d26e31dafce4262dcde2dc67e6d61531303b84      # find . -type f (no .pyc) | sort | sha256sum | sha256sum, of the unzipped wheel
TREE_SHA_B=e9d4500c4b16b502090d30f2a7bc516eca07e2fb7caaa6c9f9d5dc417032e474                                                           # the same of A with lib.py codec.py database.py records.py (arcadedb_native/_native/) replaced by patched/*.py
TREE_A=$BASE/x/dev1
TREE_B=$BASE/x/dev1-pr
PATCHED="lib.py codec.py database.py records.py"
DOCS_MANIFEST=7c899f935a903200546a9078a39631a47f008a88c05349e56d0013d163f2edac   # find docs -type f -printf '%s %P\n' | sort | sha256sum: the docs database is a COPY of the profile's (bindings-profile-20261025, ingest_docs full on the dev1 image); the graph is built by build_dbs.py
DBS=$BASE/db                                                                        # docs/ and graph/ (build_dbs.py), copied to the arm's work directory for every run
PYV=3.12
NP=2.5.4
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"      # GraalVM's default (80% of RAM) as an explicit flag, as in native-commitsize-ab: a run under quiet_build and a queue run are the same
PROG=$H/point_call.py
WORK=$BASE/work
