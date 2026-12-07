# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. Shared parameters and run_arm; sourced by mini_env.sh, run_one.sh, smoke.sh. Writes nothing.
H=${H:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
PIN=${PIN:-$H/pin}                    # pin.sh output: wheel/*.whl, engine-A/ (merge base 564fcc964f), engine-B/ (PR head 733686c048), PIN.txt, SHA256SUMS
TREE=${TREE:-$H/tree}                 # prep.sh output: TREE-A and TREE-B, hardlinked copies of the unpacked wheel that differ only in the engine jar
PYV=${PYV:-3.12}; JP=${JP:-1.7.1}     # JPype1 pinned for both arms (uv warm-up with the network, UV_OFFLINE=1 afterwards)
export BENCH_WORK=${BENCH_WORK:-$HOME/build-scratch/bucket-freespace-ab-work}; mkdir -p "$BENCH_WORK"
NCHECK=${NCHECK:-3}                   # `CHECK ok` lines a clean run prints: figures + integrity + arm
run_arm() { # run_arm ARM python-args...: ONE recipe for both arms; they differ only in which tree (engine jar) PYTHONPATH names.
  local arm=$1; shift; cd "$H" || return 1
  env -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u PYTHONPATH PYTHONPATH="$TREE-$arm" PROBE_EXPECT_ENGINE_SHA="$(cat "$TREE-$arm/.prepared" 2>/dev/null)" \
    ARCADEDB_JVM_ERROR_FILE="$BENCH_WORK/hs_err_pid%p.log" uv run --no-project --python "$PYV" --with "JPype1==$JP" python "$@"
}
