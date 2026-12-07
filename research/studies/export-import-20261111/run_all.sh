#!/usr/bin/env bash
# REMOVE WHEN: the export-import-20261111 study is reported (issue ArcadeData/arcadedb-python#369) or dropped.
# usage: run_all.sh WHEEL(native|jvm) SIZE REPS OUTDIR
# One wheel, one vertex count, REPS repetitions of every cell. EVERY PHASE RUNS IN ITS OWN FRESH PROCESS (python -I run.py PHASE ...), so the
# peak resident set (VmHWM) in a row belongs to that phase alone. Per rep and cell (shape:variant): gen, digest src, export sql, export py,
# import, digest imp, backup, restore, digest rst; in rep 1 also the two negative controls (mutate prop, digest; mutate cnt, digest).
# Once per cell: expect (generator -> expected digest, no engine). Once per run: probe (one tiny database per awkward value).
# Environment (all optional):
#   CELLS    "shape:variant ..." default "doc:fin doc:mix graph:fin graph:mix vec:fin vec:mix"  (variant mix = inf, -inf, NaN, -0.0 in the data; fin = finite substitutes)
#   CPUS     cpuset for every process (default 12-15: the laptop's low-power E cores; run under nice 19)
#   SEED     data seed (default 20261111)           VER     wheel version (default 26.11.1.post2)
#   JDK      JDK home for the JVM wheel (default $BUILD_SCRATCH/exact-scan-micro-20261106/jdk25)
#   HEAP     JVM wheel max heap, e.g. 1g (default: the wheel's own default, recorded as max_heap_mib in the rows)
#   WORK     scratch root for databases and archives (default ~/build-scratch/export-import-20261111; deleted per rep unless KEEP=1)
#   NEGCTL   1 (default) runs the negative controls in rep 1;   PROBE  1 (default) runs the probe phase once;   KEEP  0 (default)
# Exit code: number of failed phases (a failed export or import is a RESULT: it is recorded in rows.jsonl and the run continues).
set -u
H=$(cd "$(dirname "$0")" && pwd)
WHEEL=${1:?usage: run_all.sh native|jvm SIZE REPS OUTDIR}; SIZE=${2:?size}; REPS=${3:?reps}; OUT=${4:?outdir}
case $WHEEL in native) PKG=arcadedb;; jvm) PKG=arcadedb-jvm;; *) echo "wheel must be native or jvm" >&2; exit 2;; esac
VER=${VER:-26.11.1.post2}; CPUS=${CPUS:-12-15}; SEED=${SEED:-20261111}; CELLS=${CELLS:-"doc:fin doc:mix graph:fin graph:mix vec:fin vec:mix"}
JDK=${JDK:-$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25}; WORK=${WORK:-$HOME/build-scratch/export-import-20261111}
NEGCTL=${NEGCTL:-1}; PROBE=${PROBE:-1}; KEEP=${KEEP:-0}; PHASE_TIMEOUT=${PHASE_TIMEOUT:-3600}
mkdir -p "$OUT/logs" "$WORK" || exit 2
OUT=$(cd "$OUT" && pwd)
if [ "$WHEEL" = jvm ]; then export JAVA_HOME=$JDK; [ -x "$JDK/bin/java" ] || { echo "no JDK at $JDK" >&2; exit 2; }; fi
if [ -n "${HEAP:-}" ]; then export HEAP; fi
{ echo "date $(date -Is)"; echo "study export-import-20261111 wheel=$WHEEL pkg=$PKG==$VER size=$SIZE reps=$REPS cells=$CELLS seed=$SEED cpus=$CPUS heap=${HEAP:-default}"
  uname -a; lscpu | grep -E 'Model name|Thread|Core|Socket|MHz'; echo "load: $(cat /proc/loadavg)"; free -m | head -2; uv --version
  if [ "$WHEEL" = jvm ]; then echo "JAVA_HOME=$JDK"; "$JDK/bin/java" -version 2>&1; else echo "native wheel: no JDK used"; fi
  sha256sum "$H/run.py" "$H/run_all.sh" "$H/score.py"; } >> "$OUT/host.txt" 2>&1
