#!/usr/bin/env bash
# REMOVE WHEN: the export-profile-20261112 study is folded into DECISIONS / OPEN-ITEMS (README.md, section "Result") or dropped.
# usage: run_all.sh WHEEL(native|jvm) SIZE OUTDIR
# One wheel, one vertex count, the arms of README.md section 3. EVERY PHASE RUNS IN ITS OWN FRESH PROCESS (python -I prof.py PHASE ...).
# Cells: vec (vertices with a 768-float vector, 5 edges each: the eix cell vec:mix) and graph (the same without the vector: graph:mix).
# Environment (all optional): CELLS "vec graph"; CPUS 12-15; SEED 20261111; VER 26.11.1.post2; HEAP (jvm max heap, e.g. 4g); WORK scratch root
#   (default ~/build-scratch/export-profile-20261112, deleted per cell unless KEEP=1); JDK (the jdk25 tree of the eix study); PHASE_TIMEOUT 5400.
# Exit code: number of failed phases (a failed phase is a RESULT: recorded in rows.jsonl, and the cell goes on where it can).
set -u
H=$(cd "$(dirname "$0")" && pwd)
EIX=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111
WHEEL=${1:?usage: run_all.sh native|jvm SIZE OUTDIR}; SIZE=${2:?size}; OUT=${3:?outdir}
case $WHEEL in native) PKG=arcadedb; ARMS="p1 p2"; XARM=xp;; jvm) PKG=arcadedb-jvm; ARMS="j1 j2 p1"; XARM=xj;; *) echo "wheel must be native or jvm" >&2; exit 2;; esac
VER=${VER:-26.11.1.post2}; CPUS=${CPUS:-12-15}; SEED=${SEED:-20261111}; CELLS=${CELLS:-"vec graph"}; KEEP=${KEEP:-0}; PHASE_TIMEOUT=${PHASE_TIMEOUT:-5400}
JDK=${JDK:-$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25}; WORK=${WORK:-$HOME/build-scratch/export-profile-20261112}
mkdir -p "$OUT/logs" "$WORK" || exit 2
OUT=$(cd "$OUT" && pwd)
if [ "$WHEEL" = jvm ]; then export JAVA_HOME=$JDK; [ -x "$JDK/bin/java" ] || { echo "no JDK at $JDK" >&2; exit 2; }; fi
if [ -n "${HEAP:-}" ]; then export HEAP; fi
{ echo "date $(date -Is)"; echo "study export-profile-20261112 wheel=$WHEEL pkg=$PKG==$VER size=$SIZE cells=$CELLS arms=$ARMS idxarm=$XARM seed=$SEED cpus=$CPUS heap=${HEAP:-default}"
  uname -a; lscpu | grep -E 'Model name|Thread|Core|Socket|MHz'; echo "load: $(cat /proc/loadavg)"; free -m | head -2; uv --version
  if [ "$WHEEL" = jvm ]; then echo "JAVA_HOME=$JDK"; "$JDK/bin/java" -version 2>&1; else echo "native wheel: no JDK used"; fi
  sha256sum "$H/prof.py" "$H/run_all.sh" "$H/report.py" "$EIX/run.py"; } >> "$OUT/host.txt" 2>&1
