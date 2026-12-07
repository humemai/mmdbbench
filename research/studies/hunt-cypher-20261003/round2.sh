#!/usr/bin/env bash
# round2.sh TAG SEED N M [MODES...]   second query family against a fresh graph
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
TAG=$1; SEED=$2; N=$3; M=$4; shift 4
MODES=("$@"); [ ${#MODES[@]} -eq 0 ] && MODES=(plain)
R=$H/rounds/$TAG; mkdir -p "$R" "$H/out"
python3 "$H/gen.py" "$SEED" "$N" "$M" "$R/g.json" ${GENFLAGS:-}
python3 "$H/qgen2.py" "$R/g.json" "$SEED" "$R/all.jsonl"
(cd "$H" && uv run -q --no-project --no-config --with neo4j==6.2.0 python neo.py "$R/g.json" "$R/all.jsonl" "$H/out/$TAG-neo4j.jsonl")
for MODE in "${MODES[@]}"; do
  CPUS=${CPUS:-4-15} "$H/run.sh" "$H/CyHarness.java" ${LIB:-main} ${JDK:-25} "/h/rounds/$TAG/g.json" "/h/rounds/$TAG/all.jsonl" "/o/$TAG-$MODE.jsonl" "$MODE"
  python3 "$H/cmp.py" "$R/all.jsonl" "$H/out/$TAG-$MODE.jsonl" "$H/out/$TAG-neo4j.jsonl" --labels arcade,neo4j > "$H/out/$TAG-$MODE.cmp" || true
  tail -1 "$H/out/$TAG-$MODE.cmp"
done
