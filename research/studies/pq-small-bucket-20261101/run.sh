#!/usr/bin/env bash
# PRODUCT quantization on buckets below, at and above pq_clusters: native wheel (guard sees the whole type) and JVM wheel
# (guard per bucket, plus a bypass mode that lets the engine decide). Untimed job. Exit 0 when every cell printed a line.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${HOME}/build-scratch/pq-small-bucket-20261101"
NATIVE_WHEEL=$BUILD_SCRATCH/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl

run_kind() {
  # run_kind <kind> <wheel> <modes> <out file>
  local kind="$1" wheel="$2" modes="$3" out="$4" work="${ROOT}/${1}"
  [ -f "$wheel" ] || { echo "run.sh: wheel not found: $wheel" >&2; return 1; }
  case "$work" in "${ROOT}"/native|"${ROOT}"/jvm) ;; *) echo "run.sh: refusing workdir $work" >&2; return 1 ;; esac
  rm -rf "$work" && mkdir -p "$work" || return 1
  echo "run.sh: $kind start $(date -Is)"
  uv run --no-project --python 3.12 --with "$wheel" --with numpy python -I "${HERE}/probe.py" "$work" "$modes" > "$out" 2> "${out%.out}.err"
  echo "run.sh: $kind exit $? $(date -Is)"
}

mkdir -p "$ROOT" || exit 1
run_kind native "$NATIVE_WHEEL" guard "${HERE}/native.out"
run_kind jvm "$JVM_WHEEL" guard,bypass "${HERE}/jvm.out"

uv run --no-project --python 3.12 python -I "${HERE}/summary.py" "${HERE}/native.out" "${HERE}/jvm.out" > "${HERE}/summary.out"
rc=$?
cat "${HERE}/summary.out"
exit "$rc"
