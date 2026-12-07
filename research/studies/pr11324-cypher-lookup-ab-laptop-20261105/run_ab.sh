#!/usr/bin/env bash
# REMOVE WHEN: the verdict of PR ArcadeData/arcadedb#11324 is posted on issue #11323 and recorded in DECISIONS.md; delete this folder, ~/build-scratch/jars-efe93a598d and jars-74536eb676 then (if no other study pins them).
# Timed step of the verify-on-merge study of PR 11324: A = efe93a598d (the merge's first parent), B = the point named by OUT in points.tsv (ab: 74536eb676, the merge; aa: A again, the A/A control), the one figure set of figures.tsv, JDK 25 then JDK 21, cores 6-7. OUT is REQUIRED: OUT=aa, OUT=ab (rerun: OUT=aa-r2, OUT=ab-r2).
# Copy of ../regression-bisect-20261105/run_ab.sh (protocol unchanged: ABBA, round 0 dropped by ab.py, nice 0, tools/ab.py --noise, one timed lock per ROUND, night_gate before every run, resumable, exit 75 = paused, 0 = ALLDONE, 1 = pinned jar changed or a round failed 3 times, 2 = a library is missing, its stamp names another commit or identity.sh refuses, 4 = 3 runs in a row without a figure line).
# Changed against the bisect: one set (watch-lookup) and two JDKs (figures.tsv column 3 = 25,21); identity.sh check (engine jars differ for ab and are equal for aa, every other jar byte-identical, no engine class shadowed) before the first round; this folder's score.py (verdict.tsv, SUMMARY.md, comment.md in OUT).
# Env: OUT (required), PT (the point when OUT is not its id, dry runs), SETS, NROUNDS / MAXR (override rounds0 / max), WANT_OVERRIDE (clean pairs wanted), TOPUP, CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates: dry runs, no timing claim), NIGHT_LOCK (dry runs: scratch lock), RW_RUN1=<run1.sh copy without the quiet-flag wait> (dry runs inside quiet_build).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); . "$R/laptop-night-queue-20261022/night_lib.sh"
[ -n "${OUT:-}" ] || { echo "OUT is required (a points.tsv id: aa or ab; OUT=ab-r2 reruns it)"; exit 64; }
OUTN=$(basename "$OUT"); PT=${PT:-$(printf '%s' "$OUTN" | sed 's/-r[0-9]*$//')}   # PT=<point> names the point when OUT is a dry-run name
ROW=$(awk -F'\t' -v p="$PT" '$1==p && $1!="id"' "$H/points.tsv" | head -1); [ -n "$ROW" ] || { echo "OUT=$OUTN: no point '$PT' in points.tsv"; exit 64; }
IFS=$'\t' read -r _ _ A_SHA A_FULL B_SHA B_FULL _ <<< "$ROW"
MODE=short; TOOLS=$R/../tools; SW=$R/regression-sweep-66e6cadca0-20261021; AJ=$SW/ab_jsonl.py; NOISE=$HOME/build-scratch/laptop_noise.jsonl
CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; OUT=$H/$OUTN; mkdir -p "$OUT"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "probe or study scripts changed (SHA256SUMS): stop"; exit 1; }
libdir() { local d; for d in "$HOME/build-scratch/jars-$1/arcadedb-lib" "$HOME/build-scratch/tb-lib/$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
engine() { ls "$1"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1; }
stamp_ok() { unzip -p "$(engine "$1")" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' | grep -q "$2"; }   # arm identity: the engine jar names the commit of the arm
LA=$(libdir "$A_SHA") || { echo "no library for A $A_SHA: bash ../fetch-jars.sh <run id> first"; exit 2; }
LB=$(libdir "$B_SHA") || { echo "no library for B $B_SHA: bash ../fetch-jars.sh <run id> first"; exit 2; }
stamp_ok "$LA" "$A_FULL" || { echo "engine stamp of $LA does not name $A_FULL"; exit 2; }
stamp_ok "$LB" "$B_FULL" || { echo "engine stamp of $LB does not name $B_FULL"; exit 2; }
ls "$LA" "$LB" | grep -qi 'ha-raft' && { echo "an ha-raft jar is in a library: refusing"; exit 2; }
EA=$(engine "$LA"); EB=$(engine "$LB")
bash "$H/identity.sh" check "$(case $PT in aa*) echo aa;; *) echo ab;; esac)" || { echo "identity.sh refused (arm identity): stop"; exit 2; }
PIN="$(sha256sum "$EA" | cut -c1-64) A $A_SHA
$(sha256sum "$EB" | cut -c1-64) B $B_SHA"
if [ -s "$OUT/jars.sha" ]; then [ "$(cat "$OUT/jars.sha")" = "$PIN" ] || { echo "pinned jar changed since the first round: stop (OUT/jars.sha)"; exit 1; }; else echo "$PIN" > "$OUT/jars.sha"; fi
printf 'point %s: A %s (%s) B %s (%s)\ncores %s nice 0; %s; %s\n' "$PT" "$A_SHA" "$LA" "$B_SHA" "$LB" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$OUT/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
EMPTY=0
# one ARM K: skipped when finished. 1 = redo the round (memory gate SKIPPED, crash, timeout, deadline); an exit-0 run without a figure line counts toward the empty-run guard (3 in a row: exit 4)
one() { local arm=$1 k=$2 lib f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  if [ "$arm" = old ]; then lib=$LA; else lib=$LB; fi
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  ( export CORES NICE=0 XMX=$XMX MEM=$MEM TMO=$TMO GATE_WAIT=${GATE_WAIT:-1800};   # run1.sh's memory gate (MemAvailable - cap >= 8 GiB) waits GATE_WAIT s, default 60: three SKIPPED rounds would end the study (exit 1) on a busy laptop
    for kv in "${ENVS[@]}"; do [ "$kv" = - ] || export "$kv"; done
    # shellcheck disable=SC2086
    "$RUNNER" "$PROG" "$lib" "$JDK" "$f" $ARGS > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null; then rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; fi
  if ! grep -qE "$OKRE" "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK: 3 runs in a row without a figure line ($OKRE): stop (empty-run guard)"; exit 4; }; return 1; fi
  EMPTY=0; echo "$(date +%T) $PT $SET jdk$JDK $arm round $k done"; }
# AB_COLS must be unset, not 0: ab_jsonl.py tests it for non-empty (AB_COLS=0 switched it to --cols: 0 keys in the 2026-10-23 dry run)
analyse() { rm -rf "$O/jsonl"; if [ "$COLS" = 1 ]; then AB_COLS=1 python3 "$AJ" "$O" > /dev/null 2>&1; else env -u AB_COLS python3 "$AJ" "$O" > /dev/null 2>&1; fi; : > "$O/ab-verdicts.log"
  [ -s "$O/jsonl/keys.txt" ] || return 0
  while IFS=$'\t' read -r i key; do printf '%s' "$key" | grep -qE "$KEYRE" || continue; echo "== $key" >> "$O/ab-verdicts.log"; python3 "$TOOLS/ab.py" "$O/jsonl/$i.jsonl" --noise "$NOISE" >> "$O/ab-verdicts.log" 2>&1; done < "$O/jsonl/keys.txt"; }
minclean() { python3 "$H/score.py" minclean "$O/ab-verdicts.log"; }
pair() { local k=$1 tries=0
  while :; do
    night_take || { echo "$(date +%T) deadline: $PT $SET jdk$JDK round $k not started"; analyse; exit 75; }
    if [ $((k % 2)) = 0 ]; then one old "$k" && one new "$k"; else one new "$k" && one old "$k"; fi && { night_release; return 0; }
    night_release; rm -f "$O"/old.$k.* "$O"/new.$k.*; tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) $PT $SET jdk$JDK round $k failed 3 times: stop"; analyse; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    echo "$(date +%T) round $k failed (try $tries), redo in 60 s"; sleep 60
  done; }
while IFS=$'\t' read -r SET RMODE JDKS PROGREL ARGS ENVSTR RUNKIND N0 WANT NMAX TMO XMX MEM OKRE KEYRE COLS; do
  case $SET in ''|'#'*) continue;; esac
  [ "$RMODE" = both ] || [ "$RMODE" = "$MODE" ] || continue
  [ -z "${SETS:-}" ] || case ",$SETS," in *",$SET,"*) ;; *) continue;; esac
  [ -n "${WANT_OVERRIDE:-}" ] && WANT=$WANT_OVERRIDE
  [ "$ARGS" = - ] && ARGS=""; case $PROGREL in @/*) PROG=$H/${PROGREL#@/};; *) PROG=$R/$PROGREL;; esac
  IFS=';' read -ra ENVS <<< "$ENVSTR"; if [ "$RUNKIND" = wrap ]; then RUNNER=$SW/wrap.sh; else RUNNER=$SW/run1.sh; fi
  [ -n "${RW_RUN1:-}" ] && RUNNER=$RW_RUN1   # dry runs under quiet_build only: a run1.sh copy that does not wait for the quiet flag (the dry run itself holds it)
  N=${NROUNDS:-$N0}; MAX=$(( ${MAXR:-$NMAX} + ${TOPUP:-0} ))
  for JDK in ${JDKS//,/ }; do
    O=$OUT/$SET-jdk$JDK; mkdir -p "$O"; echo "$(date +%T) == $PT $SET jdk$JDK: rounds 0..$N, then +2 up to $MAX until $WANT clean pairs"
    for k in $(seq 0 "$N"); do pair "$k"; done
    analyse; k=$N
    while [ "$k" -lt "$MAX" ]; do [ "$(minclean)" -ge "$WANT" ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
    analyse
  done
done < "$H/figures.tsv"
python3 "$H/score.py" score "$H" "$OUT" && echo ALLDONE
