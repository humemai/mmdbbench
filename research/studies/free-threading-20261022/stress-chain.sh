#!/usr/bin/env bash
# the free-threading stress test (tests/test_free_threading.py), untimed: both backends x 3.14t (PYTHON_GIL=0) / 3.14 (GIL), then -X dev with faulthandler at 32 threads
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; TAG=${TAG:-}
LIB=$HOME/build-scratch/native-lib/p7perf/img2/libarcadedb.so
run() { # label backend variant threads repeat only [python flags]
  label=$1; be=$2; v=$3; th=$4; rep=$5; only=$6; shift 6
  if [ $be = native ]; then WT=$HOME/build-scratch/wt-native-ft; export ARCADEDB_NATIVE_LIB=$LIB; else WT=$HOME/build-scratch/wt-ft-bindings; fi
  if [ $v = ft ]; then export PYTHON_GIL=0; else unset PYTHON_GIL; fi
  ( cd $WT/bindings/python && PYTHONPATH=src ARCADEDB_BACKEND=$be FT_THREADS=$th FT_REPEAT=$rep FT_ONLY=$only PYTHONFAULTHANDLER=1 \
    taskset -c 8-15 timeout 1500 $E/$v/.venv/bin/python "$@" tests/test_free_threading.py ) > $D/stress-$label$TAG.log 2>&1
  echo "$label: $(grep -a 'FTSTRESS' $D/stress-$label$TAG.log | grep -av INFO | cut -c1-200 | tr '\n' '|')"
}
M=shared_database,database_per_thread,reopen_and_close_race
for be in native jpype; do for v in ft gil; do
  run $be-$v-t16 $be $v 16 40 $M
  run $be-$v-first-start $be $v 16 15 first_start_race
done; done
for be in native jpype; do run $be-ft-dev-t32 $be ft 32 20 $M -X dev; done
echo STRESS_CHAIN_DONE
