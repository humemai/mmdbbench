#!/usr/bin/env bash
# Step 4: verify the built wheel. Fails loudly unless: package version, backend native, SOURCE_COMMIT = arcadedb-python 4d012f3114..., ENGINE_VERSION =
# 26.11.1-SNAPSHOT, and the engine resource linked into libarcadedb.so says buildNumber = e353330c5c802419c58aa6590c0ac45a997caa51 (and no other).
# Then the workflow's smoke (scripts/smoke_wheel.py) on the host and in the manylinux_2_28 container (glibc 2.28, --no-index). Prints one VERIFY line.
# Queue: MEASURE 0, light: NEED_GB 2, JOB_MEM_GB 4.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh
[ -f "$B/03.done" ] || { echo "no wheel (03-wheel.sh did not finish)" >&2; exit 1; }
shopt -s nullglob
wheels=("$B"/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel in $B/dist" >&2; exit 1; }
w="${wheels[0]}"
X="$B/verify-unzip"
rm -rf "$X" && mkdir -p "$X" && unzip -q "$w" 'arcadedb/_native/libarcadedb.so' -d "$X"
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$X/arcadedb/_native/libarcadedb.so" | sort -u > "$B/logs/04-buildnumber.txt"
cat "$B/logs/04-buildnumber.txt"
[ "$(cat "$B/logs/04-buildnumber.txt")" = "buildNumber = $WANT_ENGINE" ] || { echo "VERIFY FAILED: the library does not carry exactly engine $WANT_ENGINE" >&2; exit 1; }
cmp "$X/arcadedb/_native/libarcadedb.so" "$B/lib/libarcadedb.so" || { echo "VERIFY FAILED: wheel library differs from $B/lib/libarcadedb.so" >&2; exit 1; }
cd "$B"
uv run --no-project --python 3.12 --with "$w" python -I -c '
import sys, arcadedb
want_py, want_eng, want_ver, want_commit = sys.argv[1:5]
print("package", arcadedb.__version__, "backend", arcadedb.__backend__)
print("SOURCE_COMMIT", arcadedb.SOURCE_COMMIT)
print("ENGINE_VERSION", arcadedb.ENGINE_VERSION)
print("NATIVE_IMAGE", arcadedb.NATIVE_IMAGE)
assert arcadedb.__backend__ == "native", arcadedb.__backend__
assert arcadedb.__version__ == want_ver, arcadedb.__version__
assert arcadedb.SOURCE_COMMIT.startswith(want_py), arcadedb.SOURCE_COMMIT
assert arcadedb.ENGINE_VERSION == want_eng, arcadedb.ENGINE_VERSION
print("VERIFY python ok: engine library buildNumber checked above =", want_commit)' "$WANT_PY" "$ENGINE_VER" "$WHEEL_VER" "$WANT_ENGINE"
uv run --no-project --python 3.12 --with "$w" python -I "$NWT/scripts/smoke_wheel.py"
docker run --rm -e UV_PYTHON_DOWNLOADS=never -v "$(command -v uv):/usr/local/bin/uv:ro" -v "$B/dist:/wheel:ro" -v "$NWT/scripts/smoke_wheel.py:/smoke_wheel.py:ro" "$IMAGE" bash -euo pipefail -c '
  ldd --version | sed -n 1p
  cd /tmp
  uv run --no-project --no-index --python /opt/python/cp312-cp312/bin/python --with /wheel/*.whl python /smoke_wheel.py'
echo "VERIFY OK: $(basename "$w") engine $WANT_ENGINE bindings $WANT_PY" | tee "$B/04.done"
