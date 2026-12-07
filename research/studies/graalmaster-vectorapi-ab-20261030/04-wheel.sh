#!/usr/bin/env bash
# Step 4: package the wheel as $N/03-wheel.sh does (native/wheel/build_wheel.py on host Python 3.12 via uv, then auditwheel, twine --strict, name/version) from the
# image of step 3. Same engine e353330c5c, same bindings 4d012f3114, same wheel version as the reference wheel; only libarcadedb.so differs.
# CAVEAT: build_wheel.py writes the fixed label NATIVE_IMAGE = "GraalVM CE 25.4.4.1.1, -O2, ..." into the wheel's _build_info.py; for this wheel the label is WRONG (the
# toolchain is the master build of step 2). The checkout is not patched (measurement only); NOT-FOR-RELEASE.txt records it and 05 prints both labels.
# Queue: MEASURE 0, light (no native-image): NEED_GB 2, JOB_MEM_GB 4. Output: $DIST/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
variant_init; need_done "03-$VARIANT"
check_trees
[ -f "$LIBD/build.done" ] && [ -f "$LIBD/libarcadedb.so" ] || { echo "no native image" >&2; exit 1; }
rm -rf "$WHLD" "$DIST" "$REC/NOTICES-CHECK-SKIPPED.txt" "$B/04-$VARIANT.done"
mkdir -p "$DIST"
cat > "$B/NOT-FOR-RELEASE.txt" <<EOF
Measurement-only wheel: libarcadedb.so built by GraalVM CE from oracle/graal $GRAAL_SHA (the #14786 merge, unreleased), labsjdk $JDK_TAG, WITHOUT -H:-VectorAPISupport.
Its _build_info NATIVE_IMAGE label still says "GraalVM CE 25.4.4.1.1" (fixed text in native/wheel/build_wheel.py); that label is wrong for this wheel. Never upload it.
EOF
# GraalVM CE release packaging installs vm/LICENSE_GRAALVM_CE as LICENSE.txt and vm/THIRD_PARTY_LICENSE_CE.txt as THIRD_PARTY_LICENSE.txt; an mx
# source home has neither and build_wheel.py copies both (2026-10-31): taken from the pinned checkout, the same texts a release ships
for pair in "LICENSE_GRAALVM_CE:LICENSE.txt" "THIRD_PARTY_LICENSE_CE.txt:THIRD_PARTY_LICENSE.txt"; do
  [ -e "$G/${pair#*:}" ] || cp "$B/src/graal/vm/${pair%%:*}" "$G/${pair#*:}" || { echo "licence text ${pair%%:*} missing in $B/src/graal/vm" >&2; exit 1; }
done
cd "$BWT"
build() { uv run --no-project --python 3.12 python native/wheel/build_wheel.py --lib-dir "$LIBD" --version "$WHEEL_VER" --engine "$ENGINE_VER" --march "$MARCH" \
  --graalvm-home "$G" --m2-repo "$M2" --notices-out "$REC/THIRD_PARTY_NOTICES.generated.md" --out "$WHLD" "$@"; }
if ! build > "$B/logs/04-wheel-$VARIANT.log" 2>&1; then
  tail -n 30 "$B/logs/04-wheel-$VARIANT.log" >&2
  grep -q "THIRD_PARTY_NOTICES.md is out of date" "$B/logs/04-wheel-$VARIANT.log" || { echo "wheel build failed for a reason other than the notices check" >&2; exit 1; }
  echo "notices check failed for engine $ENGINE_VER: wheel built with --skip-notices-check (generated notices in $B/record)" | tee "$REC/NOTICES-CHECK-SKIPPED.txt"
  build --skip-notices-check > "$B/logs/04-wheel-skipnotices-$VARIANT.log" 2>&1 || { tail -n 30 "$B/logs/04-wheel-skipnotices-$VARIANT.log" >&2; exit 1; }
fi
[ -z "$(git -C "$BWT" status --porcelain --untracked-files=no)" ] || { echo "the wheel build changed tracked files of $BWT" >&2; exit 1; }
shopt -s nullglob
wheels=("$WHLD"/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel, got ${#wheels[@]}" >&2; exit 1; }
cp "${wheels[0]}" "$DIST/"
w="$DIST/$(basename "${wheels[0]}")"
uvx auditwheel show "$w" | tee "$REC/auditwheel.txt"
tr -s '[:space:]' ' ' < "$REC/auditwheel.txt" > "$REC/auditwheel.flat"
grep -F 'consistent with the following platform tag' "$REC/auditwheel.flat"
if [ "$VARIANT" = compat ] && grep -Eiq 'instruction set|x86_64_v[0-9]' "$REC/auditwheel.flat"; then echo "auditwheel reports an ISA warning" >&2; exit 1; fi
uvx twine check --strict "$w"
uv run --no-project --python 3.12 --with packaging python -I -c '
import sys
from packaging.utils import parse_wheel_filename
n, v, _b, t = parse_wheel_filename(sys.argv[1].rsplit("/", 1)[-1])
assert str(n) == "arcadedb" and str(v) == sys.argv[2], (n, v)
assert any("manylinux_2_28_x86_64" in str(x) for x in t), t
print("wheel", n, v, sorted(map(str, t)))' "$w" "$WHEEL_VER"
(cd "$DIST" && sha256sum ./*.whl) | tee "$REC/wheel.sha256"
echo "wheel done: $w" | tee "$B/04-$VARIANT.done"
