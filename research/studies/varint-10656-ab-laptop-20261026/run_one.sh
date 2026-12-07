#!/usr/bin/env bash
# run_one.sh FAM ARM OUTBASE: one VarintWall run in a container (run1.sh of the regression sweep). Only run_ab.sh calls it with cores 6,7: it holds the shared timed lock (night_lib.sh night_take) and passes night_arm_gate first.
# Writes OUTBASE.txt (stdout of the program, run1.sh's header first), OUTBASE.raw, OUTBASE.stderr. Env: CPUS (default 6,7), CS_FROM_RUN_AB (required for 6,7), TMO, GATE_WAIT.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
CPUS=${CPUS:-6,7}
case "$CPUS" in 6,7|6-7) [ -n "${CS_FROM_RUN_AB:-}" ] || { echo "run_one.sh: refusing cores 6,7 outside run_ab.sh (no night_lib.sh lock)"; exit 3; };; esac
fam=$1; arm=$2; ob=$3
# shellcheck disable=SC2086
export CORES=$CPUS NICE=0 XMX MEM TMO=${TMO:-3000} GATE_WAIT=${GATE_WAIT:-1800} JVMFLAGS="$(fam_flags "$fam")" DATADIR="$TPL" NODB=1
exec "$RUN1" "$H/VarintWall.java" "$(arm_lib "$arm")" "$(fam_jdk "$fam")" "$ob" run /data/db /w/disk "$ND" "$NV" "$DEG" $REPS
