# sourced by run_ab.sh / run_one.sh / prep.sh / wheels.sh / dry.sh. REMOVE WHEN: the find-nearest-load-k-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python#51.
# ONE wheel family (arcadedb-jvm, JPype, bundled JDK 25), two builds of the SAME toolchain and the SAME engine jars (the `arcadedb-jars` artifact of the base commit's CI run):
#   A = ArcadeData/arcadedb-python cda51dc (main, the base of #51 after the 2026-10-29 rebase), B = #51 head a352125 (port/find-nearest-top-k-first), Z = A again (A/A control). Both import as `arcadedb`; a run puts ONE tree on PYTHONPATH.
# #51 changes src/arcadedb/vector.py and src/java/.../GraphCalls.java (JVM bridge jar) only; the native wheel has its own find_nearest (B-01: native ships each neighbour's record), so there is no native arm.
# wheels.sh A|B (ordered lane, MEASURE-QUEUE.txt) builds each wheel with scripts/build.sh and writes the empty pins below; pin_sums.sh then regenerates SHA256SUMS.
REPO=$REPOS/humemai/arcadedb-python                 # clone of ArcadeData/arcadedb-python (git archive of the two SHAs; the PR head is also fetched as ref pr51)
BASE=$HOME/build-scratch/find-nearest-load-k-ab
SHA_BASE=cda51dc13b819d1b97ea11dde705d341fa3218c3           # main = base of #51 after its rebase (2026-10-29 21:3x KST; was 4564f44968)
SHA_HEAD=a3521252a1213226c031bb6e6b4a3548f28c8f20           # #51 head after the rebase (was 09b90baa3f)
RUN_JARS=40857158472                                        # CI run of SHA_BASE (Test JVM, push); its artifact arcadedb-jars (engine jars) is used for BOTH builds
WHEEL_A_NAME=arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_WHEEL_A=88393a6d766e53c6a10c8cf2847a7b2b066028beb9cb854a4c4b43dae8907f94
WANT_TREE_A=464b81947015ad5df77caeb582adb39b567c8970484f3e55d6cea2f3214bb0b8
WHEEL_B_NAME=arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_WHEEL_B=39b03d65cdc8c6bbb95df268ad22e3f5d77b4dd83fe43112fc24062bdbee0cb9
WANT_TREE_B=6b53692982d939cb955e3d210a4551302f664fb6a71c786a0d51999714bc7263
PYV=3.12
NP=2.5.4                                                    # numpy and JPype come from the uv cache: every study of this laptop runs uv --offline
JP=1.7.1
# DATA: the screen's own cells (vector-quant-screen-20261025/README.md): sift128-100000 (SIFT1M first 100,000 rows, EUCLIDEAN, q.npy = sift_test[:1000]) and dbpedia-openai3-1536-100000 (real OpenAI embeddings, COSINE, 1000 held-out queries).
# The four .npy files are pinned by data.sha256 (written by dry.sh the first time; prep.sh refuses to run without it; SHA256SUMS pins data.sha256).
FNK_DATA_DIR=$HOME/build-scratch/vector-quant-screen/data
export FNK_DATA_DIR
# HEAP: the wheel's own default (-XX:MaxRAMPercentage=50, G1, no flag), as in vector-wheels-ab. Dry runs only: equal explicit cap EXTRA_JVM (run_one.sh refuses it on cores 6,7).
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50 (G1), no flag"
PROG=$H/fnk.py
WORK=${WORK:-$BASE/work}
CELLS="sift128 dbp1536"
tree_of() { echo "$BASE/x/$1"; }                            # tree_of A|B
