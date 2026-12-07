#!/usr/bin/env bash
# x/N = the unmodified colstr wheel's Python (x/B) with the PR's lib.py / database.py change applied (package renamed arcadedb_embedded -> arcadedb_native in the diff paths)
set -eu; S=$HOME/build-scratch/native-next-float-tail; rm -rf "$S/x/N"; mkdir -p "$S/x"; cp -r $HOME/build-scratch/native-columnar-ab/x/B "$S/x/N"
cd $HOME/build-scratch/wt-nnext && git diff c4c1fb41cb 9ede761b47 -- bindings/python/src/arcadedb_embedded/_native/lib.py bindings/python/src/arcadedb_embedded/_native/database.py \
  | sed 's#bindings/python/src/arcadedb_embedded#arcadedb_native#g' | patch -p1 --fuzz=3 -d "$S/x/N"
grep -c "arcadedb_n_next_bin" "$S/x/N/arcadedb_native/_native/lib.py" "$S/x/N/arcadedb_native/_native/database.py"
