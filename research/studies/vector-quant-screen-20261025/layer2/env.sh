# layer2/env.sh: sourced by the scripts of this folder (bash). Laptop only; nothing here touches mini.
L2=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SC=${SC:-$HOME/build-scratch/vector-quant-screen}            # big files on disk, not /tmp (RAM)
DATA=$SC/data; WORK=$SC/layer2-work-20261106; OUT=${L2OUT:-$SC/layer2-out-20261106}   # L2OUT, not OUT: the night queue exports OUT=<label> (2026-10-27)
# RE-PINNED 2026-11-06 [repin-pair 2f28a328be-a3a5d12457]: NEW work and out directories again (layer2-work-20261106, layer2-out-20261106): the 2026-10-29 databases were built by the dev engines and are never reopened.
# RE-PINNED 2026-10-29: NEW work and out directories (and results/prep, see README amendment): the old databases and .done markers (layer2-work, layer2-out) were built by the engines of the 2026-10-25 wheels
# (native 26.10.2, JVM e60a748 jars, the old float format of #10904) and must not be reopened or skipped over. The old dirs stay on disk untouched.
mkdir -p "$WORK" "$OUT"
# one uv project per wheel (both wheels install the top-level package `arcadedb`): project interface only, uv run --frozen (uv.lock pins the wheel sha256)
l2_py() { local kind=$1; shift; taskset -c "${HEAVY_CPUS:-8-13}" env UV_PROJECT_ENVIRONMENT=$SC/venv-l2-$kind uv run --project "$L2/$kind" --frozen python "$@"; }
l2_dim() { sed -E 's/.*"dim": *([0-9]+).*/\1/' "$DATA/$1/meta.json"; }
# HEAVY_CPUS (default 8-13, CORES.md) pins EVERY arm process here (taskset in l2_py), not only the quiet_build wrapper: callers pass the range their CORES.md row gives them.
