#!/usr/bin/env bash
# run_py.sh TAG [N]: plain_list_py.py on the released wheel arcadedb-embedded 26.10.2.post1 through `uv run --with` (cores 4,5), default N=200 rows per case.
# Output out/TAG.txt: per case the SEVERE lines logged between its MARK lines and whether vectorNeighbors found a row. Untimed. MEASURE 1.
set -u
T=$1; N=${2:-200}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; D=$HOME/build-scratch/plain-list-db-$T
taskset -c 4,5 uv run --no-project --with arcadedb-embedded==26.10.2.post1 python "$H/plain_list_py.py" "$D" "$N" > "$O/$T.log" 2>&1
{ echo "=== plain list (python) tag $T $(date -u +%FT%TZ) N=$N"
  awk 'match($0, /MARK case [A-Z0-9]+ start/){s=1; c=0} /SEVER/{if (s) c++} match($0, /MARK case [A-Z0-9]+ end.*/){print substr($0, RSTART) " severe_lines=" c; s=0} match($0, /RESULT arcadedb_embedded.*/){print substr($0, RSTART)}' "$O/$T.log"; } > "$O/$T.txt"
rm -rf "$D"
grep -aq 'RESULT arcadedb_embedded' "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }
