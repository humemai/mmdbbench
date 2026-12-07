#!/usr/bin/env bash
# REMOVE WHEN: the reopen, update and filter studies are decided in ../../../DECISIONS.md. Written 2026-10-28 (README "Reopen, update and filter studies"). A NEW runner: run_ab_java.sh, to_jsonl_java.py and env.sh are not edited.
# run_ab_ext.sh prep|time CELL   with STUDY=reopen|update|filter (required). Classes of target-ext/ (build-ext-layer.sh), outputs layer1-out-ext/<cell>/, work layer1-work-ext/<cell>/ (see env-ext.sh); the prepared files of the default and
# lucene trees (done markers, logs, graph files, databases, Lucene indexes) are symlinked in read-only, nothing there is written.
#   prep CELL   UNTIMED, through quiet_build (cores 14,15 or 4,5,8-15, never 0-3, 6,7). Per arm of the study (ExtMain list --dim D): STUDY=reopen: one fresh-JVM reopen + 3 queries (RESULT phase=reopen; the arm must be prepared in
#               layer 1; the calibrated (ef, rerank) are read from its query.log; an arm that never reached 0.95 is reopened at its best-recall setting and the row says reached=false); STUDY=update: ExtMain update (ArcadeDB arms; copies the
#               prepared database to work/up-<arm>); STUDY=filter: ExtMain filter-build (ArcadeDB arms: work/fl-<arm>, a database with a category property) then ExtMain filter. Resumable per arm. Logs <study>-<arm>.log, markers <study>-<arm>.done.
#   time CELL   TIMED, STUDY=reopen only (update and filter are untimed quality studies, their latencies are info rows). Per ROUND one lock hold in which every arm runs once as a fresh JMH JVM (ExtReopenBench, SingleShotTime, -f 1 -wi 0 -i 1) at its
#               calibrated (ef, rerank); the figures are read from each run's RESULT line by to_jsonl_ext.py. Order, rounds, lock, ab.py as in run_ab_java.sh. NROUNDS 7 (round 0 dropped), MAXR 11, MINCLEAN 7 (ab.py gives no verdict below 7
#               clean pairs). DROPCACHE=1 evicts the arm's files from the OS page cache (posix_fadvise DONTNEED, no root needed) before each run: output goes to ab-reopen-cold/ instead of ab-reopen/ (the default keeps the cache warm: a process restart).
#               Exit 0 = ALLDONE, 75 = paused at NIGHT_DEADLINE (resumed next night), 1 = refused. Env: ARMS, NROUNDS, MAXR, MINCLEAN, CPUS (6,7), HEAP (4g), JMH_EXTRA, NIGHT_DRY=1, DROPCACHE.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env-ext.sh"; . "$H/../../laptop-night-queue-20261022/night_lib.sh"
MODE=${1:?prep|time}; CELL=${2:?e.g. sift128-100000}; STUDY=${STUDY:-}; case $STUDY in reopen|update|filter) ;; *) echo "STUDY=reopen|update|filter required" >&2; exit 4;; esac
D=$DATA/$CELL; W=$WORK/$CELL; P=$OUT/$CELL; mkdir -p "$W" "$P"
for t in "" -lucene; do   # link step: read-only symlinks of the prepared default and lucene trees into this variant's own dirs
  BO=$SCR/layer1-out$t/$CELL; BW=$SCR/layer1-work$t/$CELL
  for f in "$BO"/*.done "$BO"/*.build.log "$BO"/*.query.log; do b=$(basename "$f"); l1_adskip "$b" && continue; [ -e "$f" ] && [ ! -e "$P/$b" ] && [ ! -L "$P/$b" ] && ln -s "$f" "$P/$b"; done   # L1AD: ad-* and jv-* (jvector 4.0.2) are prepared by prep_ad_cell.sh in this variant's own trees, never linked from the 26.10.2 ones
  for f in "$BW"/*; do b=$(basename "$f"); case $b in bb-*|up-*|fl-*) continue;; esac; l1_adskip "$b" && continue; [ -e "$f" ] && [ ! -e "$W/$b" ] && [ ! -L "$W/$b" ] && ln -s "$f" "$W/$b"; done
done
HEAP=${HEAP:-4g}; case $CELL in *1536*) HEAP=${HEAP_1536:-${HEAP/4g/5g}};; esac; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
N=${NROUNDS:-7}; MAX=${MAXR:-11}; MINC=${MINCLEAN:-7}
DIM=$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$D/meta.json")
ARMS=${ARMS:-$(l1_java vq.ExtMain list --dim "$DIM" | awk -v s="$STUDY" '$1 == s {print $2}' | tr '\n' ' ')}
[ -e "$CLS/vq/ExtMain.class" ] || { echo "run build-ext-layer.sh first: $CLS" >&2; exit 4; }
ext() { l1_java -Xmx$HEAP "$@"; }
calib() { local f=$P/$1.query.log; read -r EF RR <<< "$(l1_calib "$f")"; [ -n "${EF:-}" ] || return 1; }
NQ=${NQ:-200}

if [ "$MODE" = prep ]; then
  for arm in $ARMS; do
    mk=$P/$STUDY-$arm.done; lg=$P/$STUDY-$arm.log
    [ -e "$mk" ] && { echo "skip $arm (done)"; continue; }
    [ -e "$P/$arm.done" ] || { echo "arm $arm not prepared in layer 1 (run_ab_java.sh prep / prep_lucene_cell.sh first): skipped" >&2; continue; }
    calib "$arm" || { echo "arm $arm has no calib row: skipped" >&2; continue; }
    echo "$(date +%T) $STUDY $arm (ef $EF rerank $RR reached $(l1_reached "$P/$arm.query.log"))"
    case $STUDY in
      reopen) ext vq.ExtMain reopen --arm "$arm" --dir "$D" --work "$W" --ef "$EF" --rerank "$RR" > "$lg" 2>&1;;
      update) ext vq.ExtMain update --arm "$arm" --dir "$D" --work "$W" --ef "$EF" --nq "$NQ" ${ROUNDS:+--rounds $ROUNDS} ${FRAC:+--frac $FRAC} > "$lg" 2>&1;;
      filter) case $arm in ad-*) [ -e "$P/filter-build-$arm.done" ] || { ext vq.ExtMain filter-build --arm "$arm" --dir "$D" --work "$W" > "$P/filter-build-$arm.log" 2>&1 && grep -q '^EXT ok' "$P/filter-build-$arm.log" && touch "$P/filter-build-$arm.done"; };; esac
              ext vq.ExtMain filter --arm "$arm" --dir "$D" --work "$W" --ef "$EF" --rerank "$RR" --nq "$NQ" > "$lg" 2>&1;;
    esac
    if grep -q '^EXT ok' "$lg" || grep -q '^SKIP' "$lg"; then touch "$mk"; echo "$(date +%T) ok $arm"; else echo "FAILED $arm (log $lg)" >&2; fi
  done
  grep -h '^RESULT {' "$P"/$STUDY-*.log | sed 's/^RESULT //' > "$P/results-$STUDY.jsonl"; echo "ALLDONE prep $STUDY $CELL"; exit 0
fi

# ---- timed (reopen only)
[ "$STUDY" = reopen ] || { echo "STUDY=$STUDY is untimed: only reopen has a timed stage" >&2; exit 4; }
JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 0 -i 1"}; DC=${DROPCACHE:-}; O=$P/ab-reopen${DC:+-cold}; mkdir -p "$O"; TIMED=
for arm in $ARMS; do
  [ -e "$P/$arm.done" ] || { echo "arm $arm not prepared (layer-1 prep): skipped" >&2; continue; }
  calib "$arm" || { echo "arm $arm has no calib row: skipped" >&2; continue; }
  TIMED="$TIMED $arm"
done
[ -n "${TIMED// /}" ] || { echo "REFUSED: no arm of $CELL is prepared; nothing to time" >&2; exit 1; }
{ echo "cell $CELL, study reopen${DC:+ (page cache evicted before each run)}, cores $CPUS, heap $HEAP, JMH $JMH_EXTRA; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; cat "$JL/$MANIFEST"; l1_adinfo
  for arm in $TIMED; do calib "$arm"; echo "calib $arm ef,rerank = $EF,$RR reached $(l1_reached "$P/$arm.query.log")"; done; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
evict() { python3 -I - "$@" <<'PY'
import os, sys
for p in sys.argv[1:]:
    for root, _, files in (os.walk(p) if os.path.isdir(p) else [(os.path.dirname(p), [], [os.path.basename(p)])]):
        for f in files:
            try:
                fd = os.open(os.path.join(root, f), os.O_RDONLY); os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED); os.close(fd)
            except OSError: pass
PY
}
cur=; trap '[ -n "$cur" ] && kill "$cur" 2> /dev/null; exit 143' TERM INT
run1() { local arm=$1 k=$2 f=$O/$1.reopen.$2 rc t0 p0 m0; [ -s "$f.json" ] && [ -s "$f.meta" ] && return 0
  calib "$arm"; night_arm_gate || return 1
  if [ -n "$DC" ]; then case $arm in jv-*) evict "$D/base.npy" "$W"/$arm.*;; *) evict "$(readlink -f "$W/$arm")";; esac; fi
  t0=$(date +%s.%N); p0=${NIGHT_ARM_START_C:-0}; m0=$(thr)
  taskset -c "$CPUS" nice -n 10 java -Xmx$HEAP "${JFLAGS[@]}" -cp "$(l1_cp)" org.openjdk.jmh.Main ExtReopenBench $JMH_EXTRA -p ef=$EF -p rerank=$RR -rf json -rff "$f.json" -p arm="$arm" -p dir="$D" -p work="$W" \
    -jvmArgs "-Xmx$HEAP ${JFLAGS[*]}" > "$f.log" 2>&1 & cur=$!; wait $cur; rc=$?; cur=
  [ $rc -eq 0 ] && [ -s "$f.json" ] && grep -q '"phase":"reopen"' "$f.log" || { echo "$(date +%T) $arm reopen r$k FAILED rc=$rc (log $f.log)" >&2; rm -f "${f:?}.json"; return 2; }
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm reopen r$k done"; }
order() { local k=$1 n i; local -a a=($TIMED); n=${#a[@]}; local -a o=(); for ((i = 0; i < n; i++)); do o+=("${a[$(( (i + k * 5) % n ))]}"); done
  if [ $((k % 2)) -eq 1 ]; then for ((i = n - 1; i >= 0; i--)); do echo "${o[$i]}"; done; else printf '%s\n' "${o[@]}"; fi; }
round() { local k=$1 arm rc
  night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  for arm in $(order "$k"); do run1 "$arm" "$k"; rc=$?
    if [ $rc -eq 1 ]; then night_release; for f in "${O:?}"/*."reopen.${k:?}".json "${O:?}"/*."reopen.${k:?}".meta; do rm -f "$f"; done; echo "$(date +%T) round $k dropped (deadline + 30 min)"; exit 75; fi
  done; night_release; }
analyse() { python3 -I "$H/to_jsonl_ext.py" "$O" --clean --dim "$DIM" > "$O/ab.txt"; sed -n 's/^MINCLEAN //p' "$O/ab.txt"; }
for k in $(seq 0 "$N"); do round "$k"; done
k=$((N + 1)); mc=$(analyse)
while [ "${mc:-0}" -lt "$MINC" ] && [ "$k" -le "$MAX" ]; do round "$k"; k=$((k + 1)); mc=$(analyse); done
analyse > /dev/null; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -150; echo "MINCLEAN $mc"; echo ALLDONE
