# sourced by run_ab.sh / run_one.sh / prep.sh / build_template.sh. REMOVE WHEN: the native-nextbin-ab-laptop study (README in this folder) is finished and PR humemai/arcadedb-embedded-python#521 is merged or closed.
# ONE image, ONE Python tree, ONE database template for all arms. The arms differ only in the environment variable ARCADEDB_NATIVE_NEXT_BIN (run_one.sh): A and Z = 0 (the text path of the batches after the first),
# B = unset (the float32 tail through arcadedb_n_next_bin). Nothing else is different, so no build difference can leak into the ratio.
BASE=$HOME/build-scratch/native-nextbin-ab
# the image of PR #521 (build_nnext.sh of ../native-next-float-tail-20261025; its exit.code must be 0). prep.sh copies it once to LIB_DIR so a rebuild of the build dir cannot change the arm.
LIB_SRC=$HOME/build-scratch/native-lib/nnext
LIB_DIR=$BASE/lib
LIB=$LIB_DIR/libarcadedb.so
LIB_SHA=12a64392e6c126911b4ffbeb7e31f107772ea3ae7581859b2da5f216739a5d9a            # libarcadedb.so (99,158,112 bytes)
JV_SHA=323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33             # libjvector-x86_64.so, found next to the engine library (ARCADEDB_NATIVE_LIBDIR)
# the Python of the wheel: the unmodified colstr wheel's tree (x/B of the columnar study) + the PR's lib.py / database.py diff (prep_python.sh of the untimed study), without the old image
# (the tree holds NO libarcadedb.so: a run that forgot ARCADEDB_NATIVE_LIB fails loudly instead of using another image).
SRC_TREE=$HOME/build-scratch/native-next-float-tail/x/N
TREE=$BASE/x/N
TREE_SHA=77c59ff74b3f73250a02d8688ca596257e3c00a1f20b520ba144f0d9f548b9e3                                                                # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum
# the database every run starts from (build_template.sh, once, untimed): 100,000 D documents with a 32-float vector, 5,000 P vertices, 50,000 E edges (the data of the untimed study's probe.py).
TEMPLATE=$BASE/template/db
TEMPLATE_SHA=ce20104e0bf3b5a5f2835b60520acb06bec5ab54c4b2f119df2aea997383840f                                                        # same tree hash over the closed template directory
PYV=3.12
NP=2.5.4                                                                             # in the uv cache (the commit-size and columnar studies run it offline)
# Heap = the laptop's real defaults written as explicit flags (as in ../native-commitsize-ab-laptop-20261025), so that a run under quiet_build's systemd scope and a run from the night queue are the same:
# native -Xmx = 80% of RAM (GraalVM's default), no -Xms.
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"
PROG=$H/nn_ab.py
WORK=$BASE/work
EXPECT_DIGEST=${EXPECT_DIGEST:-pt_sql=7690c1dd1c52c47e6b3f,pt_cypher=04b140d6acac4d11ae72,hop2=43f975ac402e6fb95c63,agg=9f156eaa49721477127b,smallvec=39f441941bd97fde2856,wide10k=6249a587eca4b42557f6,wide100k=0348ae9cfb02e72506e6}                                                     # name=hex,... of the decoded rows (nn_ab.py); pinned from the dry run, empty = only compare the arms with each other (score.py)
