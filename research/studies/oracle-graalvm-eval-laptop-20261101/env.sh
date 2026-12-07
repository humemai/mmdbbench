# sourced by run_ab.sh / run_one.sh / prep.sh / train.sh / release-real.sh (needs $H = this folder). REMOVE WHEN: the oracle-graalvm-eval-laptop study (README in this folder) is finished and its numbers are published or dropped.
# One Python tree (the native wheel 26.11.1.dev0 of native-e353330c5c, unzipped), five native images: the arms differ ONLY in the libarcadedb.so that ARCADEDB_NATIVE_LIB points at (the jvector Highway library next to it is byte-identical in all).
#   A  GraalVM CE 25.4.4.1.1, -O3, -march=compatibility, Serial GC, no PGO = arm B of ../native-opt-ab-laptop-20261025 (copied, sha256 pinned)   the reference
#   O  Oracle GraalVM 25.0.4+7.1 (GFTC), -O3, compatibility, Serial GC, no PGO            isolates the Oracle compiler
#   P  (DROPPED 2026-11-02, README 'Result 2026-11-02 09:3x') O + PGO (--pgo, profile from a --pgo-instrument build of the same recipe, trained on a smaller size and another seed)
#   G  (DROPPED 2026-11-02, README 'Result 2026-11-02 09:3x') P + --gc=G1   (dropped by build/02-oracle-image.sh G when the build fails: img/G/SKIP, README "G1")
#   Z  A again: a byte copy of A at another path = the A/A control (noise only, no build host effect)
#   AMENDMENT 2026-11-01 (oracle/graal#14860): O P G Q (and the instrumented I) are built with FfmKernels initialized at RUN time (Oracle 25.0.4 cannot analyse the build-time downcall handle of the shipped build); A, C, Z keep build-time init.
#   R  CE -O3, Serial, built like A but with the same run-time FfmKernels init as the Oracle arms (build/02-oracle-image.sh R): the matched reference of OUT=vec only (not in OUT=ab, not in OUT=wb); R vs A = the cost of the run-time init.
# Oracle images are for INTERNAL evaluation under the GraalVM Free Terms and Conditions: they stay on this machine (never in a wheel, a release or any published artifact).
BASE=$HOME/build-scratch/oracle-graalvm-eval-e353330c5c
REFBASE=$HOME/build-scratch/native-opt-ab-e353330c5c                                            # the finished native-opt study's tree: img/B is arm A here
REF_LIB_SHA=1cc22d1d352269682a2e60081c703d27067c4c7df830e6c7f75a07f9b33826c1                    # native-opt img/B/libarcadedb.so (-O3 compat, CE 25.4.4.1.1; IMAGES.sha256 of that study)
REF_JV_SHA=323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33
WHEEL=$HOME/build-scratch/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
WANT_SHA=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e
WANT_TREE=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4
SOURCE_COMMIT=4d012f3114be66be1503898eab3a4f064ca54e9e                                         # glue + native module; engine e353330c5c (build/native-e353330c5c/common.sh WANT_ENGINE)
OG=$HOME/build-scratch/oracle-graalvm-25/jdk/graalvm-jdk-25.0.4+7.1                              # Oracle GraalVM 25.0.4+7.1, extracted; tarball sha256 below verified against Oracle's .sha256 file
OG_TARBALL_SHA=76007c309f821aaf435bce63162ea0395587fc77350801c81643fe7feea37276                 # graalvm-jdk-25_linux-x64_bin.tar.gz
TREE=$BASE/x/dev1; IMG=$BASE/img; WORK=$BASE/work; PGO=$BASE/pgo
PYV=3.12; NP=2.5.4
PYI="uv run --no-project --offline --python $PYV python -I"                                      # stdlib-only helpers (score.py, timed_idle.py): never the system python3
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"                  # as native-opt: 80% of RAM written out, no -Xms; the same for every arm (G1 included)
PROG=$H/opt_ab.py
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': core line arms A O Z
ARMS_ALL=AOZ
# PGO training (NOT the timed workload: other seed, smaller size; opt_ab.py OPT_SEED shifts every generator seed and the value multiplier, sizes below; the timed runs use OPT_SEED=0 and the defaults)
TRAIN_SEED=17
TRAIN_WARM_ENV="OPT_SEED=$TRAIN_SEED WARM_N=300000 WARM_NV=30000 WARM_NE=150000 WARM_LOOK=5000 WARM_STARTS=400 WARM_MIX_OPS=5000 WARM_PASSES=3 WARM_WARMUPS=2"
TRAIN_INGEST_ENV="OPT_SEED=$TRAIN_SEED DOCS_N=300000 GRAPH_NV=60000 GRAPH_NE=150000"
# training additions (train.sh): vector workloads of vec.py (SCALE=20 = 5,000 vectors, seed shifted by 17) and the long_m loop of wb.py (SCALE=2 = 50,000 documents, phase keys shifted by 17); one profile file per name, merged into --pgo of P and G in this order
TRAIN_NAMES="warm ingest vec128 vec768 long"
TRAIN_VEC_ENV="SCALE=20 VEC_SEED=$TRAIN_SEED"; TRAIN_LONG_ENV="SCALE=2 WB_SEED=$TRAIN_SEED"
arm_flags() { case $1 in A) echo "CE -O3 compatibility serial";; O) echo "Oracle -O3 compatibility serial";; P) echo "Oracle -O3 compatibility serial pgo";; G) echo "Oracle -O3 compatibility g1 pgo";; C) echo "CE -O2 compatibility serial (shipped image, native-opt img/A)";; R) echo "CE -O3 compatibility serial, FfmKernels at run time (matched reference of the Oracle arms in OUT=vec)";; Q) echo "Oracle -O3 compatibility serial, Vector API on (provider panama)";; Z) echo "CE -O3 compatibility serial (A/A copy)";; esac; }
# what the version string inside the image must contain (arms.txt records it; release-real.sh checks it): provider and GC (the string reads e.g. "GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references)")
arm_expect() { case $1 in A|C|R|Z) echo "GraalVM CE 25.4.4.1.1|serial gc";; O|P|Q) echo "Oracle GraalVM 25.0.4|serial gc";; G) echo "Oracle GraalVM 25.0.4|g1";; esac; }
arm_ver() { if [ -s "$1/version.txt" ]; then cat "$1/version.txt"; else strings -n 8 "$1/libarcadedb.so" | grep -m1 -E 'GraalVM [^(]*\([^)]*gc[^)]*\)'; fi; }
arm_img() { echo "$IMG/$1"; }
# active_arms: ARMS_OVERRIDE, else $ARMS_ALL minus the arms with a SKIP marker (G when its build failed or was found unsupported)
active_arms() { local a o=""; if [ -n "${ARMS_OVERRIDE:-}" ]; then echo "$ARMS_OVERRIDE"; return; fi; for a in $(echo $ARMS_ALL | grep -o .); do [ -e "$IMG/$a/SKIP" ] || o="$o$a"; done; echo "$o"; }
# ---- follow-up lines OUT=vec (vec.py) and OUT=wb (wb.py): the same images plus C and Q (README "Follow-up lines") ----
# C = GraalVM CE -O2 -march=compatibility, the shipped image = native-opt img/A (same engine e353330c5c and glue as A); no build, pinned here and copied by prep_x.sh to $IMG/C.   Q = Oracle -O3, Serial, Vector API ON, provider panama (build/02-oracle-image.sh Q; dropped by img/Q/SKIP when the build fails).
C_LIB_SHA=2c5acde00d331cad6882c690ff10d419e464e70257bb99ebd8e975b9d8dd304c; C_LIB_SIZE=102697376
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': vec and wb arms A C R O Q Z (line_arms removes Q and R for wb)
ARMS_X_ALL=ACROQZ
# heap of both lines = the source studies' heap: the wheel's native default 50% of RAM (Serial GC) written as the equal explicit -Xmx (vectorapi-native-ab did the same; which-package ran the default), the same for every arm incl. G1. (Core OUT=ab keeps its 80%.)
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
# 2026-11-02 14:36 KST amendment (README): the vec line runs vec128 only, 3 rounds, as OUT=vec3 (the run-time FfmKernels arms R and O were 27.6x A on the vec128 toy run, 14x on vec768;
# project_vec_cost.py: the designed line would take 33+ h without Q, 84 h with it). line_out maps a line to the queue id its release removes the skip marker of.
UNITS_VEC="vec128"; line_out() { case $1 in vec) echo vec3;; *) echo "$1";; esac; }
UNITS_WB="cold oltp_s oltp_m oltp_l sqlg_s sqlg_m sqlg_l ingest_docs ingest_graph conc_m conc_l long_m"
arm_prov() { case $1 in Q) echo panama;; *) echo native;; esac; }   # ARCADEDB_VECTOR_PROVIDER of vec.py (native = Highway, panama = the Java Vector API)
# active_arms_x: ARMS_OVERRIDE, else $ARMS_X_ALL minus the arms with a SKIP marker (G, Q)
active_arms_x() { local a o=""; if [ -n "${ARMS_OVERRIDE:-}" ]; then echo "$ARMS_OVERRIDE"; return; fi; for a in $(echo $ARMS_X_ALL | grep -o .); do [ -e "$IMG/$a/SKIP" ] || o="$o$a"; done; echo "$o"; }
# line_arms LINE: the arms of a follow-up line = active_arms_x, without Q for wb (Q is the Vector API image: vec only)
line_arms() { local a; a=$(active_arms_x); [ "$1" = wb ] && { a=${a//Q/}; a=${a//R/}; }; echo "$a"; }
