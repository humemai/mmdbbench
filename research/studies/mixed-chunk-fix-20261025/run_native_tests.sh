#!/usr/bin/env bash
# run_native_tests.sh WORKTREE [pytest args]: the worktree's native tests against the #514 native library (native-lib/colstr, Java unchanged to the head of #514) with the worktree's python sources.
WT=$1; shift
cd "$WT/bindings/python" && env -u PYTHONPATH PYTHONPATH=$WT/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/colstr/libarcadedb.so ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx2g uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with jpype1==1.7.1 --with pandas --with pyarrow --with pytest --with pytest-timeout python -m pytest -p no:cacheprovider "$@"
