#!/usr/bin/env bash
# Value round-trip probe on the native wheel and the JVM wheel, then compare.out. See README.md.
# Exit 0 when both runs printed every cell id (PLAN == DONE == distinct cell ids, same ids on both builds), 1 otherwise.
set -u

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
NATIVE_WHEEL=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
BASE="$HOME/build-scratch/native-parity-values-20261101"

fail=0
for w in "$NATIVE_WHEEL" "$JVM_WHEEL"; do
  [ -f "$w" ] || { echo "missing wheel: $w" >&2; exit 1; }
done
mkdir -p "$BASE" || exit 1

run_kind() {
  local kind=$1 wheel=$2 wd="$BASE/$1"
  # a work dir that exists is never reused (the probe refuses an existing database): take a new name
  [ -e "$wd" ] && wd="$BASE/$kind.$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$wd" || return 1
  echo "[$(date +%T)] $kind: wheel=$wheel workdir=$wd"
  uv run --no-project --python 3.12 --with "$wheel" --with numpy --with pandas --with pyarrow \
    python -I "$HERE/probe.py" "$wd" > "$HERE/$kind.out" 2> "$HERE/$kind.err"
  local rc=$?
  echo "[$(date +%T)] $kind: exit $rc"
  return $rc
}

ids_of() { awk '$1=="VAL" && $2!="backend" && $2 !~ /^info\// {print $2}' "$1" | sort -u; }

check_kind() {
  local kind=$1 f="$HERE/$1.out" plan donen ids first
  first=$(head -n 1 "$f" 2>/dev/null)
  case "$first" in
    "VAL backend "*) ;;
    *) echo "$kind: first line is not 'VAL backend ...': $first" >&2; return 1 ;;
  esac
  plan=$(awk '$1=="PLAN"{print $2}' "$f" | head -n 1)
  donen=$(awk '$1=="DONE"{print $2}' "$f" | tail -n 1)
  ids=$(ids_of "$f" | wc -l)
  echo "$kind: backend=[${first#VAL backend }] plan=${plan:-none} done=${donen:-none} distinct_cells=$ids"
  [ -n "$plan" ] && [ "$plan" = "${donen:-x}" ] && [ "$plan" = "$ids" ] || { echo "$kind: not every cell id was printed" >&2; return 1; }
}

run_kind native "$NATIVE_WHEEL" || fail=1
run_kind jvm "$JVM_WHEEL" || fail=1

check_kind native || fail=1
check_kind jvm || fail=1

if ! diff <(ids_of "$HERE/native.out") <(ids_of "$HERE/jvm.out") > "$HERE/ids.diff"; then
  echo "the two builds printed different cell ids (see ids.diff)" >&2
  fail=1
fi

uv run --no-project --python 3.12 python -I "$HERE/compare.py" "$HERE/native.out" "$HERE/jvm.out" "$HERE/compare.out" || fail=1

exit "$fail"
