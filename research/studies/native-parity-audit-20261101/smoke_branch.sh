#!/usr/bin/env bash
# REMOVE WHEN: the 2026-11-01 native parity branches are merged. smoke_branch.sh NAME WORKTREE -- TEST... : runs the given pytest node ids of a fix branch
# against the wheels of main dd45b53947 (the pre-fix code for every branch cut from main) and checks the expectation set by env:
#   NATIVE_MUST_FAIL / JVM_MUST_FAIL: space-separated substrings of node ids that must FAIL on that build (default none);
#   NATIVE_MAY_FAIL / JVM_MAY_FAIL: substrings that may fail; every other test must PASS on both builds.
# Writes smoke-NAME.out with the per-build PASSED/FAILED lists and SMOKE OK or SMOKE UNEXPECTED. Untimed, a MEASURE-QUEUE line.
set -u
NAME=$1; WT=$2; shift 2; [ "${1:-}" = -- ] && shift
H=$(cd "$(dirname "$0")" && pwd); O="$H/smoke-$NAME.out"
NATIVE=${NATIVE:-$BUILD_SCRATCH/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
JVM=${JVM:-$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
cd "$WT" || exit 2
echo "branch $(git rev-parse --short HEAD) in $WT, dirty files: $(git status --porcelain | wc -l)" > "$O"
ok=1
for k in native jvm; do
  w=$NATIVE; must=${NATIVE_MUST_FAIL:-}; may=${NATIVE_MAY_FAIL:-}
  [ $k = jvm ] && { w=$JVM; must=${JVM_MUST_FAIL:-}; may=${JVM_MAY_FAIL:-}; }
  log="$H/smoke-$NAME-$k.log"
  uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy --with pandas --with pyarrow --with jpype1 python -m pytest "$@" -p no:cacheprovider -q -rA > "$log" 2>&1
  echo "== $k rc=$?" >> "$O"
  grep -E "^(PASSED|FAILED|ERROR) " "$log" | cut -c1-220 | sed 's/^/  /' >> "$O"
  n=$(grep -c -E "^(PASSED|FAILED|ERROR) " "$log"); [ "$n" -gt 0 ] || { echo "  no test result lines" >> "$O"; ok=0; }
  for m in $must; do grep -E "^FAILED " "$log" | grep -q -F -- "$m" || { echo "  EXPECTED FAIL did not fail: $m" >> "$O"; ok=0; }; done
  while read -r line; do
    id=${line#* }; allowed=0
    for m in $must $may; do case "$id" in *"$m"*) allowed=1;; esac; done
    [ $allowed = 1 ] || { echo "  UNEXPECTED: $line" >> "$O"; ok=0; }
  done < <(grep -E "^(FAILED|ERROR) " "$log" | cut -d' ' -f1,2)
done
[ $ok = 1 ] && { echo "SMOKE OK" >> "$O"; exit 0; }
echo "SMOKE UNEXPECTED" >> "$O"; exit 1
