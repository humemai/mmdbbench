#!/usr/bin/env bash
cd $(dirname $0) && for t in B2 C; do env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python -I check_new_tests.py $BUILD_SCRATCH/bindings-g1-regression-20261110/x/$t-jvm > results-fuzz/check2-$t.txt 2>&1 < /dev/null; echo "rc=$?" >> results-fuzz/check2-$t.txt; done
