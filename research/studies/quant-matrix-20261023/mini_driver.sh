#!/usr/bin/env bash
# REMOVE WHEN: the quant-matrix study is fetched and scored. quant-matrix driver (README): ONE single-lane stage on mini (CPUs 2,4), run only through ~/ab-2610/lanes/fallback_stage.sh quant-matrix (LANE_MODE=stage), queued by queue_after.sh behind pq-out.
# Phases (tiers by value; each resumable by its marker in $OUT/phase; the AB deadline stops new work): warmup -> build-extra (INT8, BINARY, ENC8 1M databases; NONE/PRODUCT/FUSED are pq-speed's, linked) -> sizes -> calib-IN (recall, matched-recall settings)
# -> memprobe-IN, memprobe-OUT (3 repeats x 6 arms: untimed memory/disk/recall) -> build-mem-r12 (UNTIMED index-BUILD memory at 1M, 2 repeats: NONE INT8 BINARY PRODUCT in ArcadeDB + jvector-direct PQ and NVQ; buildmem.sh; a failure here does not stop the study) -> t1 IN 0.95 -> t2 OUT 0.95 -> build-ab -> t3 IN 0.99 -> t4 OUT 0.99 -> build-mem-r3 (third repeat, only if it fits). build-ab, t3, t4 and build-mem-r3 start only if their estimate fits before AB_DEADLINE (fits), in the README's cut order. Timed tiers: rounds 0..13 (+4 once if a p50 pair has < 10 clean pairs).
# Markers in ~/ab-2610/out/quant-matrix-20261023/: NOSTART | DONE (rc=N date note); driver.log, pq.log, phase/*, calib/, memprobe/, IN|OUT/L1/*, BUILD/L1/*, sizes.txt, memory-on-mini.txt, build-ab-on-mini.txt, score-on-mini.txt. Cancel: touch ~/ab-2610/conf/skip-quant-matrix or $OUT/abort.
set -u
H=$(cd "$(dirname "$0")" && pwd); export PQ_JOB=qm ROUNDS=${ROUNDS:-13} TOPUP_TO=${TOPUP_TO:-17}
[ "${LANE_MODE:-}" = stage ] || { echo "quant-matrix runs only as a single-lane fallback stage: bash ~/ab-2610/lanes/fallback_stage.sh quant-matrix (LANE_MODE=stage)" >&2; exit 2; }
. "$H/env.sh"                                         # PQ_JOB=qm: mini_job.sh -> lane_lib.sh, then stage_mode.sh (lane 1, cool-down gate)
mkdir -p "$OUT/phase" "$RUNS" "$SC/db"; echo $$ > "$OUT/driver.pid"
for a in NONE PRODUCT FUSED; do [ -e "$SRC/db/$a/.built" ] || nostart "pq-speed database $a missing in $SRC/db (built by pq_laptop_prep.sh): this study reuses it"; done
[ -s "$SRC/data-$N/gt.npy" ] || nostart "pq-speed queries/ground truth missing in $SRC/data-$N"
for a in NONE PRODUCT FUSED; do ln -sfn "$SRC/db/$a" "$SC/db/$a"; done; ln -sfn "$SRC/data-$N" "$QDIR"   # same databases, same queries and exact ground truth as pq-speed: nothing rebuilt
lane_begin                                            # stage mode: waits for the machine to be alone, cool-down gate on every timed process
LOGP=$OUT/pq.log
pq_cleanup() { docker ps --format '{{.Names}}' | grep "^$NMP-" | xargs -r docker stop > /dev/null 2>&1; rm -rf "$RUNS"; }
trap 'rc=$?; pq_cleanup; (exit $rc); lane_finish' EXIT
{ echo "job quant-matrix stage mode CPUs $CPUS helpers $AB_HELPERS"; echo "wheel $WHEEL N $N NQ $NQ WARM $WARM ARMS $ARMS MEMARMS $MEMARMS ROUNDS $ROUNDS TOPUP_TO $TOPUP_TO IN $IN_CAP/$IN_HEAP OUT ${OUT_CAP}/$OUT_HEAP BN $BN"
  uname -r; grep -m1 'model name' /proc/cpuinfo; docker --version; echo "NONE/PRODUCT/FUSED databases: pq-speed (built on the laptop); INT8/BINARY: built here"; } > "$OUT/env.txt" 2>&1