fails=0
ph() { # ph LOGNAME RD ARGS...   (one phase, one process; the backup directory setting is given as an environment variable of that process)
  local lg=$1 rd=$2; shift 2; local uvw=(--with "$PKG==$VER") rw=(--wheel "$WHEEL")
  if [ "$1" = expect ]; then uvw=(); rw=(--wheel none); fi
  # the native wheel cannot read an ARRAY_OF_FLOATS property into a query result without numpy (ModuleNotFoundError; found in the smoke run), and
  # numpy is not one of its dependencies: the untimed digest phases of BOTH wheels get numpy; the measured phases never import it
  if [ "$1" = digest ]; then uvw+=(--with "numpy==${NUMPY:-2.5.4}"); fi
  nice -n 19 taskset -c "$CPUS" env "arcadedb.server.backupDirectory=$rd/backups" timeout "$PHASE_TIMEOUT" \
    uv run --no-project --python 3.12 ${uvw[@]+"${uvw[@]}"} python -I "$H/run.py" "$@" --out "$OUT" "${rw[@]}" > "$OUT/logs/$lg.out" 2> "$OUT/logs/$lg.err"
  local rc=$?; echo "$(date +%T) $lg rc=$rc"; [ $rc = 0 ] || fails=$((fails + 1)); return $rc
}
if [ "$PROBE" = 1 ]; then
  PD=$WORK/$WHEEL-probe; case $PD in "$WORK"/*) rm -rf "$PD" ;; *) echo "refusing odd PD $PD" >&2; exit 2 ;; esac
  ph "$WHEEL-probe" "$PD" probe --dir "$PD" --size 0
  if [ "$KEEP" != 1 ]; then case $PD in "$WORK"/*) rm -rf "$PD" ;; esac; fi
fi
for cell in $CELLS; do
  shape=${cell%%:*}; variant=${cell##*:}; tag=$WHEEL-$SIZE-$shape-$variant
  ph "exp-$SIZE-$shape-$variant" "$WORK" expect --shape "$shape" --variant "$variant" --size "$SIZE" --seed "$SEED"
  for rep in $(seq 1 "$REPS"); do
    RD=$WORK/$tag/rep$rep; case $RD in "$WORK"/*) rm -rf "$RD" ;; *) echo "refusing odd RD $RD" >&2; exit 2 ;; esac; mkdir -p "$RD"
    c=(--shape "$shape" --variant "$variant" --size "$SIZE" --rep "$rep" --seed "$SEED" --dir "$RD"); L=$tag-r$rep
    if ph "$L-gen" "$RD" gen "${c[@]}"; then
      ph "$L-digest-src" "$RD" digest "${c[@]}" --which src
      if ph "$L-export-sql" "$RD" export "${c[@]}" --api sql; then
        ph "$L-export-py" "$RD" export "${c[@]}" --api py
        ph "$L-import" "$RD" import "${c[@]}"
      fi
      # a failed import may leave a partly filled imp database: it is digested too (how many records came in is a result)
      [ -d "$RD/imp" ] && ph "$L-digest-imp" "$RD" digest "${c[@]}" --which imp
      if ph "$L-backup" "$RD" backup "${c[@]}"; then
        if ph "$L-restore" "$RD" restore "${c[@]}"; then ph "$L-digest-rst" "$RD" digest "${c[@]}" --which rst; fi
      fi
      if [ "$rep" = 1 ] && [ "$NEGCTL" = 1 ]; then
        for k in prop cnt; do
          if ph "$L-mutate-$k" "$RD" mutate "${c[@]}" --kind "$k"; then ph "$L-digest-src_$k" "$RD" digest "${c[@]}" --which "src_$k"; fi
        done
      fi
    fi
    if [ "$KEEP" != 1 ]; then case $RD in "$WORK"/*) rm -rf "$RD" ;; esac; fi
  done
done
echo "run_all $WHEEL $SIZE: failed phases = $fails"; exit $((fails > 255 ? 255 : fails))
