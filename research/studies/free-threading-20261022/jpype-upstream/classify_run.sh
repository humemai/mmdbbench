# classify_run.sh: sourced by run_matrix.sh and test_classify.sh.
# classify_run RC ELAPSED_S LIMIT_S OUTFILE  ->  prints one of: clean | timeout | crashed | other
#   clean    rc 0
#   timeout  rc 124 (timeout's own) or 137 (killed after --kill-after) AND the run lasted at least LIMIT_S. 137 alone is not enough: an OOM kill is also 137.
#   crashed  rc 139 (SIGSEGV), or the output says Segmentation fault / SIGSEGV (python's faulthandler) / "fatal error has been detected" (JVM hs_err banner)
#   other    everything else non-zero (a Python exception, a missing interpreter, `uv` rejecting its arguments, ...)
# 2026-10-23: added timeout and the rc/JVM-banner crash tests. The 2026-10-22 master rows (other=30 per cell) were NOT a classifier error: run_matrix.sh word-split
# "uv run --no-project ..." into the cell arguments (see README, "2026-10-23 findings"); the classifier correctly called those runs other. Now run_matrix.sh also
# refuses to start a cell whose interpreter cannot import jpype.
classify_run() {
  local rc=$1 el=$2 limit=$3 out=$4
  if [ "$rc" = 0 ]; then echo clean; return; fi
  if { [ "$rc" = 124 ] || [ "$rc" = 137 ]; } && [ "$el" -ge "$limit" ]; then echo timeout; return; fi
  if [ "$rc" = 139 ] || grep -aq "Segmentation fault\|SIGSEGV\|fatal error has been detected" "$out"; then echo crashed; return; fi
  echo other
}
in_hints() { grep -aq "JPHintsConversion" "$1"; }   # a crash whose trace mentions JPClass::getHints's consumer