phase() { local n=$1; shift; [ -e "$OUT/phase/$n" ] && return 0; say "$TAG: phase $n start"; "$@" >> "$LOGP" 2>&1; local rc=$?
  if [ $rc != 0 ]; then stop_requested && { END_NOTE="stopped by abort/skip/deadline in phase $n"; exit 0; }; END_NOTE="phase $n failed (rc=$rc), see $LOGP"; say "$TAG ABORT: $END_NOTE"; exit 1; fi
  stop_requested && { END_NOTE="stopped by abort/skip/deadline after phase $n (marker not written)"; exit 0; }
  touch "$OUT/phase/$n"; say "$TAG: phase $n end"; }
warm() { taskset -c "$AB_HELPERS" nice -n 10 "$H/py.sh" -c 'import numpy, arcadedb_embedded; print("warm ok numpy", numpy.__version__)' || return 1
  export UV_OFFLINE=1; mkdir -p "$RUNS/warm"; pq_pre
  CAP=2g HEAP=512m CPUS=$CPUS NAME=$NMP-warm-$$ DBDIR=$RUNS/warm QDIR=$QDIR "$H/pyc.sh" -c 'import numpy, arcadedb_embedded; print("container warm ok")' 2>&1 | grep -a 'container warm ok'; }
build_extra() { local pids=() cpl=("2,4" "6,8" "12,13") i=0 a p
  for a in INT8 BINARY ENC8; do
    if [ ! -e "$SC/db/$a/.built" ]; then
      ( rm -rf "$SC/db/$a"; mkdir -p "$SC/db/$a"; BENCH_HEAP=${BUILD_HEAP:-4g} taskset -c "${cpl[$i]}" "$H/py.sh" build_index.py --arm "$a" --n "$N" --data "$DATA" --out "$SC/db/$a/db" > "$SC/db/$a/build.log" 2>&1 \
        && grep -q '^BUILD ok' "$SC/db/$a/build.log" && touch "$SC/db/$a/.built" ) & pids+=($!)
    fi; i=$((i + 1)); done
  for p in "${pids[@]:-}"; do [ -n "$p" ] && wait "$p"; done
  for a in INT8 BINARY ENC8; do [ -e "$SC/db/$a/.built" ] || { echo "build of $a FAILED, see $SC/db/$a/build.log"; return 1; }; done; }
