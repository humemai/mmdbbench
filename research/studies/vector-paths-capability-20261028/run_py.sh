#!/usr/bin/env bash
# run_py.sh TAG [N]: stale_wrapper.py on the released wheel 26.10.2.post1 (uv run --with), cores 4,5. Output out/TAG.txt. The Python script removes its own
# probe database (under ~/build-scratch). MEASURE 1.
set -u
T=$1; N=${2:-2000}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
taskset -c 4,5 uv run --no-project --with arcadedb-embedded==26.10.2.post1 python "$H/stale_wrapper.py" "$HOME/build-scratch/stale-wrapper-db-$T" "$N" > "$O/$T.log" 2>&1
grep -aoE "RESULT .*" "$O/$T.log" > "$O/$T.txt"
grep -aq "RESULT arcadedb_embedded" "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }
