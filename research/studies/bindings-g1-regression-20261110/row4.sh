#!/usr/bin/env bash
cd $(dirname $0) && mkdir -p results-row4 && for t in B2 C; do
  env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I check_new_tests.py $BUILD_SCRATCH/bindings-g1-regression-20261110/x/$t-jvm > results-row4/check-$t.txt 2>&1 < /dev/null; echo "rc=$?" >> results-row4/check-$t.txt
  env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I fuzz_diff.py $BUILD_SCRATCH/bindings-g1-regression-20261110/x/$t-jvm results-row4/fuzz-$t.json > results-row4/fuzz-$t.txt 2>&1 < /dev/null; echo "rc=$?" >> results-row4/fuzz-$t.txt
done
uv run --no-project python fuzz_compare.py results-row4/fuzz-B2.json results-row4/fuzz-C.json > results-row4/compare.txt 2>&1; echo "rc=$?" >> results-row4/compare.txt