sizes() { python3 -I "$H/sizes.py" "$SC/db" "$OUT/sizes.json" > "$OUT/sizes.txt"; { echo "1M builds (descriptive; NONE/PRODUCT/FUSED on the laptop, three at once, INT8/BINARY on mini, two at once: NOT comparable, the paired build A/B is build-ab):"; grep -h -a '^INFO built' "$SC"/db/*/build.log | sed -E 's/meta=\{[^}]*"quantization": "([A-Z0-9]*)"[^}]*\}/quantization=\1/' | cut -c1-200; } > "$OUT/build-1M.txt"; cat "$OUT/sizes.txt"; }
probe() { local reg=$1 k arm; mkdir -p "$OUT/memprobe/$reg"
  for k in 1 2 3; do for arm in $MEMARMS; do pq_pre; LANEID=probe BESTFALL=best "$H/run_one.sh" "$reg" "$CPUS" "$arm" 0.95 "$OUT/memprobe/$reg/$arm.0.95.$k" > /dev/null || return 1; done; done
  python3 -I "$H/score_mem.py" "$OUT" > "$OUT/memory-on-mini.txt" 2>&1; }
timed() { "$H/lane.sh" "$1" "$CPUS" "$2" "$3" L1; }
minpairs() { awk -v reg="$1" -v tgt="$2" '/^== /{sec=($2==reg)} sec && $1==tgt && $3=="p50_ms" {print $6}' "$OUT/score-on-mini.txt" 2>/dev/null | sort -n | head -1; }
tier() { local n=$1 reg=$2 tgt=$3 mc
  phase "$n" timed "$reg" "$tgt" "$ROUNDS"; stop_requested && return 0
  noise_slice; lane_analyse; mc=$(minpairs "$reg" "$tgt"); mc=${mc:-0}
  if [ "$mc" -lt 10 ] && [ "$TOPUP_TO" -gt "$ROUNDS" ]; then say "$TAG: $n: min clean p50 pairs $mc < 10: top-up to round $TOPUP_TO"; phase "$n-topup" timed "$reg" "$tgt" "$TOPUP_TO"; noise_slice; lane_analyse; fi; }
soft_phase() { local n=$1; shift; [ -e "$OUT/phase/$n" ] && return 0; say "$TAG: phase $n start"; "$@" >> "$LOGP" 2>&1; local rc=$?   # like phase, but a failure is logged and the study goes on (new, untested-on-mini components)
  stop_requested && { END_NOTE="stopped by abort/skip/deadline in phase $n"; exit 0; }
  if [ $rc = 0 ]; then touch "$OUT/phase/$n"; say "$TAG: phase $n end"; else say "$TAG: phase $n FAILED (rc=$rc), the study goes on without it: see $LOGP and BUILDMEM/*.log"; fi; return 0; }
fits() { [ "${AB_DEADLINE:-0}" -le 0 ] || [ $(( $(date +%s) + $(awk -v h="$1" 'BEGIN{print int(h * 3600)}') )) -le "$AB_DEADLINE" ]; }   # fits HOURS: the estimate ends before the AB deadline
buildab() { GATE=1 "$H/build_ab.sh" "$CPUS" "$ROUNDS"; python3 -I "$H/score_build.py" "$OUT" "$AB/tools/ab.py" "$OUT/noise-slice.jsonl" > "$OUT/build-ab-on-mini.txt" 2>&1; }
phase warmup warm
if [ "${QM_SLIM:-0}" = 1 ]; then say "$TAG: SLIM rerun (README 'Rerun 2026-10-24'): arms $ARMS; no build-extra, no memory probes, no build-mem (untimed, not voided by the throttling; the first run's files stand)"
else
phase build-extra build_extra
phase sizes sizes
fi
phase calib-IN "$H/calib.sh" IN "$CPUS"
if [ "${QM_SLIM:-0}" != 1 ]; then
phase memprobe-IN probe IN
phase memprobe-OUT probe OUT
soft_phase build-mem-r12 "$H/buildmem.sh" 1 2
fi
say "$TAG: untimed tiers done (sizes, recall settings, memory probes); timed tiers next"
A0=$ARMS; ARMS=$ARMS_T12; export ARMS
tier t1-IN-095 IN 0.95
tier t2-OUT-095 OUT 0.95
ARMS=$A0; export ARMS
if fits 1.9; then phase build-ab buildab; noise_slice; python3 -I "$H/score_build.py" "$OUT" "$AB/tools/ab.py" "$OUT/noise-slice.jsonl" > "$OUT/build-ab-on-mini.txt" 2>&1; else say "$TAG: build-ab not started: 1.9 h does not fit before the AB deadline"; fi
if fits 1.8; then tier t3-IN-099 IN 0.99; else say "$TAG: t3 not started: 1.8 h does not fit before the AB deadline"; fi
if fits 2.3; then tier t4-OUT-099 OUT 0.99; else say "$TAG: t4 not started: 2.3 h does not fit before the AB deadline"; fi
if [ "${QM_SLIM:-0}" = 1 ]; then :; elif fits 2.5; then soft_phase build-mem-r3 "$H/buildmem.sh" 3 3; else say "$TAG: build-mem-r3 not started: 2.5 h does not fit before the AB deadline (2 repeats stand)"; fi
stop_requested && END_NOTE="stopped by abort/skip/deadline during the tiers (finished tiers are scored)" || END_NOTE="all tiers completed, see memory-on-mini.txt, build-ab-on-mini.txt, score-on-mini.txt"
exit 0
