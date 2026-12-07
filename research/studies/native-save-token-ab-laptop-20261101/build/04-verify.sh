#!/usr/bin/env bash
# Step 4 (native): verify the built wheel. Fails loudly unless: the wheel's libarcadedb.so carries exactly engine e353330c5c (the engine resource linked into the image says
# buildNumber = e353330c5c802419c58aa6590c0ac45a997caa51 and no other) and is the library of step 2, and, in a throwaway `uv run --no-project --with <wheel>` environment:
# package version, backend native, SOURCE_COMMIT = arcadedb-python 8e11677ed78a959f02437145fc7d1eb43e17e93a, ENGINE_VERSION = 26.11.1-SNAPSHOT, NATIVE_IMAGE names -O3; and
# the native-image run of step 2 had -O3 (logs/02-optflags.txt). Then the workflow's smoke (scripts/smoke_wheel.py) on the host and in the manylinux_2_28 container (glibc 2.28,
# --no-index). Writes $N/04.done (one VERIFY OK line) only when all of it holds.
# Also: the new C entry point arcadedb_n_rec is in the library, and every arcadedb/_native/*.py of the wheel is byte-identical to the git archive (the fix is there).
# Queue: MEASURE 0, light: NEED_GB 2, JOB_MEM_GB 4. Refuses to start when $N/04.done exists.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-save-token-ab-laptop-20261101/build/common.sh
[ ! -e "$N/04.done" ] || { echo "$N/04.done exists: this step already ran (move it away on purpose to redo it)" >&2; exit 1; }
[ -f "$N/03.done" ] || { echo "no wheel (03-wheel.sh did not finish)" >&2; exit 1; }
[ "$(sed 's/^[^:]*: //' "$N/logs/02-optflags.txt")" = "-O3 " ] || { echo "VERIFY FAILED: logs/02-optflags.txt does not say -O3: $(cat "$N/logs/02-optflags.txt")" >&2; exit 1; }
shopt -s nullglob
wheels=("$N"/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel in $N/dist" >&2; exit 1; }
w="${wheels[0]}"
X="$N/verify-unzip"
rm -rf "$X" && mkdir -p "$X" && unzip -q "$w" 'arcadedb/_native/libarcadedb.so' -d "$X"
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$X/arcadedb/_native/libarcadedb.so" | sort -u > "$N/logs/04-buildnumber.txt"
cat "$N/logs/04-buildnumber.txt"
[ "$(cat "$N/logs/04-buildnumber.txt")" = "buildNumber = $WANT_ENGINE" ] || { echo "VERIFY FAILED: the library does not carry exactly engine $WANT_ENGINE" >&2; exit 1; }
cmp "$X/arcadedb/_native/libarcadedb.so" "$N/lib/libarcadedb.so" || { echo "VERIFY FAILED: wheel library differs from $N/lib/libarcadedb.so" >&2; exit 1; }
grep -a -q arcadedb_n_rec "$X/arcadedb/_native/libarcadedb.so" || { echo "VERIFY FAILED: libarcadedb.so has no arcadedb_n_rec (the Java change is not in the image)" >&2; exit 1; }
unzip -q -o "$w" 'arcadedb/_native/*.py' -d "$X"
# build_wheel.py rewrites _DEFAULT_BACKEND = "jpype" to "native" in _native/__init__.py (by design): compare that file with the rewrite applied
for f in "$X"/arcadedb/_native/*.py; do src="$N/src/src/arcadedb/_native/$(basename "$f")"; if [ "$(basename "$f")" = __init__.py ]; then cmp "$f" <(sed 's/^_DEFAULT_BACKEND = "jpype"$/_DEFAULT_BACKEND = "native"/' "$src") || { echo "VERIFY FAILED: $f differs from the archive (beyond the backend rewrite)" >&2; exit 1; }; else cmp "$f" "$src" || { echo "VERIFY FAILED: $f differs from the archive" >&2; exit 1; }; fi; done
grep -q _stored_token "$X/arcadedb/_native/records.py" || { echo "VERIFY FAILED: records.py of the wheel has no _stored_token" >&2; exit 1; }
cd "$N"
uv run --no-project --python 3.12 --with "$w" python -I "$D/native_info.py" "$WANT_PY_FULL" "$ENGINE_VER" "$WHEEL_VER"
uv run --no-project --python 3.12 --with "$w" python -I "$N/src/scripts/smoke_wheel.py"
docker run --rm -e UV_PYTHON_DOWNLOADS=never -v "$(command -v uv):/usr/local/bin/uv:ro" -v "$N/dist:/wheel:ro" -v "$N/src/scripts/smoke_wheel.py:/smoke_wheel.py:ro" "$IMAGE" bash -euo pipefail -c '
  ldd --version | sed -n 1p
  cd /tmp
  uv run --no-project --no-index --python /opt/python/cp312-cp312/bin/python --with /wheel/*.whl python /smoke_wheel.py'
echo "VERIFY OK: $(basename "$w") engine $WANT_ENGINE bindings $WANT_PY -O3" | tee "$N/04.done"
