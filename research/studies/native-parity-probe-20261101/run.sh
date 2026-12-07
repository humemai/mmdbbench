#!/usr/bin/env bash
# Native vs JVM parity probe: runs probe.py on the pre-fix native wheel and on the JVM wheel, then compares.
# Untimed job (queue it as parity-probe); exits 0 when both runs printed every PROBE id, 1 otherwise.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${HOME}/build-scratch/native-parity-probe-20261101"
NATIVE_WHEEL=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl

run_kind() {
  # run_kind <kind> <wheel> <out file>
  local kind="$1" wheel="$2" out="$3" work="${ROOT}/${1}"
  [ -f "$wheel" ] || { echo "run.sh: wheel not found: $wheel" >&2; return 1; }
  case "$work" in "${ROOT}"/native|"${ROOT}"/jvm) ;; *) echo "run.sh: refusing workdir $work" >&2; return 1 ;; esac
  rm -rf "$work" && mkdir -p "$work" || return 1
  echo "run.sh: $kind start $(date -Is)"
  uv run --no-project --python 3.12 --with "$wheel" --with numpy python -I "${HERE}/probe.py" "$work" > "$out" 2> "${out%.out}.err"
  echo "run.sh: $kind exit $? $(date -Is)"
}

mkdir -p "$ROOT" || exit 1
run_kind native "$NATIVE_WHEEL" "${HERE}/native.out"
run_kind jvm "$JVM_WHEEL" "${HERE}/jvm.out"

uv run --no-project --python 3.12 python -I "${HERE}/compare.py" "${HERE}/native.out" "${HERE}/jvm.out" > "${HERE}/compare.out"
rc=$?
cat "${HERE}/compare.out"
exit "$rc"
