#!/usr/bin/env bash
# Step 5: verify the Vector-API-on wheel (untimed), then compare a tiny vector search with the reference wheel of $N.
# Identity (as $N/04-verify.sh): version, backend native, SOURCE_COMMIT = 4d012f3114, ENGINE_VERSION, buildNumber of the library = e353330c5c exactly; smoke_wheel.py on
# the host and in the manylinux_2_28 container (--no-index).
# THE Vector-API-ON SIGNAL (what to trust, in this order; the build leaves no log line that says "Vector API on", so there is no single positive print):
#   1. the builder: record/builder-options-vectorapi.txt (02, `native-image --expert-options-all`) lists VectorAPISupport, and SubstrateOptions.java at the pinned commit
#      defaults it to true (HostedOptionKey<>(true)); VectorAPIEnabled is true when the option is true AND jdk.incubator.vector is present;
#   2. the image build: lib/build.log has no -H:-VectorAPISupport (checked in 03 and again here: 0 occurrences, not on the Picked-up line) and shows
#      --add-modules=jdk.incubator.vector, so the module that makes the option effective was present;
#   3. the same builder compiled the #14751 reproducer (jvector Panama provider) with the default option, run result in record/jvall-panama.txt (02);
#   4. informational, a heuristic only: counts of `jdk.incubator.vector.` strings in the old and the new libarcadedb.so.
# Then the search smoke (vector_smoke.py): new wheel with the provider unset, forced panama and forced default; the reference wheel unset (and panama, default as info).
# Hard gates: every new-wheel arm returns 10 ids per query with recall >= 0.80 against numpy brute force, |recall(new unset) - recall(old unset)| <= 0.05.
# Queue: MEASURE 0, NEED_GB 4, JOB_MEM_GB 6, HEAVY_CPUS 8-15 (the smoke is not a timing).
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
variant_init; need_done "04-$VARIANT"
shopt -s nullglob
wheels=("$DIST"/*.whl); [ "${#wheels[@]}" = 1 ] || { echo "expected one wheel in $DIST" >&2; exit 1; }
w="${wheels[0]}"
oldw=("$OLD_WHEEL_DIR"/*.whl); [ "${#oldw[@]}" = 1 ] || { echo "expected one reference wheel in $OLD_WHEEL_DIR" >&2; exit 1; }
ow="${oldw[0]}"
rm -f "$B/05-$VARIANT.done"
# ---- identity
X="$B/verify-unzip-$VARIANT"; rm -rf "$X" && mkdir -p "$X" && unzip -q "$w" 'arcadedb/_native/libarcadedb.so' -d "$X"
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$X/arcadedb/_native/libarcadedb.so" | sort -u > "$REC/05-buildnumber.txt"; cat "$REC/05-buildnumber.txt"
[ "$(cat "$REC/05-buildnumber.txt")" = "buildNumber = $WANT_ENGINE" ] || { echo "VERIFY FAILED: the library does not carry exactly engine $WANT_ENGINE" >&2; exit 1; }
cmp "$X/arcadedb/_native/libarcadedb.so" "$LIBD/libarcadedb.so" || { echo "VERIFY FAILED: wheel library differs from $LIBD/libarcadedb.so" >&2; exit 1; }
# ---- Vector API signal
S=$REC/vectorapi-signal-05.txt
L=$LIBD/build.log
{
  echo "1. builder option listing (02):"; cat "$B/record/builder-options-vectorapi.txt"
  echo "2. build.log: -H:-VectorAPISupport count = $(grep -a -c -- '-H:-VectorAPISupport' "$L" || true) (must be 0); --add-modules line:"; grep -a -m1 -o -- '--add-modules=jdk.incubator.vector' "$L"
  echo "   reference build.log: -H:-VectorAPISupport count = $(grep -a -c -- '-H:-VectorAPISupport' "$N/lib/build.log" || true) (expected >= 1)"
  echo "3. #14751 reproducer with this builder:"; cat "$B/record/jvall-default.txt" "$B/record/jvall-panama.txt"
  echo "4. heuristic string counts, jdk.incubator.vector. in libarcadedb.so: new $(grep -a -o 'jdk\.incubator\.vector\.' "$LIBD/libarcadedb.so" | wc -l), reference $(grep -a -o 'jdk\.incubator\.vector\.' "$OLD_LIB" | wc -l)"
  echo "   sizes: new $(stat -c %s "$LIBD/libarcadedb.so"), reference $(stat -c %s "$OLD_LIB")"
} | tee "$S"
[ "$(grep -a -c -- '-H:-VectorAPISupport' "$L" || true)" = 0 ]
[ "$(grep -a -c -- '-H:-VectorAPISupport' "$N/lib/build.log" || true)" -ge 1 ] || { echo "the reference build.log has no -H:-VectorAPISupport: wrong reference" >&2; exit 1; }
grep -q 'PanamaVectorizationProvider' "$B/record/jvall-panama.txt"
# ---- python identity + smoke_wheel on host and in the container
cd "$B"
uv run --no-project --python 3.12 --with "$w" python -I -c '
import sys, arcadedb
want_py, want_eng, want_ver = sys.argv[1:4]
print("package", arcadedb.__version__, "backend", arcadedb.__backend__)
print("SOURCE_COMMIT", arcadedb.SOURCE_COMMIT)
print("ENGINE_VERSION", arcadedb.ENGINE_VERSION)
print("NATIVE_IMAGE label (fixed text of build_wheel.py, wrong for this wheel, see NOT-FOR-RELEASE.txt):", arcadedb.NATIVE_IMAGE)
assert arcadedb.__backend__ == "native" and arcadedb.__version__ == want_ver and arcadedb.SOURCE_COMMIT.startswith(want_py) and arcadedb.ENGINE_VERSION == want_eng
print("VERIFY python ok")' "$WANT_PY" "$ENGINE_VER" "$WHEEL_VER"
uv run --no-project --python 3.12 --with "$w" python -I "$BWT/scripts/smoke_wheel.py"
docker run --rm -m 6g --cpuset-cpus "${HEAVY_CPUS:-8-15}" -e UV_PYTHON_DOWNLOADS=never -v "$(command -v uv):/usr/local/bin/uv:ro" -v "$DIST:/wheel:ro" -v "$BWT/scripts/smoke_wheel.py:/smoke_wheel.py:ro" "$IMAGE" bash -euo pipefail -c '
  ldd --version | sed -n 1p
  cd /tmp
  uv run --no-project --no-index --python /opt/python/cp312-cp312/bin/python --with /wheel/*.whl python /smoke_wheel.py'
# ---- vector search smoke, both wheels (one process per arm; the native image reads ARCADEDB_VECTOR_PROVIDER itself)
R=$REC/vector-smoke; mkdir -p "$R"
run_arm() {  # run_arm WHEEL LABEL PROVIDER(or "") HARD(1|0)
  local wh=$1 lab=$2 prov=$3 hard=$4 rc=0
  if [ -n "$prov" ]; then export ARCADEDB_VECTOR_PROVIDER=$prov; else unset ARCADEDB_VECTOR_PROVIDER; fi
  uv run --no-project --python 3.12 --with "$wh" --with numpy python -I "$SCRIPT_DIR/vector_smoke.py" "$R/$lab.json" "$lab" > "$R/$lab.out" 2>&1 || rc=$?
  unset ARCADEDB_VECTOR_PROVIDER
  tail -n 3 "$R/$lab.out"
  if [ "$rc" != 0 ]; then
    echo "ARM $lab rc=$rc" | tee -a "$R/arms.txt"
    [ "$hard" = 1 ] && { echo "arm $lab (hard) failed" >&2; exit 1; }
  else echo "ARM $lab rc=0" | tee -a "$R/arms.txt"; fi
  return 0
}
rm -f "$R/arms.txt"
run_arm "$w" new-unset "" 1
run_arm "$w" new-panama panama 1
run_arm "$w" new-default default 1
run_arm "$ow" old-unset "" 1
run_arm "$ow" old-panama panama 0
run_arm "$ow" old-default default 0
uv run --no-project --python 3.12 python -I - "$R" <<'PYEOF'
import json, os, sys
R = sys.argv[1]
def load(n):
    p = os.path.join(R, n + ".json")
    return json.load(open(p)) if os.path.exists(p) else None
arms = {n: load(n) for n in ["new-unset", "new-panama", "new-default", "old-unset", "old-panama", "old-default"]}
print(f"{'arm':12} {'recall':>7} {'overlap with old-unset (mean of 20)':>38}")
ref = arms["old-unset"]["found"]
for n, a in arms.items():
    if a is None:
        print(f"{n:12} {'(failed)':>7}")
        continue
    ov = sum(len(set(a['found'][j]) & set(ref[j])) for j in range(a["queries"])) / (a["queries"] * a["k"])
    print(f"{n:12} {a['recall_vs_bruteforce']:7.3f} {ov:38.3f}")
for n in ["new-unset", "new-panama", "new-default"]:
    assert arms[n]["recall_vs_bruteforce"] >= 0.80, (n, arms[n]["recall_vs_bruteforce"])
d = abs(arms["new-unset"]["recall_vs_bruteforce"] - arms["old-unset"]["recall_vs_bruteforce"])
assert d <= 0.05, ("recall differs between the wheels", d)
print("SMOKE-COMPARE ok")
PYEOF
echo "VERIFY OK: $(basename "$w") engine $WANT_ENGINE bindings $WANT_PY, Vector API on (signals in $S), vector smoke in $R" | tee "$B/05-$VARIANT.done"