fails=0
ph() { # ph LOGNAME PHASE ARGS...   (one phase, one process)
  local lg=$1; shift; local uvw=(--with "$PKG==$VER") rw=(--wheel "$WHEEL" --jdk "${JDKMODE:-external}")
  if [ "$1" = bytes ]; then uvw=(); rw=(--wheel none --jdk external); fi
  # the digest phase reads the vector property into Python: the native wheel needs numpy for that (eix study, README section 2)
  if [ "$1" = digest ]; then uvw+=(--with "numpy==${NUMPY:-2.5.4}"); fi
  nice -n 19 taskset -c "$CPUS" timeout "$PHASE_TIMEOUT" \
    uv run --no-project --python 3.12 ${uvw[@]+"${uvw[@]}"} python -I "$H/prof.py" "$@" --out "$OUT" "${rw[@]}" > "$OUT/logs/$lg.out" 2> "$OUT/logs/$lg.err"
  local rc=$?; echo "$(date +%T) $lg rc=$rc"; [ $rc = 0 ] || fails=$((fails + 1)); return $rc
}
jf() { case $1 in j*|xj*) echo "--jfr";; esac; }   # which arm names carry a JFR recording (jvm wheel only; the native arms are p*, xp)
for shape in $CELLS; do
  exp=$EIX/out-jvm-$SIZE/digests/exp-$SIZE-$shape-mix.json; [ -r "$exp" ] || { echo "no expected digest $exp" >&2; exp=""; fails=$((fails + 1)); }
  RD=$WORK/$WHEEL-$SIZE-$shape; case $RD in "$WORK"/*) rm -rf "$RD" ;; *) echo "refusing odd RD $RD" >&2; exit 2 ;; esac; mkdir -p "$RD"
  t=$WHEEL-$SIZE-$shape; c=(--shape "$shape" --size "$SIZE" --seed "$SEED" --dir "$RD")
  first=p1
  if ph "$t-gen" gen "${c[@]}" --tag gen; then
    ph "$t-digest-src" digest "${c[@]}" --which src --tag src ${exp:+--expected "$exp"}
    ph "$t-scan-src" scan "${c[@]}" --which src --tag src
    for arm in $ARMS; do
      ph "$t-export-$arm" export "${c[@]}" --src src --tag "$arm" $(jf "$arm")
    done
    if [ "$WHEEL" = jvm ]; then JDKMODE=bundled ph "$t-export-b1" export "${c[@]}" --src src --tag b1; fi   # control: the stock path (the wheel's own runtime), no JFR
    if [ -e "$RD/exports/exp-$first.jsonl.tgz" ]; then
      ph "$t-bytes" bytes "${c[@]}" --fromtag "$first" --tag "$first"
      for arm in $ARMS; do
        ph "$t-import-$arm" import "${c[@]}" --fromtag "$first" --dst "imp-$arm" --tag "i$arm" $(jf "$arm")
      done
      if [ "$WHEEL" = jvm ]; then JDKMODE=bundled ph "$t-import-ib1" import "${c[@]}" --fromtag "$first" --dst imp-b1 --tag ib1; fi
      [ -d "$RD/imp-$first" ] && ph "$t-digest-imp" digest "${c[@]}" --which "imp-$first" --tag "imp-$first" ${exp:+--expected "$exp"}
    fi
    if [ "$shape" = vec ]; then   # arm D: the vector index (the eix study never created one)
      ph "$t-mkidx-src" mkidx "${c[@]}" --src src --dst src_idx --tag mk1 $(jf "$XARM")
      ph "$t-search-mk1" search "${c[@]}" --which src_idx --tag mk1
      if ph "$t-export-$XARM" export "${c[@]}" --src src_idx --tag "$XARM" $(jf "$XARM"); then
        ph "$t-import-ix" import "${c[@]}" --fromtag "$XARM" --dst imp_idx --tag ix $(jf "$XARM")
        [ -d "$RD/imp_idx" ] && ph "$t-digest-imp-idx" digest "${c[@]}" --which imp_idx --tag imp_idx ${exp:+--expected "$exp"}
        ph "$t-search-ix" search "${c[@]}" --which imp_idx --tag ix $(jf "$XARM")
      fi
      if [ -d "$RD/imp-$first" ]; then
        ph "$t-mkidx-post" mkidx "${c[@]}" --src "imp-$first" --dst imp_post --tag mk2 $(jf "$XARM")
        ph "$t-search-mk2" search "${c[@]}" --which imp_post --tag mk2
      fi
    fi
  fi
  if [ "$KEEP" != 1 ]; then case $RD in "$WORK"/*) rm -rf "$RD" ;; esac; fi
done
if [ "$WHEEL" = jvm ]; then JFR_BIN=$JDK/bin/jfr; else JFR_BIN=""; fi
uv run --no-project --python 3.12 python -I "$H/report.py" ${JFR_BIN:+--jfr-bin "$JFR_BIN"} "$OUT" > "$OUT/report.txt" 2> "$OUT/report.err"; echo "$(date +%T) report rc=$?"
echo "run_all $WHEEL $SIZE: failed phases = $fails"; exit $((fails > 255 ? 255 : fails))
