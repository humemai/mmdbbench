#!/usr/bin/env bash
# run_all.sh full|smoke: the whole quantization screen (humemai/mmdbbench#106) on this machine, one cell after the other: prepare the data, compile the java layer, run every cell of
# plan.py, print the report. The workflow runs the same cells as a matrix of jobs (full) or through this script (smoke, the pull-request check). By hand:
#   QS_WHEEL=26.11.1.post4 bash experiments/quant_screen/run_all.sh smoke       # about 10 minutes, ten cells at 10,000 vectors
# full is 40 cells at 100,000 vectors, hours on one machine: dispatch the workflow instead.
# Needs: uv, a JDK 21 or newer with javac for the java layer, Linux. Env: QS_WHEEL (required; the arcadedb-jvm and arcadedb version), QS_ROOT (default ./qs-run), QS_HEAP (default 6g), QS_FAULT.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
MODE=${1:?full|smoke}
: "${QS_WHEEL:?QS_WHEEL (the wheel version) is required}"
QS_ROOT=$(mkdir -p "${QS_ROOT:-$PWD/qs-run}" && cd "${QS_ROOT:-$PWD/qs-run}" && pwd)
export QS_DATA=$QS_ROOT/data QS_OUT=$QS_ROOT/out QS_WORK=$QS_ROOT/work QS_HEAP=${QS_HEAP:-6g}
mkdir -p "$QS_DATA" "$QS_OUT" "$QS_WORK"
PY=(uv run --no-project --python 3.12)
"${PY[@]}" python -I "$HERE/plan.py" "$MODE" > "$QS_ROOT/plan.json"
read -r N NQ EFS DATASETS < <("${PY[@]}" python -I -c 'import json,sys; p=json.load(open(sys.argv[1])); print(p["n"], p["nq"], p["efs"], ",".join(p["datasets"]))' "$QS_ROOT/plan.json")
export QS_EFS=$EFS
for ds in ${DATASETS//,/ }; do
  "${PY[@]}" --with numpy --with h5py --with pyarrow python -I "$HERE/prep_data.py" "$ds" "$QS_DATA/$ds" --n "$N" --nq "$NQ" --cache "$QS_ROOT/download-cache"
done
export QS_JARS QS_CLASSES=$QS_ROOT/classes
QS_JARS=$(bash "$HERE/compile_java.sh" "$QS_CLASSES" | tail -1)
fail=0
while read -r layer ds arm; do
  bash "$HERE/run_cell.sh" "$layer" "$ds" "$arm" || { echo "CELL FAILED $layer $ds $arm" >&2; fail=1; }
done < <("${PY[@]}" python -I -c 'import json,sys; [print(c["layer"], c["dataset"], c["arm"]) for c in json.load(open(sys.argv[1]))["cells"]]' "$QS_ROOT/plan.json")
for ds in ${DATASETS//,/ }; do cp "$QS_DATA/$ds/meta.json" "$QS_OUT/meta.$ds.json"; done
rc=0
"${PY[@]}" --with numpy python -I "$HERE/report.py" "$QS_OUT" --plan "$QS_ROOT/plan.json" --out "$QS_ROOT/report.md" --json "$QS_ROOT/tables.json" > /dev/null || rc=$?
cat "$QS_ROOT/report.md"
[ "$fail" = 0 ] || rc=3
exit "$rc"
