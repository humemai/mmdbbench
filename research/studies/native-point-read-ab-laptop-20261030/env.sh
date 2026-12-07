# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh. REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS.
# Arms: A = the matched native wheel (26.11.1.dev0, native-e353330c5c) unzipped, B = A + the four Python files of ArcadeData/arcadedb-python PR #147 (patched/, from the PR head; pr.diff), Z = A again (the A/A control). Same libarcadedb.so in all three (B's tree is hard links of A's).
BASE=$HOME/build-scratch/native-point-read-ab
WHEEL=$HOME/build-scratch/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_WHEEL=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e
TREE_SHA_A=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4      # find . -type f (no .pyc) | sort | sha256sum | sha256sum, of the unzipped wheel
TREE_SHA_B=57f213d89ee715f5b8541b4bd51e6e17afd0873c2de286d852c9c74074b9c986                                                           # the same of A with lib.py codec.py database.py records.py (arcadedb/_native/) replaced by patched/*.py
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
PATCHED="lib.py codec.py database.py records.py"
DOCS_MANIFEST=7c899f935a903200546a9078a39631a47f008a88c05349e56d0013d163f2edac   # find docs -type f -printf '%s %P\n' | sort | sha256sum: the SAME two databases as the retired native-point-call study (docs = a copy of the profile's ingest_docs full database, built on the 26.10.2.dev1 image; graph = its build_dbs.py), read through a per-run copy, so the 26.11.1.dev0 engine never touches the originals. The first dry run is the open-compatibility check: a database that the engine cannot open fails round 0's CHECK (build_dbs.py rebuilds a MISSING database with tree A, but then DOCS_MANIFEST has to be re-pinned)
DBS=$HOME/build-scratch/native-point-call-ab/db                                                                        # docs/ and graph/ (build_dbs.py), copied to the arm's work directory for every run
PYV=3.12
NP=2.5.4
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"      # GraalVM's default (80% of RAM) as an explicit flag, as in native-commitsize-ab: a run under quiet_build and a queue run are the same
PROG=$H/point_call.py
WORK=$BASE/work
