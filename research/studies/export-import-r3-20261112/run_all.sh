#!/usr/bin/env bash
# REMOVE WHEN: the export-import-r3-20261112 study is reported on ArcadeData/arcadedb-python#369 and folded into DECISIONS / OPEN-ITEMS, or dropped.
# usage: run_all.sh WHEEL(native|jvm) SIZE OUTDIR
# One wheel, one vertex count, ONE repetition of every cell. EVERY PHASE RUNS IN ITS OWN FRESH PROCESS (python -I r3.py PHASE ...).
# Per cell (shape:variant): gen (eix schema + data + the extra indexes), schema src, export, import, schema imp, mutate idx, schema src_idx, mutate type,
# schema src_type. Ends with score.py on this OUT (the parent scores both wheels together).
# Environment (all optional):
#   CELLS    "shape:variant ..." default "doc:fin doc:mix graph:fin graph:mix vec:fin vec:mix"
#   CPUS     cpuset for every process (default 12-15, the laptop's low-power E cores; run under nice 19)
#   SEED     data seed (default 20261111)   VER  wheel version (default 26.11.1.post2)   HEAP  JVM wheel max heap, e.g. 2g (default: the wheel's own)
#   WORK     scratch root (default ~/build-scratch/export-import-r3-20261112; a cell's folder is deleted at its end unless KEEP=1)
# The JVM wheel starts its own bundled runtime (JAVA_HOME is ignored, as in the eix study); the rows record java_home.
# Exit code: number of failed phases (a failed export or import is a RESULT: it is recorded in rows.jsonl and the run goes on).
set -u
H=$(cd "$(dirname "$0")" && pwd)
WHEEL=${1:?usage: run_all.sh native|jvm SIZE OUTDIR}; SIZE=${2:?size}; OUT=${3:?outdir}
case $WHEEL in native) PKG=arcadedb;; jvm) PKG=arcadedb-jvm;; *) echo "wheel must be native or jvm" >&2; exit 2;; esac
VER=${VER:-26.11.1.post2}; CPUS=${CPUS:-12-15}; SEED=${SEED:-20261111}; CELLS=${CELLS:-"doc:fin doc:mix graph:fin graph:mix vec:fin vec:mix"}
WORK=${WORK:-$HOME/build-scratch/export-import-r3-20261112}; KEEP=${KEEP:-0}; PHASE_TIMEOUT=${PHASE_TIMEOUT:-3600}
mkdir -p "$OUT/logs" "$WORK" || exit 2
OUT=$(cd "$OUT" && pwd)
if [ -n "${HEAP:-}" ]; then export HEAP; fi
{ echo "date $(date -Is)"; echo "study export-import-r3-20261112 wheel=$WHEEL pkg=$PKG==$VER size=$SIZE cells=$CELLS seed=$SEED cpus=$CPUS heap=${HEAP:-default}"
  uname -a; lscpu | grep -E 'Model name|Thread|Core|Socket|MHz'; echo "load: $(cat /proc/loadavg)"; free -m | head -2; uv --version
  sha256sum "$H/r3.py" "$H/run_all.sh" "$H/score.py" $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111/run.py; } >> "$OUT/host.txt" 2>&1
fails=0
ph() { # ph LOGNAME ARGS...   (one phase, one process)
  local lg=$1; shift
  nice -n 19 taskset -c "$CPUS" timeout "$PHASE_TIMEOUT" \
    uv run --no-project --python 3.12 --with "$PKG==$VER" python -I "$H/r3.py" "$@" --out "$OUT" --wheel "$WHEEL" > "$OUT/logs/$lg.out" 2> "$OUT/logs/$lg.err"
  local rc=$?; echo "$(date +%T) $lg rc=$rc"; [ $rc = 0 ] || fails=$((fails + 1)); return $rc
}
for cell in $CELLS; do
  shape=${cell%%:*}; variant=${cell##*:}; tag=$WHEEL-$SIZE-$shape-$variant
  RD=$WORK/$tag; case $RD in "$WORK"/*) rm -rf "$RD" ;; *) echo "refusing odd RD $RD" >&2; exit 2 ;; esac; mkdir -p "$RD"
  c=(--shape "$shape" --variant "$variant" --size "$SIZE" --seed "$SEED" --dir "$RD")
  if ph "$tag-gen" gen "${c[@]}"; then
    ph "$tag-schema-src" schema "${c[@]}" --which src
    if ph "$tag-export" export "${c[@]}"; then ph "$tag-import" import "${c[@]}"; fi
    # a failed import may leave a partly filled imp database: its schema is read too
    [ -d "$RD/imp" ] && ph "$tag-schema-imp" schema "${c[@]}" --which imp
    for k in idx type; do
      if ph "$tag-mutate-$k" mutate "${c[@]}" --kind "$k"; then ph "$tag-schema-src_$k" schema "${c[@]}" --which "src_$k"; fi
      case $RD in "$WORK"/*) rm -rf "$RD/src_$k" ;; esac
    done
  fi
  if [ "$KEEP" != 1 ]; then case $RD in "$WORK"/*) rm -rf "$RD" ;; esac; fi
done
uv run --no-project --python 3.12 python -I "$H/score.py" "$OUT" > "$OUT/score.txt" 2>&1; echo "$(date +%T) score rc=$? (see $OUT/score.txt)"
echo "run_all $WHEEL $SIZE: failed phases = $fails"; exit $((fails > 255 ? 255 : fails))
