#!/usr/bin/env bash
# pipeline_master.sh: second pass. The first pipeline.sh could not run master (it kept the path of uv's build env, deleted after the build). Runs the master cells of run_matrix.sh, the heap cells for master, and a longer-settle heap probe on 3.14t.
# 2026-10-23: bounded. The 2026-10-22 run hung 11 h 46 min in its first heap command (no timeout there) and held the laptop quiet flag. Now:
#   - the whole job runs under `timeout --kill-after=60 $JOB_MAX_S` (default 5400 s = 90 min), so it ends by JOB_MAX_S + 60 s at the latest, whatever hangs;
#   - every run (race and heap) has its own `timeout --kill-after`; a hung run is recorded as a timeout and the job goes on;
#   - run_matrix.sh starts no new run after the job deadline.
# Output: logs/matrix.tsv (master rows), logs/heap.log (HEAP lines, or HEAP-TIMEOUT / HEAP-FAILED lines), logs/pipeline2.log; the last line is PIPELINE_DONE or PIPELINE_ABORTED_JOB_BOUND.
set -u
D=$(cd "$(dirname "$0")" && pwd)
if [ -z "${JOB_GUARD:-}" ]; then   # re-run myself under the job bound; timeout signals its whole process group
  exec env JOB_GUARD=1 DEADLINE_EPOCH=$(( $(date +%s) + ${JOB_MAX_S:-5400} - 120 )) timeout --kill-after=60 "${JOB_MAX_S:-5400}" "$D/pipeline_master.sh" "$@"
fi
trap 'echo PIPELINE_ABORTED_JOB_BOUND; exit 124' TERM
E=$HOME/build-scratch/ft-env; M=$HOME/build-scratch/jpype-master; export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
. $D/master_env.sh
export M_FT=$(resolve_master 3.14t) M_GIL=$(resolve_master 3.14)
[ -n "$M_FT" ] && [ -n "$M_GIL" ] || { echo "cannot resolve master interpreters"; exit 2; }
HEAP_TIMEOUT_S=${HEAP_TIMEOUT_S:-300}; CPUS=${CPUS:-4-15}
$M_FT -c "import sys, jpype; print('master 3.14t', sys.version.split()[0], 'gil enabled', sys._is_gil_enabled(), jpype.__version__, jpype.__file__)" | tee -a $D/logs/versions.txt
$M_GIL -c "import sys, jpype; print('master 3.14', sys.version.split()[0], 'gil enabled', sys._is_gil_enabled(), jpype.__version__, jpype.__file__)" | tee -a $D/logs/versions.txt
ONLY=master RUNS=${RUNS:-30} $D/run_matrix.sh || { echo "run_matrix.sh failed (rc $?), see above"; exit 2; }
# heap NAME GILENV KIND CYCLES... -- PYTHON-COMMAND (split on purpose)
heap_run() { local name=$1 g=$2 kind=$3 rep=$4; shift 4; local py=$1 out rc; shift
  [ "$DEADLINE_EPOCH" != 0 ] && [ "$(date +%s)" -ge "$DEADLINE_EPOCH" ] && { echo "$name rep=$rep HEAP-SKIPPED kind=$kind (job deadline)" | tee -a $D/logs/heap.log; return; }
  out=$D/logs/raw/heap-$name-$kind-$rep.out
  env ${g:+PYTHON_GIL=$g} DUMP_TB_S=$((HEAP_TIMEOUT_S - 15)) ${SETTLE_S:+SETTLE_S=$SETTLE_S} timeout --kill-after=10 $HEAP_TIMEOUT_S taskset -c $CPUS $py $D/proxy_heap.py $kind "$@" > $out 2>&1; rc=$?
  if [ $rc = 124 ] || [ $rc = 137 ]; then echo "$name rep=$rep HEAP-TIMEOUT kind=$kind rc=$rc (output in logs/raw/heap-$name-$kind-$rep.out)" | tee -a $D/logs/heap.log
  elif [ $rc != 0 ]; then echo "$name rep=$rep HEAP-FAILED kind=$kind rc=$rc (output in logs/raw/heap-$name-$kind-$rep.out)" | tee -a $D/logs/heap.log
  else grep -a "^HEAP" $out | sed "s/^/$name rep=$rep /" | tee -a $D/logs/heap.log; rm -f $out; fi; }
heap() { local name=$1 g=$2 py=$3 kind rep; for kind in impl lambda; do for rep in 1 2; do heap_run "$name" "$g" $kind $rep "$py" 1000 2000 4000; done; done; }
heap master-3.14t-nogil 0 "$M_FT"
heap master-3.14t-gil1  1 "$M_FT"
heap master-3.14-gil    "" "$M_GIL"
SETTLE_S=3 heap_run v171-3.14t-nogil-settle3s 0 impl 1 $E/ft/.venv/bin/python 1000 2000
SETTLE_S=3 heap_run master-3.14t-nogil-settle3s 0 impl 1 "$M_FT" 1000 2000
echo PIPELINE_DONE
