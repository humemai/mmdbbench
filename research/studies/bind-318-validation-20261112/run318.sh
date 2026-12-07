#!/usr/bin/env bash
# ArcadeData/arcadedb-python#318: the Python-side step before the JSON text goes to the engine, tag 26.11.1 (2f28a328be) against
# origin/main c90b3f9. Pure Python, one core, no engine, no JVM. Queue line bind318-validation (cores 12,13, MEASURE 0, nice 19).
# Two arms in one run: numpy present, and numpy absent (the wheel has numpy only as an extra; the column screen of a float column needs it).
# BENCH_SMOKE=1 runs only the equivalence check (old text == new text), no timing is used.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"
sha256sum -c SHA256SUMS
date -Is
for arm in numpy nonumpy; do
    extra=()
    [ "$arm" = numpy ] && extra=(--with numpy)
    echo "== arm: $arm"
    want_numpy=0
    [ "$arm" = numpy ] && want_numpy=1
    # --isolated: without it uv run picks up the .venv of an ancestor directory (it holds numpy), so the nonumpy arm would not be one
    EXPECT_NUMPY="$want_numpy" nice -n 19 env -u VIRTUAL_ENV uv run --python 3.12 --no-project --isolated --with jpype1 "${extra[@]}" python bench318.py old/type_conversion.py new/type_conversion.py > "arm-$arm.txt"
    cat "arm-$arm.txt"
    cells="$(grep -c 'old/new median CPU ratio' "arm-$arm.txt")"
    want=9
    [ "${BENCH_SMOKE:-}" = 1 ] && want=6
    [ "$cells" -eq "$want" ] || {
        echo "arm $arm: expected $want cells, got $cells" >&2
        exit 1
    }
done
date -Is
echo "ALL ARMS DONE"
