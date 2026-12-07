#!/usr/bin/env bash
# run_matrix.sh: run first_calls_race.py on JPype 1.7.1 and master, on 3.14t (PYTHON_GIL=0) and 3.14 (GIL), and on 3.14t with PYTHON_GIL=1.
# RUNS=<n> runs per cell (default 50). One line per cell in logs/matrix.tsv; raw output of every non-clean run in logs/raw/.
# Row: name, mode, runs, clean, crashed, crashed_in_JPHintsConversion, timeout, other, skipped. (Rows from before 2026-10-23 have no timeout/skipped columns.)
# 2026-10-23 changes: (1) the interpreter is passed as ONE quoted argument and master is resolved once to a plain `env PYTHONPATH=... python3.14t`
# (the 2026-10-22 rows had all master runs fail: "$M_FT" held spaces, was passed unquoted, and word-split into the name/py/gil/mode arguments of cell());
# (2) a preflight import of jpype per cell, aborting the script when it fails; (3) every run under `timeout --kill-after` (RUN_TIMEOUT_S, default 60) and
# classified through classify_run.sh, with timeout as its own column; (4) DEADLINE_EPOCH (set by pipeline_master.sh): no new run starts after it, the rest of the cell is counted as skipped.
set -u
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; RUNS=${RUNS:-50}; THREADS=${THREADS:-16}; CPUS=${CPUS:-4-15}
RUN_TIMEOUT_S=${RUN_TIMEOUT_S:-60}; KILL_AFTER_S=${KILL_AFTER_S:-10}; DEADLINE_EPOCH=${DEADLINE_EPOCH:-0}
M=$HOME/build-scratch/jpype-master
. $D/classify_run.sh
. $D/master_env.sh   # resolve_master
M_FT=${M_FT:-$(resolve_master 3.14t)}; M_GIL=${M_GIL:-$(resolve_master 3.14)}
ONLY=${ONLY:-.}
export JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-25-openjdk-amd64}; mkdir -p $D/logs/raw
cell() { # name python-command (one quoted string, split on purpose) gilenv mode
  local name=$1 py=$2 g=$3 mode=$4 ok=0 crash=0 other=0 hints=0 tmo=0 skip=0 i out rc t0 el cls
  echo "$name" | grep -Eq "$ONLY" || return 0
  # preflight: the interpreter must import jpype and print its version, else every run would be a meaningless 'other' (the 2026-10-22 failure)
  if ! pv=$(env ${g:+PYTHON_GIL=$g} timeout 120 $py -c "import jpype; print(jpype.__version__)" 2>&1); then
    echo "PREFLIGHT FAILED for $name ($py): $pv" >&2; exit 2
  fi
  echo "preflight $name: jpype $pv" >&2
  for i in $(seq 1 $RUNS); do
    if [ "$DEADLINE_EPOCH" != 0 ] && [ "$(date +%s)" -ge "$DEADLINE_EPOCH" ]; then skip=$((skip+1)); continue; fi
    out=$D/logs/raw/$name-$mode-$i.out; t0=$(date +%s)
    # DUMP_TB_S: python's faulthandler writes every Python thread's stack into the output 15 s before the limit (what a hang was waiting on)
    env ${g:+PYTHON_GIL=$g} DUMP_TB_S=$((RUN_TIMEOUT_S - 15)) timeout --kill-after=$KILL_AFTER_S $RUN_TIMEOUT_S taskset -c $CPUS $py $D/first_calls_race.py $THREADS $mode > $out 2>&1; rc=$?
    el=$(( $(date +%s) - t0 )); cls=$(classify_run $rc $el $RUN_TIMEOUT_S $out)
    case $cls in
      clean) ok=$((ok+1)); rm -f $out ;;
      crashed) crash=$((crash+1)); in_hints $out && hints=$((hints+1)) ;;
      timeout) tmo=$((tmo+1)) ;;
      *) other=$((other+1)) ;;
    esac
  done
  printf "%s\t%s\truns=%d\tclean=%d\tcrashed=%d\tcrashed_in_JPHintsConversion=%d\ttimeout=%d\tother=%d\tskipped=%d\n" "$name" "$mode" $RUNS $ok $crash $hints $tmo $other $skip | tee -a $D/logs/matrix.tsv
  if [ $other -eq $((RUNS - skip)) ] && [ $skip -lt $RUNS ]; then echo "WARNING: every run of $name/$mode was 'other': check logs/raw/$name-$mode-1.out" >&2; fi
}
for mode in targeted mixed; do
  cell v171-3.14t-nogil   $E/ft/.venv/bin/python  0 $mode
  cell v171-3.14t-gil1    $E/ft/.venv/bin/python  1 $mode
  cell v171-3.14-gil      $E/gil/.venv/bin/python "" $mode
  cell master-3.14t-nogil "$M_FT" 0 $mode
  cell master-3.14t-gil1  "$M_FT" 1 $mode
  cell master-3.14-gil    "$M_GIL" "" $mode
done
