#!/usr/bin/env bash
# Step 3: package the wheel as the "Build the wheel" step of test-native.yml does (native/wheel/build_wheel.py on host Python 3.12 via uv),
# then the workflow's wheel gates: auditwheel show, twine check --strict, wheel name/version. Output: $B/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
# THIRD_PARTY_NOTICES.md is checked against the new classpath exactly as in CI; if the check fails (a dependency of the snapshot moved) the wheel is
# built once more with --skip-notices-check and NOTICES-CHECK-SKIPPED.txt says so (the notices are licence metadata, not a measured property).
# Queue: MEASURE 0, light (no native-image): NEED_GB 2, JOB_MEM_GB 4.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh
check_trees
[ -f "$B/02.done" ] && [ -f "$B/lib/build.done" ] && [ -f "$B/lib/libarcadedb.so" ] || { echo "no native image (02-native-image.sh did not finish)" >&2; exit 1; }
rm -rf "$B/wheel" "$B/dist" "$B/NOTICES-CHECK-SKIPPED.txt"
mkdir -p "$B/record" "$B/dist" "$B/logs"
cd "$NWT"
build() { uv run --no-project --python 3.12 python native/wheel/build_wheel.py --lib-dir "$B/lib" --version "$WHEEL_VER" --engine "$ENGINE_VER" \
  --graalvm-home "$G" --m2-repo "$M2" --notices-out "$B/record/THIRD_PARTY_NOTICES.generated.md" --out "$B/wheel" "$@"; }
if ! build > "$B/logs/03-wheel.log" 2>&1; then
  tail -n 30 "$B/logs/03-wheel.log" >&2
  grep -q "THIRD_PARTY_NOTICES.md is out of date" "$B/logs/03-wheel.log" || { echo "wheel build failed for a reason other than the notices check" >&2; exit 1; }
  echo "notices check failed for engine $ENGINE_VER: wheel built with --skip-notices-check (generated notices in $B/record)" | tee "$B/NOTICES-CHECK-SKIPPED.txt"
  build --skip-notices-check > "$B/logs/03-wheel-skipnotices.log" 2>&1 || { tail -n 30 "$B/logs/03-wheel-skipnotices.log" >&2; exit 1; }
fi
shopt -s nullglob
wheels=("$B"/wheel/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel, got ${#wheels[@]}" >&2; exit 1; }
cp "${wheels[0]}" "$B/dist/"
w="$B/dist/$(basename "${wheels[0]}")"
uvx auditwheel show "$w" | tee "$B/record/auditwheel.txt"
tr -s '[:space:]' ' ' < "$B/record/auditwheel.txt" > "$B/record/auditwheel.flat"
grep -F 'consistent with the following platform tag' "$B/record/auditwheel.flat"
if grep -Eiq 'instruction set|x86_64_v[0-9]' "$B/record/auditwheel.flat"; then echo "auditwheel reports an ISA warning" >&2; exit 1; fi
uvx twine check --strict "$w"
uv run --no-project --python 3.12 --with packaging python -I -c '
import sys
from packaging.utils import parse_wheel_filename
n, v, _b, t = parse_wheel_filename(sys.argv[1].rsplit("/", 1)[-1])
assert str(n) == "arcadedb" and str(v) == sys.argv[2], (n, v)
assert any("manylinux_2_28_x86_64" in str(x) for x in t), t
print("wheel", n, v, sorted(map(str, t)))' "$w" "$WHEEL_VER"
(cd "$B/dist" && sha256sum ./*.whl) | tee "$B/record/wheel.sha256"
echo "wheel done: $w" | tee "$B/03.done"
