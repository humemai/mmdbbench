#!/usr/bin/env bash
# first_start.py N times on 3.14t (PYTHON_GIL=0) and 3.14 (GIL): 16 threads whose first call is create_database(); counts clean runs and JVM crashes
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; W=$(mktemp -d); export PYTHONPATH=${PYTHONPATH:-$HOME/build-scratch/wt-ft-bindings/bindings/python/src}
for v in ft gil; do
  if [ $v = ft ]; then export PYTHON_GIL=0; else unset PYTHON_GIL; fi
  ok=0; bad=0
  for i in $(seq 1 ${N:-8}); do
    rm -rf $W/d; mkdir $W/d
    out=$(timeout 100 taskset -c 4-7 $E/$v/.venv/bin/python $D/first_start.py 16 $W/d 2>&1)
    if echo "$out" | grep -aq "^FIRST_START OK"; then ok=$((ok+1)); else bad=$((bad+1)); echo "[$v run $i] $(echo "$out" | grep -a 'FIRST_START\|Problematic' -A1 | tr '\n' ' ' | cut -c1-260)"; fi
  done
  echo "FIRST_START_LOOP $v: $ok clean, $bad failed of ${N:-8}"
done
rm -rf $W
