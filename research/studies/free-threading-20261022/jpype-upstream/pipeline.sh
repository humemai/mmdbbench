#!/usr/bin/env bash
# pipeline.sh: build JPype master for 3.14t and 3.14 (uv build isolation), then run run_matrix.sh and the proxy_heap.py cells. Meant to run under quiet_build.sh.
# Writes logs/pipeline.log, logs/matrix.tsv, logs/heap.log, logs/versions.txt.
set -u
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; M=$HOME/build-scratch/jpype-master; export JAVA_HOME=/usr/lib/jvm/default-java
export CMAKE_BUILD_PARALLEL_LEVEL=${CMAKE_BUILD_PARALLEL_LEVEL:-4}
mkdir -p $D/logs; : > $D/logs/versions.txt; rm -f $D/logs/matrix.tsv $D/logs/heap.log
echo "jpype master commit: $(git -C $M rev-parse HEAD) ($(git -C $M log -1 --format=%cd))" | tee -a $D/logs/versions.txt
echo "java: $(java -version 2>&1 | head -1)" | tee -a $D/logs/versions.txt
export M_FT=$(uv run --no-project --python 3.14t --with "$M" python -c "import sys; print(sys.executable)")
export M_GIL=$(uv run --no-project --python 3.14 --with "$M" python -c "import sys; print(sys.executable)")
for py in "$M_FT" "$M_GIL" $E/ft/.venv/bin/python $E/gil/.venv/bin/python; do
  $py -c "import sys, jpype; print('$py:', sys.version.split()[0], 'free-threaded build=', hasattr(sys, '_is_gil_enabled'), 'jpype', jpype.__version__, jpype.__file__)" 2>&1 | tee -a $D/logs/versions.txt
done
RUNS=${RUNS:-30} $D/run_matrix.sh
heap() { name=$1; py=$2; g=$3; for kind in impl lambda; do for rep in 1 2; do
  env ${g:+PYTHON_GIL=$g} taskset -c ${CPUS:-4-15} $py $D/proxy_heap.py $kind 1000 2000 4000 2>&1 | grep -a "^HEAP" | sed "s/^/$name rep=$rep /" | tee -a $D/logs/heap.log; done; done; }
heap v171-3.14t-nogil   $E/ft/.venv/bin/python  0
heap v171-3.14t-gil1    $E/ft/.venv/bin/python  1
heap v171-3.14-gil      $E/gil/.venv/bin/python ""
heap master-3.14t-nogil $M_FT 0
heap master-3.14t-gil1  $M_FT 1
heap master-3.14-gil    $M_GIL ""
echo PIPELINE_DONE
