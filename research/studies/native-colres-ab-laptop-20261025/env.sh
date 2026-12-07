# sourced by run_ab.sh / run_one.sh / prep.sh / build_template.sh. REMOVE WHEN: the native-colres-ab-laptop study (README in this folder) is finished and PR humemai/arcadedb-embedded-python#526 is merged or closed.
# ONE image, ONE Python tree, ONE database template for all arms. The arms differ only in the environment variable ARCADEDB_NATIVE_COLRES (run_one.sh): A and Z = 0 (JSON text with #521's float32 tail,
# the behaviour before #526 in the same image), B = unset (columnar frames, ARCADEDB_NATIVE_COLRES_MIN 16, the default). Nothing else is different, so no build difference can leak into the ratio.
BASE=$HOME/build-scratch/native-colres-ab
# the image of PR #526 (commit b5012e29b1, built by ../native-columnar-results-20261025/build_ncol.sh; its exit.code must be 0). prep.sh copies it once to LIB_DIR so a rebuild of the build dir cannot change the arm.
LIB_SRC=$HOME/build-scratch/native-lib/ncol
LIB_DIR=$BASE/lib
LIB=$LIB_DIR/libarcadedb.so
LIB_SHA=be8f27af1ac8cd2ae29f5ab12371d85f1caedcd3335bfe1fc3937a5e0205363c            # libarcadedb.so (99,682,400 bytes)
JV_SHA=323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33             # libjvector-x86_64.so, found next to the engine library (ARCADEDB_NATIVE_LIBDIR); the same file as in the #521 study
# the Python of the PR: the package arcadedb_embedded of the branch native-columnar-results (worktree ~/build-scratch/wt-ncolres, bindings/python/src) at the commit below, copied once without __pycache__, *.orig and
# any image (the tree holds NO libarcadedb.so: a run that forgot ARCADEDB_NATIVE_LIB fails loudly instead of using another image). ARCADEDB_BACKEND=native; jpype1 is only imported (the JVM is never started).
WT=$HOME/build-scratch/wt-ncolres
PR_HEAD=b5012e29b1b015a7f2af7c733bcc95e808292d0c
SRC_TREE=$WT/bindings/python/src
TREE=$BASE/x/N
TREE_SHA=8cc822e91e4e1dc4143121c12704f9ae208b054ac079c9f59b2865cff7d9ce74                                                                # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum
# the database every run starts from (build_template.sh, once, untimed): 100,000 D documents with a 32-float vector, 5,000 P vertices, 50,000 E edges (the data of probe_col.py of the untimed study, seed 7).
TEMPLATE=$BASE/template/db
TEMPLATE_SHA=4128396ff7db0e24ed6670e17dc78491c1f0a8e7db9dd4c68f59e54b0bfa5d72                                                            # same tree hash over the closed template directory
PYV=3.12
NP=2.5.4                                                                       # in the uv cache (the commit-size, columnar and next-bin studies run it offline)
JP=1.7.1                                                                       # jpype1 in the uv cache; the source package imports it at the top (the native wheel's tree does not)
# Heap = the laptop's real defaults written as explicit flags (as in ../native-nextbin-ab-laptop-20261025), so that a run under quiet_build's systemd scope and a run from the night queue are the same:
# native -Xmx = 80% of RAM (GraalVM's default), no -Xms.
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"
PROG=$H/cr_ab.py
WORK=$BASE/work
EXPECT_DIGEST=${EXPECT_DIGEST:-pt_sql_rec=c0555065c73554134ada,pt_sql_scalar=ce2fd77b1b33eb6e5971,pt_cypher=4f0771390e781b8d1663,hop2=1fbaf2a66ec278c2c5ea,agg=9920b76547882fe6ad59,wide10k_proj=359a077486333c1c57a1,wide10k_star=359a077486333c1c57a1,wide100k_proj=a114b5dd0194ea7bef5b,rids_pt=a406ad4345f3dec4338b,rids_star=92730c7ad695fb5d2002}                                               # name=hex,... of the decoded rows (cr_ab.py); pinned from the first dry run, empty = only compare the arms with each other (score.py)
