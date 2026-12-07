# REMOVE WHEN: the savepoint-ab study (README in this folder) is finished and its figures are in the report. Shared parameters and run_arm; sourced by mini_env.sh, run_one.sh, smoke.sh. Writes nothing.
H=${H:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
PIN=${PIN:-$HOME/build-scratch/savepoint-ab-laptop-20261023/pin}                    # pin.sh output: wheel/*.whl (unpacked by prep.sh), engine/arcadedb-engine-*.jar (the PR-head engine, the same file for both arms), PIN.txt, SHA256SUMS
TREE=${TREE:-$HOME/build-scratch/savepoint-ab-laptop-20261023/tree}                 # prep.sh output: hardlinked copy of the unpacked wheel with the engine jar replaced (both arms import this one tree)
PYV=${PYV:-3.12}; JP=${JP:-1.7.1}     # JPype1 pinned for both arms (uv warm-up with the network, UV_OFFLINE=1 afterwards)
export BENCH_WORK=${BENCH_WORK:-$HOME/build-scratch/savepoint-ab-laptop-work}; mkdir -p "$BENCH_WORK"
NCHECK=${NCHECK:-2}                   # `CHECK ok` lines a clean run prints: figures + semantics (lowered to 1 only by the laptop smoke with an engine that has no savepoints)
run_arm() { # run_arm ARM python-args...: ONE recipe for both arms. The arms differ only inside probe.py: B passes -Darcadedb.txStatementSavepointMaxEntries=0 through start_jvm(jvm_args=[...]).
  local arm=$1; shift; cd "$H" || return 1
  env -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u PYTHONPATH PYTHONPATH="$TREE" PROBE_EXPECT_ENGINE_SHA="$(cat "$TREE/.prepared" 2>/dev/null)" \
    ARCADEDB_JVM_ERROR_FILE="$BENCH_WORK/hs_err_pid%p.log" uv run --no-project --python "$PYV" --with "JPype1==$JP" python "$@"
}
