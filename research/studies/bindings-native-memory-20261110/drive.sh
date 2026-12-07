#!/usr/bin/env bash
# REMOVE WHEN: the native-memory fix of #333 and #335 is merged (README.md in this folder).
# drive.sh OUTDIR REPS "ARM=TREE ARM=TREE ..." "SHAPES": every shape, REP-MAJOR, the arm order rotated by the repetition; each cell is one
# run.sh process started through tools/quiet_build.sh on cores 12-15 (NEED_GB=6 JOB_MEM_GB=8). Rep 0 is the GC-log cell: the same shape with
# -XX:+PrintGC in the isolate options (the log goes to <cell>.err), run once per arm and shape in addition to the REPS clean cells.
# MP_CPUS (default 12-15; 12-13 or 14-15 give a 2-cpu process like the timed pair of the glue study), MP_NO_GC_CELLS=1 skips rep 0.
# A cell that fails is reported and the drive goes on; the exit status is the number of failed cells (capped at 99).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?outdir}; REPS=${2:?reps}; ARMS=${3:?arms}; SHAPES=${4:?shapes}
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export TMPDIR=$HOME/build-scratch/tmp
read -r -a arms <<< "$ARMS"
failed=0
rotate() { local -a l; read -r -a l <<< "$1"; local n=${#l[@]} k=$(( ($2 - 1) % ${#l[@]} )) i out=(); for ((i = 0; i < n; i++)); do out+=("${l[$(( (i + k) % n ))]}"); done; echo "${out[*]}"; }
cell() { # cell ARM=TREE SHAPE REP EXTRA
  local arm=${1%%=*} tree=${1#*=}
  MP_ISOLATE_EXTRA="$4" NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS="${MP_CPUS:-12-15}" bash "$QB" bash "$HERE/run.sh" "$arm" "$tree" "$2" "$3" "$OUT" || { echo "drive.sh: cell $arm $2 r$3 failed" >&2; failed=$((failed + 1)); }
}
mkdir -p "$OUT"
[ "${MP_NO_GC_CELLS:-0}" = 1 ] || for shape in $SHAPES; do for a in $(rotate "${arms[*]}" 1); do cell "$a" "$shape" 0 "-XX:+PrintGC"; done; done
for rep in $(seq 1 "$REPS"); do
  for shape in $SHAPES; do
    for a in $(rotate "${arms[*]}" "$rep"); do cell "$a" "$shape" "$rep" ""; done
  done
done
echo "drive.sh: done $(date -Is), failed cells: $failed"
[ "$failed" -lt 99 ] && exit "$failed" || exit 99
