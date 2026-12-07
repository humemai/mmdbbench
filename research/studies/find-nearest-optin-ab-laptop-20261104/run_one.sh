#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. run_one.sh ARM UNIT: ONE fresh process of fnn.py (ARM A and Z = tree A: the unzipped main CI wheel + PR #203's schema_objects.py; B = tree B: tree A + PR #204's new-head records.py, schema_objects.py, vector.py;
# UNIT = <dim>-<form>, e.g. 1536-opt_id), PYTHONPATH on the arm's tree in one uv environment that holds only numpy (`uv run --no-project --offline --python 3.12 --with numpy==2.5.4`), plain `python` (never `python -I`: isolated mode ignores PYTHONPATH), pinned to $CPUS (default 6,7).
# Before the process it checks the tree on disk (every file of the arm's tree that an overlay or MAINFILES pins has its sha256, libarcadedb.so is SO_SHA) and prints `INFO tree <path> ...` with those sha256 values; fnn.py then prints INFO (with the arcadedb path it imported), PROOF, DIGEST, RESULT and CHECK lines.
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on cores 6,7 this script refuses without it (exit 4). Env: CPUS, SCALE, EXTRA_NATIVE (dry runs only, refused on 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock, night_take): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_NATIVE:-}" ] && { echo "run_one.sh: EXTRA_NATIVE is for dry runs only: refusing on cores 6,7" >&2; exit 4; }
case $ARM in A|Z) TREE=$TREE_A; SIDE=a;; B) TREE=$TREE_B; SIDE=b;; *) echo "arm A|B|Z" >&2; exit 2;; esac
DIM=${UNIT%%-*}; FORM=${UNIT#*-}; case " $UNITS " in *" $UNIT "*) ;; *) echo "unit $UNIT is not a unit of this study" >&2; exit 2;; esac
[ -d "$DBDIR/native$DIM" ] || { echo "run_one.sh: database $DBDIR/native$DIM missing (built by ../vecparam-107-ab-laptop-20261028/build_dbs.sh)" >&2; exit 3; }
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
SUMS=""
# every file the pins name must be the pinned one in the arm's tree: overlay files of this side, and (arm A) the wheel's own copies of the files overlay a does not replace
while read -r o f h; do [ "$o" = "$SIDE" ] || continue; g=$(sha "$TREE/arcadedb/$f"); [ "$g" = "$h" ] || { echo "run_one.sh: tree $TREE $f is not the overlay $o file: refusing" >&2; exit 3; }; SUMS="$SUMS $f=${g:0:16}"; done <<< "$OVERLAYS"
if [ $SIDE = a ]; then
  while read -r f h; do case "$OVERLAYS" in *"a $f "*) continue;; esac; g=$(sha "$TREE/arcadedb/$f"); [ "$g" = "$h" ] || { echo "run_one.sh: tree A $f is not main's pinned copy: refusing" >&2; exit 3; }; SUMS="$SUMS $f=${g:0:16}"; done <<< "$MAINFILES"
fi
[ "$(sha "$TREE/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "run_one.sh: libarcadedb.so of $TREE is not SO_SHA: refusing" >&2; exit 3; }
echo "INFO tree $TREE arm $ARM overlay $SIDE so ${SO_SHA:0:16} sha256$SUMS"
HE=(ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}")
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${HE[@]}" ARCADEDB_BACKEND=native PYTHONPATH="$TREE" FNN_DB="$DBDIR/native$DIM" FNN_DATA="$FNN_DATA" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$PROG" "$DIM" "$FORM" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO |DIGEST|PROOF)|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
