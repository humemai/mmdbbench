#!/usr/bin/env bash
# ArcadeData/arcadedb-python#371: the Python-side step before the JSON text goes to the engine, a candidate against the tag 26.11.1 (2f28a328be) and
# origin/main c90b3f9. Pure Python, one core, no engine, no JVM. Queue line bind371-<tag> (cores 12,13, MEASURE 0, nice 19).
# Two arms in one run: numpy present, and numpy absent. RUN_TAG names the output files (arm-numpy-$RUN_TAG.txt), CAND_CELLS adds exploration arms.
# BENCH_SMOKE=1 runs only the equivalence check (all texts equal) and the fuzz at a small size, no timing is used.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"
tag="${RUN_TAG:?RUN_TAG is required (for example iter1)}"
sha256sum -c SHA256SUMS
date -Is
cases=20000
[ "${BENCH_SMOKE:-}" = 1 ] && cases=300
for arm in numpy nonumpy; do
    extra=()
    [ "$arm" = numpy ] && extra=(--with numpy)
    echo "== arm: $arm"
    want_numpy=0
    [ "$arm" = numpy ] && want_numpy=1
    # --isolated: without it uv run picks up the .venv of an ancestor directory (it holds numpy), so the nonumpy arm would not be one
    # the fuzz first (correctness of the candidate against the tag and main), then the timing
    nice -n 19 env -u VIRTUAL_ENV uv run --python 3.12 --no-project --isolated --with jpype1 "${extra[@]}" python -W ignore fuzz371.py old/type_conversion.py main/type_conversion.py new/type_conversion.py "$cases" 371 | tail -3
    EXPECT_NUMPY="$want_numpy" nice -n 19 env -u VIRTUAL_ENV uv run --python 3.12 --no-project --isolated --with jpype1 "${extra[@]}" python -W ignore bench371.py old/type_conversion.py main/type_conversion.py new/type_conversion.py > "arm-$arm-$tag.txt"
    cat "arm-$arm-$tag.txt"
    cells="$(grep -c '^CELL ' "arm-$arm-$tag.txt")"
    want=9
    [ "${BENCH_SMOKE:-}" = 1 ] && want=6
    [ "$cells" -eq "$want" ] || {
        echo "arm $arm: expected $want cells, got $cells" >&2
        exit 1
    }
done
date -Is
echo "ALL ARMS DONE"
