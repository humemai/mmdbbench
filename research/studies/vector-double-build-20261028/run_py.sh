#!/usr/bin/env bash
# run_py.sh TAG [N] [DIM]: double_build.py on the released wheel (the harness venv: arcadedb-embedded 26.10.2.post1), cores 4,5, with build_graph_now
# left at its default (True) and with False. Output out/TAG.txt: the graph builds counted inside create_vector_index, and its seconds. Untimed. MEASURE 1.
set -u
T=$1; N=${2:-20000}; DIM=${3:-128}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0
PY=$(ls "$HOME"/build-scratch/vector-quant-screen/venv/bin/python 2> /dev/null) || { echo "no harness venv" >&2; exit 2; }
{ echo "=== double build (python) tag $T $(date -u +%FT%TZ) N=$N DIM=$DIM python=$PY"
  for m in default false; do
    L=$O/$T-$m.log
    taskset -c 4,5 "$PY" "$H/double_build.py" "$HOME/build-scratch/double-build-db-$T" "$N" "$DIM" "$m" > "$L" 2>&1 || { rc=1; echo "$m rc=1"; }
    grep -aq 'RESULT arcadedb_embedded' "$L" || { rc=1; echo "$m: no RESULT line (empty run)"; tail -n 15 "$L"; continue; }
    awk -v m="$m" 'match($0, /MARK [a-z_]+ start/){s=1} /Building JVector graph index/{if (s) c++} match($0, /MARK [a-z_]+ end.*/){print "STEP mode=" m " " substr($0, RSTART) " graph_builds=" (c+0); s=0} match($0, /RESULT arcadedb_embedded.*/){print substr($0, RSTART)}' "$L"
  done
  rm -rf "$HOME/build-scratch/double-build-db-$T"
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$T.txt" 2>&1
[ "$rc" -eq 0 ]
