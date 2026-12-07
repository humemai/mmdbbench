#!/usr/bin/env bash
# run_jvm_tests.sh WORKTREE TREE [pytest args]: runs the worktree's tests against TREE (mk_tree.sh). Pins as the study: python 3.12, numpy 2.5.4, jpype1 1.7.1.
WT=$1; T=$2; shift 2
cd "$WT/bindings/python" && env -u PYTHONPATH PYTHONPATH=$T ARCADEDB_JVM_ARGS=-Xmx1g uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with jpype1==1.7.1 --with pandas --with pyarrow --with pytest --with pytest-timeout python -m pytest -p no:cacheprovider "$@"
