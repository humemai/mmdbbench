# sourced by run_ab.sh / run_one.sh / prep.sh / dry*.sh / release.sh (needs $H = this folder). REMOVE WHEN: the vectorapi-native-ab-laptop study (README in this folder) is finished and its verdict is folded into the native default-provider decision (ArcadeData/arcadedb-python#153) and OPEN-ITEMS row 85.
# One native wheel tree (bindings 4d012f3114 + engine e353330c5c, the vector-wheels native wheel, unzipped once), four libarcadedb.so images, five arms. The arms differ ONLY in the image that ARCADEDB_NATIVE_LIB points at and in ARCADEDB_VECTOR_PROVIDER.
#   A = H0  shipped image (GraalVM CE 25.4.4.1.1 release, -H:-VectorAPISupport, -march=compatibility), provider native (Highway)   THE REFERENCE
#   B = P1  GraalVM CE master e9274fd5f8 (25.6.0-dev, the oracle/graal#14786 merge), Vector API ON, -march=compatibility, provider panama
#   C = P3  the same master toolchain, Vector API ON, -march=x86-64-v3, provider panama
#   D = H1  the same master toolchain, built WITH -H:-VectorAPISupport (the shipped build-image.sh flag), -march=compatibility, provider native (Highway): isolates the GraalVM-version effect
#   Z = H0 again (the A/A control): the SAME bytes as A in its own directory (so the mapped-library check names a different path), provider native
BASE=$HOME/build-scratch/vectorapi-native-ab
WHEEL=$HOME/build-scratch/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # the matched-dev-pair native wheel of vector-wheels-ab-laptop-20261026
WANT_SHA=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e
WANT_TREE=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4                       # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum
SHIPPED_LIB_SHA=2c5acde00d331cad6882c690ff10d419e464e70257bb99ebd8e975b9d8dd304c                # arcadedb/_native/libarcadedb.so inside that wheel (= native-e353330c5c/lib/libarcadedb.so)
JV_SHA=323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33                          # libjvector-x86_64.so (Highway): the same bytes next to every image
TREE=$BASE/x/native; IMG=$BASE/img; WORK=${WORK:-$BASE/work}
GM=$HOME/build-scratch/graal-master-e9274fd5f8
SRC_A=$HOME/build-scratch/native-e353330c5c/lib; SRC_B=$GM/lib-compat; SRC_C=$GM/lib-v3; SRC_D=$GM/lib-compat-off
WANT_LIB_A=$SHIPPED_LIB_SHA
WANT_LIB_B=4d6cb59491d029efe5eb3d47e21965a068502ae6c5b100bb443a654d0b7d09d9                      # graal-master-e9274fd5f8/lib-compat/libarcadedb.so (checked 2026-10-31)
WANT_LIB_C=8857f206ab995abd49c334e763a567ac1038664e85991f6d0fe8bc27df664ffa                      # graal-master-e9274fd5f8/lib-v3/libarcadedb.so
# D (lib-compat-off) does not exist until h1-build-image.sh has run: its sha256 is pinned by the first prep.sh that sees all four images, in $IMG/IMAGES.sha256 (never rewritten)
PYV=3.12; NP=2.5.4                                                                               # numpy comes from the uv cache: every study of this laptop runs uv --offline
SIFT_DIR=~/bench-data/dense1m                                                             # data.sha256 pins the two SIFT files (same as vector-wheels)
# HEAP: the wheel's own native default is 50% of RAM (HEAP_PERCENT in _native/lib.py); written as the equal explicit -Xmx so a night run and a quiet_build run agree (as vector-wheels). Every run prints heap_max_mib.
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
HEAP_NOTE="native: wheel default 50% of RAM (Serial GC) written as the equal explicit -Xmx${NATIVE_XMX_MIB}m (ARCADEDB_NATIVE_ISOLATE_ARGS), the same for every arm"
PROG=$H/vec.py
UNITS_ALL="vec128 vec768 vec1536"
# ARMS selects a subset (QUICK variant, README): letters from A B C D Z as ARMS=ABZ, ARMS=A,C,Z or ARMS="A B Z" (a queue line cannot carry spaces: use ARMS=ABZ); the canonical order is kept, so the ABBA arm string of run_ab.sh is the subset string. Default = all five.
_a=${ARMS:-A B C D Z}; _a=${_a//[ ,]/}; { [ -n "$_a" ] && [ -z "${_a//[ABCDZ]/}" ]; } || { echo "env.sh: ARMS='${ARMS:-}' must be letters from A B C D Z (ARMS=ABZ, ARMS=A,C,Z or 'A B Z')" >&2; return 1; }
ARMS_ALL=$(for _x in A B C D Z; do case $_a in *$_x*) printf '%s ' $_x;; esac; done); ARMS_ALL=${ARMS_ALL% }
arm_dir() { echo "$IMG/$1"; }
arm_lib() { echo "$IMG/$1/libarcadedb.so"; }
arm_src() { case $1 in A|Z) echo "$SRC_A";; B) echo "$SRC_B";; C) echo "$SRC_C";; D) echo "$SRC_D";; esac; }
arm_prov() { case $1 in A|D|Z) echo native;; B|C) echo panama;; esac; }      # ARCADEDB_VECTOR_PROVIDER (ArcadeNative.java: native | panama | default -> -Djvector.vectorization_provider)
arm_name() { case $1 in A) echo H0;; B) echo P1;; C) echo P3;; D) echo H1;; Z) echo H0-again;; esac; }
arm_flags() { case $1 in A|Z) echo "GraalVM CE 25.4.4.1.1, VectorAPISupport off, compatibility, provider native";; B) echo "GraalVM CE master e9274fd5f8, VectorAPISupport on, compatibility, provider panama";; C) echo "GraalVM CE master e9274fd5f8, VectorAPISupport on, x86-64-v3, provider panama";; D) echo "GraalVM CE master e9274fd5f8, VectorAPISupport off, compatibility, provider native";; esac; }
