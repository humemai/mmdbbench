#!/usr/bin/env bash
# phase 8 measurement ladder, untimed direction (NOT ab.py): two reps alternating (rep 2 in reverse order), cores 12-13, one process per run.
# usage: run8.sh  (images: p7 = img1, a = phase 8 default flags, b = phase 8 inlining-budget flags; missing image = its rows are skipped)
H=$(cd "$(dirname "$0")" && pwd); cd $H; mkdir -p out8
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/nv; mkdir -p $W
P=$HOME/build-scratch/native-lib/p8perf
IMG1=$HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so; IMGA=$P/a/libarcadedb.so; IMGB=$P/b/libarcadedb.so
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src
OFF="ARCADEDB_NATIVE_CMD=0 ARCADEDB_NATIVE_CLOSE_BATCH=0 ARCADEDB_NATIVE_FASTENC=0 ARCADEDB_NATIVE_INSERT_ROWS=0"
# tag|workload|backend|lib|env
CFG=(
 "jpype|row|jpype||"
 "p7|row|native|$IMG1|ARCADEDB_NATIVE_FASTENC=0"
 "a0|row|native|$IMGA|$OFF"
 "a1|row|native|$IMGA|ARCADEDB_NATIVE_CMD=0 ARCADEDB_NATIVE_CLOSE_BATCH=0 ARCADEDB_NATIVE_INSERT_ROWS=0"
 "a2|row|native|$IMGA|ARCADEDB_NATIVE_CLOSE_BATCH=0 ARCADEDB_NATIVE_INSERT_ROWS=0"
 "a3|row|native|$IMGA|ARCADEDB_NATIVE_INSERT_ROWS=0"
 "b3|row|native|$IMGB|ARCADEDB_NATIVE_INSERT_ROWS=0"
 "a3xmn256|row|native|$IMGA|ARCADEDB_NATIVE_INSERT_ROWS=0 ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmn256m"
 "a3xmn1g|row|native|$IMGA|ARCADEDB_NATIVE_INSERT_ROWS=0 ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmn1g"
 "a3|many|native|$IMGA|"
 "jpype|im|jpype||"
 "a3off|im|native|$IMGA|ARCADEDB_NATIVE_INSERT_ROWS=0"
 "a3|im|native|$IMGA|"
 "b3|im|native|$IMGB|"
 "jpype|edge|jpype||"
 "p7|edge|native|$IMG1|ARCADEDB_NATIVE_FASTENC=0"
 "a0|edge|native|$IMGA|$OFF"
 "a3|edge|native|$IMGA|"
 "b3|edge|native|$IMGB|"
 "a3|edgemany|native|$IMGA|"
)
run() { IFS='|' read -r tag wl backend lib env <<< "$1"
  if [ "$backend" = native ] && [ ! -f "$lib" ]; then echo "skip $tag $wl (no image $lib)"; return; fi
  rep=$2; out=out8/$wl-$tag-r$rep.log
  ( if [ "$backend" = native ]; then export ARCADEDB_NATIVE_LIB=$lib; else unset ARCADEDB_NATIVE_LIB; fi
    export ARCADEDB_BACKEND=$backend NV8_TAG=$tag; for kv in $env; do export "$kv"; done
    taskset -c 12,13 $PY nv8.py $wl $W > $out 2>&1 )
  echo "$tag $wl r$rep: $(grep -a -o 'NV8 .*' $out | cut -c1-200)"
}
n=${#CFG[@]}
for ((i=0; i<n; i++)); do run "${CFG[$i]}" 1; done
for ((i=n-1; i>=0; i--)); do run "${CFG[$i]}" 2; done
echo RUN8_DONE
