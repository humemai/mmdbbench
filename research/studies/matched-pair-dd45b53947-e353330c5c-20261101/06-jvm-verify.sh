#!/usr/bin/env bash
# Step 6 (JVM): verify the arcadedb-jvm wheel. Fails loudly unless: the wheel name is arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64; the engine jar INSIDE the wheel carries
# buildNumber e353330c5c802419c58aa6590c0ac45a997caa51 (read from the jar, no JVM) and every jar of the wheel that also exists in $JARS is byte-identical to it; every arcadedb/**/*.py of
# the wheel is byte-identical to the git archive of dd45b53947 ($P/jvm-src, wheel_vs_src.py; this wheel has no _build_info, so the bindings commit is proved by content);
# and, in a throwaway `uv run --no-project --with <wheel>` environment, the JVM starts, reports engine build e353330c5c and runs one SQL and one openCypher query.
# Writes $P/06.done only when all of it holds. Queue: MEASURE 0, NEED_GB 2, JOB_MEM_GB 4. Refuses to start when $P/06.done exists.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101/common.sh
[ ! -e "$P/06.done" ] || { echo "$P/06.done exists: this step already ran (move it away on purpose to redo it)" >&2; exit 1; }
[ -f "$P/05.done" ] || { echo "no wheel (05-jvm-build.sh did not finish)" >&2; exit 1; }
w="$P/jvm/$WHEEL_J"
[ -s "$w" ] || { echo "wheel missing: $w" >&2; exit 1; }
[ "$(git --git-dir="$P/commit.git" rev-parse HEAD)" = "$WANT_PY_FULL" ] || { echo "$P/commit.git is not at $WANT_PY_FULL" >&2; exit 1; }
tree_is_commit "$P/commit.git" "$P/jvm-src" tracked
uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel_name.py" "$w" arcadedb-jvm "$WHEEL_VER"
X="$P/verify-unzip"
rm -rf "$X" && mkdir -p "$X" && unzip -q "$w" 'arcadedb/jars/*' -d "$X"
wjar="$X/arcadedb/jars/arcadedb-engine-$ENGINE_VER.jar"
[ -f "$wjar" ] || { echo "VERIFY FAILED: no engine jar in the wheel ($wjar)" >&2; exit 1; }
bn=$(engine_bn "$wjar")
echo "wheel engine jar buildNumber = $bn"
[ "$bn" = "$WANT_ENGINE" ] || { echo "VERIFY FAILED: the engine jar in the wheel is not $WANT_ENGINE" >&2; exit 1; }
same=0
for j in "$X"/arcadedb/jars/*.jar; do
  n=$(basename "$j")
  if [ -f "$JARS/$n" ]; then
    cmp -s "$j" "$JARS/$n" || { echo "VERIFY FAILED: $n in the wheel differs from $JARS/$n" >&2; exit 1; }
    same=$((same + 1))
  else
    echo "note: $n is in the wheel but not in $JARS (expected only for the bridge jar built from src/java)"
  fi
done
[ -f "$X/arcadedb/jars/arcadedb-integration-$ENGINE_VER.jar" ] && [ "$same" -ge 20 ] || { echo "VERIFY FAILED: only $same jars compared (integration jar present: $([ -f "$X/arcadedb/jars/arcadedb-integration-$ENGINE_VER.jar" ] && echo yes || echo no))" >&2; exit 1; }
echo "$same jars of the wheel are byte-identical to $JARS"
uv run --no-project --python 3.12 python -I "$D/wheel_vs_src.py" "$w" "$P/jvm-src"
cd "$P"
uv run --no-project --python 3.12 --with "$w" python -I "$D/jvm_smoke.py" "$WANT_ENGINE" "$WHEEL_VER"
echo "VERIFY OK: $WHEEL_J engine $WANT_ENGINE bindings $WANT_PY (python files byte-identical to the archive)" | tee "$P/06.done"
