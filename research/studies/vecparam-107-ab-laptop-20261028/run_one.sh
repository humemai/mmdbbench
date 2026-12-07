#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. run_one.sh ARM UNIT: ONE fresh process of vp.py (ARM A = base wheel 40ce107, B = PR #107 head wheel; UNIT = <jvm|native><1536|256>-<form>, e.g. jvm1536-pos_list),
# run in the arm's own uv project (`uv run --frozen --offline --project projects/<kind>-<base|head>`), pinned to $CPUS (default 6,7). stdout = RESULT/CHECK/INFO/DIGEST/PROOF lines.
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on cores 6,7 this script refuses without it (exit 4). Env: CPUS, SCALE, EXTRA_JVM, EXTRA_NATIVE (dry runs only, refused on 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock, night_take): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && { [ -n "${EXTRA_JVM:-}" ] || [ -n "${EXTRA_NATIVE:-}" ]; } && { echo "run_one.sh: EXTRA_JVM/EXTRA_NATIVE are for dry runs only: refusing on cores 6,7" >&2; exit 4; }
case $ARM in A) SIDE=base;; B) SIDE=head;; *) echo "arm A|B" >&2; exit 2;; esac
KIND=${UNIT%%[0-9]*}; REST=${UNIT#"$KIND"}; DIM=${REST%%-*}; FORM=${REST#*-}
case $KIND in jvm) [ -n "${EXTRA_JVM:-}" ] && HE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM") || HE=(FNK_X=1);; native) HE=(ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}");; *) echo "bad unit $UNIT" >&2; exit 2;; esac
[ -d "$DBDIR/$KIND$DIM" ] || { echo "run_one.sh: database $DBDIR/$KIND$DIM missing (build_dbs.sh)" >&2; exit 3; }
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${HE[@]}" UV_PROJECT_ENVIRONMENT="$VENV/$KIND-$SIDE" VP_DB="$DBDIR/$KIND$DIM" VP_DATA="$VP_DATA" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --frozen --offline --project "$PROJ/$KIND-$SIDE" python -I "$PROG" "$KIND" "$DIM" "$FORM" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO |DIGEST|PROOF)|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
