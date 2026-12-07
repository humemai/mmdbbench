#!/usr/bin/env bash
# Step 3 (native): package the wheel as the "Build the wheel" step of test-native.yml does (native/wheel/build_wheel.py on host Python 3.12 via uv), then the workflow's
# wheel gates: auditwheel show, twine check --strict, wheel name/version. GIT_DIR=$N/commit.git makes build_wheel.py's `git rev-parse HEAD` return dd45b53947 (the source tree is a
# git archive without .git). Output: $N/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
# THIRD_PARTY_NOTICES.md is checked against the new classpath exactly as in CI; if the check fails (a dependency of the snapshot moved) the wheel is built once more with
# --skip-notices-check and NOTICES-CHECK-SKIPPED.txt says so (the notices are licence metadata, not a measured property).
# Queue: MEASURE 0, light (no native-image): NEED_GB 2, JOB_MEM_GB 4. Refuses to start when $N/03.done exists.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101/common.sh
[ ! -e "$N/03.done" ] || { echo "$N/03.done exists: this step already ran (move $N/dist, $N/wheel and $N/03.done away on purpose to redo it)" >&2; exit 1; }
check_trees
[ -f "$N/02.done" ] && [ -f "$N/lib/build.done" ] && [ -f "$N/lib/libarcadedb.so" ] || { echo "no native image (02-native-image.sh did not finish)" >&2; exit 1; }
rm -rf "$N/wheel" "$N/dist" "$N/NOTICES-CHECK-SKIPPED.txt"
mkdir -p "$N/record" "$N/dist" "$N/logs"
cd "$N/src"
build() { GIT_DIR="$N/commit.git" uv run --no-project --python 3.12 python native/wheel/build_wheel.py --lib-dir "$N/lib" --version "$WHEEL_VER" --engine "$ENGINE_VER" \
  --graalvm-home "$G" --m2-repo "$M2" --notices-out "$N/record/THIRD_PARTY_NOTICES.generated.md" --out "$N/wheel" "$@"; }
if ! build > "$N/logs/03-wheel.log" 2>&1; then
  tail -n 30 "$N/logs/03-wheel.log" >&2
  grep -q "THIRD_PARTY_NOTICES.md is out of date" "$N/logs/03-wheel.log" || { echo "wheel build failed for a reason other than the notices check" >&2; exit 1; }
  echo "notices check failed for engine $ENGINE_VER: wheel built with --skip-notices-check (generated notices in $N/record)" | tee "$N/NOTICES-CHECK-SKIPPED.txt"
  build --skip-notices-check > "$N/logs/03-wheel-skipnotices.log" 2>&1 || { tail -n 30 "$N/logs/03-wheel-skipnotices.log" >&2; exit 1; }
fi
shopt -s nullglob
wheels=("$N"/wheel/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel, got ${#wheels[@]}" >&2; exit 1; }
cp "${wheels[0]}" "$N/dist/"
w="$N/dist/$(basename "${wheels[0]}")"
[ "$(basename "$w")" = "$WHEEL_N" ] || { echo "unexpected wheel name $(basename "$w")" >&2; exit 1; }
uvx auditwheel show "$w" | tee "$N/record/auditwheel.txt"
tr -s '[:space:]' ' ' < "$N/record/auditwheel.txt" > "$N/record/auditwheel.flat"
grep -F 'consistent with the following platform tag' "$N/record/auditwheel.flat"
if grep -Eiq 'instruction set|x86_64_v[0-9]' "$N/record/auditwheel.flat"; then echo "auditwheel reports an ISA warning" >&2; exit 1; fi
uvx twine check --strict "$w"
uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel_name.py" "$w" arcadedb "$WHEEL_VER"
(cd "$N/dist" && sha256sum ./*.whl) | tee "$N/record/wheel.sha256"
echo "wheel done: $w" | tee "$N/03.done"
