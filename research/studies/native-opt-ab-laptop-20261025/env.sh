# sourced by run_ab.sh / run_one.sh / prep.sh / build_arm.sh / start_stage1.sh (needs $H = this folder). REMOVE WHEN: the native-opt-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS (native image -O level / -march).
# One Python tree (the published dev1 wheel, unzipped), five native images: the arms differ ONLY in the libarcadedb.so that ARCADEDB_NATIVE_LIB points at (lib.py: library_path(); the jvector Highway library sits next to it).
#   A  shipped image of the dev1 wheel: -O2 -march=compatibility (CI build)     B  -O3 -march=compatibility     C  -O2 -march=x86-64-v3     D  -O3 -march=x86-64-v3
#   Z  the A/A control = a LOCAL rebuild of the shipped recipe (-O2 -march=compatibility) on this machine: if it is byte-identical to A it is a pure A/A, if not it also controls the build host (README: Arms).
BASE=$HOME/build-scratch/native-opt-ab-e353330c5c          # re-pin 2026-10-30 (the old BASE native-opt-ab holds the 26.10.2.dev1 images and stays)
WHEEL_DEV1=$HOME/build-scratch/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # re-pin 2026-10-30: the local native wheel (bindings 4d012f3114, engine e353330c5c); the variable keeps its old name for prep.sh
WANT_SHA=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e                      # the local arcadedb 26.11.1.dev0 native wheel (native-e353330c5c/dist)
WANT_TREE=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4                     # find . -type f (no .pyc) | sort | sha256sum | sha256sum, of the unzipped wheel
SHIPPED_LIB_SHA=2c5acde00d331cad6882c690ff10d419e464e70257bb99ebd8e975b9d8dd304c              # arcadedb/_native/libarcadedb.so inside that wheel (= native-e353330c5c/lib/libarcadedb.so, checked by its 04-verify.sh)
SHIPPED_JV_SHA=323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33                # libjvector-x86_64.so inside it
SOURCE_COMMIT=4d012f3114be66be1503898eab3a4f064ca54e9e                                         # _build_info.py SOURCE_COMMIT of the dev1 wheel: the Java glue and native-spike the images are built from
WT=$HOME/build-scratch/wt-native-opt-e353330c5c                                                           # own detached worktree at SOURCE_COMMIT (build_arm.sh creates it from wt-native-preview)
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1                  # GraalVM CE 25.4.4.1.1 (GFTC-free)
TREE=$BASE/x/dev1; IMG=$BASE/img; WORK=$BASE/work
PYV=3.12; NP=2.5.4                                                                             # numpy in the uv cache (the other native studies run offline)
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"                  # GraalVM's default max heap (80% of RAM) written as an explicit flag, so a run under quiet_build's scope and a night run are the same; no -Xms
PROG=$H/opt_ab.py
ARMS_ALL=ABCZ       # 2026-10-30: arm D (-O3 + v3) dropped before any timed run (README amendment 2); arm B (-O3 compat) restored on the user's question (amendment 3)
arm_flags() { case $1 in A|Z) echo "-O2 compatibility";; B) echo "-O3 compatibility";; C) echo "-O2 x86-64-v3";; D) echo "-O3 x86-64-v3";; esac; }   # "<native.opt> <march>"
# arm_img ARM -> directory with the arm's libarcadedb.so (+ libjvector). A_FROM=Z (a new OUT directory): arm A is the local rebuild and Z the shipped image (the remedy when Z/A fails and the two binaries differ).
# DRY_SHIPPED_ONLY=1 (dry runs, no image is built yet): every arm runs the shipped image, which proves the plumbing only.
arm_img() { [ -n "${DRY_SHIPPED_ONLY:-}" ] && { echo "$IMG/A"; return; }; case "${A_FROM:-A}:$1" in Z:A) echo "$IMG/Z";; Z:Z) echo "$IMG/A";; *) echo "$IMG/$1";; esac; }
# active_arms -> the arm string: ARMS_OVERRIDE, else $ARMS_ALL (ABCZ since 2026-10-30; was ABCDZ) minus the -O3 arms that the build log showed to be a no-op (img/<arm>/NOOP: README rule N)
active_arms() { local a o=""; if [ -n "${ARMS_OVERRIDE:-}" ]; then echo "$ARMS_OVERRIDE"; return; fi; for a in $(echo $ARMS_ALL | grep -o .); do [ -e "$IMG/$a/NOOP" ] || o="$o$a"; done; echo "$o"; }
