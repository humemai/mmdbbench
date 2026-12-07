#!/usr/bin/env bash
# quiet-ab.sh OUTDIR TAG PATCHNAME EXPECT JAVA_FILE LIB [args...]: stock vs PATCH=PATCHNAME, ROUNDS rounds (default 10),
# both JDKs, on P cores 2-3 through quiet-run.sh. Interleaved: every round runs both arms on both JDKs, and the arm
# order and the JDK order alternate from round to round. Before every run, the gate: no running container (the
# timed containers of this driver are gone by then), MemAvailable minus the 4 GiB cap at or above 8 GiB, polled
# every 60 s for at most 45 min, then the driver gives up. Each run is classified by classify.py (void: a suspend of
# more than 1 s; dirty: a foreign container, a material memory stall or swap-in, a power profile other than
# balanced; incomplete: EXPECT missing); a run that is not ok is kept under a suffixed name and re-run, at most 3
# attempts. No run starts at or after STOP_AT (default 2026-10-05T00:00:00Z). Outputs are never overwritten.
H=$(dirname "$(readlink -f "$0")")
OUTDIR=$1; TAG=$2; PN=$3; EXPECT=$4; JF=$5; LIB=$6; shift 6
ROUNDS=${ROUNDS:-10}; STOP_AT=${STOP_AT:-2026-10-05T00:00:00Z}
mkdir -p "$OUTDIR"; LOGF=$OUTDIR/driver.log
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOGF"; }
gate() {
  local t0; t0=$(date +%s)
  while :; do
    local n ma; n=$(docker ps -q | wc -l); ma=$(awk '/^MemAvailable/ {print $2}' /proc/meminfo)
    [ "$n" -eq 0 ] && [ $(( ma - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ] && [ "$(powerprofilesctl get)" = balanced ] && return 0
    [ $(( $(date +%s) - t0 )) -ge 2700 ] && { log "GATE gave up after 45 min: containers=$(docker ps --format '{{.Names}}' | tr '\n' ' ') MemAvailable=$((ma/1024)) MiB"; return 1; }
    log "GATE waiting: containers=$(docker ps --format '{{.Names}}' | tr '\n' ' ') MemAvailable=$((ma/1024)) MiB profile=$(powerprofilesctl get)"
    sleep 60
  done
}
log "start TAG=$TAG PATCH=$PN ROUNDS=$ROUNDS file=$JF lib=$LIB args=$* heap=${HEAP:-2g} mem=${MEM:-4g}"
for round in $(seq 1 "$ROUNDS"); do
  if [ $((round % 2)) -eq 1 ]; then jdks="25 21"; arms="base $PN"; else jdks="21 25"; arms="$PN base"; fi
  for jdk in $jdks; do
    for arm in $arms; do
      o=$OUTDIR/$TAG-$arm-jdk$jdk-r$round.txt
      [ -s "$o" ] && continue
      for attempt in 1 2 3; do
        if [ "$(date -u +%s)" -ge "$(date -u -d "$STOP_AT" +%s)" ]; then log "STOP_AT reached, not starting $o"; exit 0; fi
        gate || exit 4
        if [ "$arm" = base ]; then PP=""; else PP=$arm; fi
        PATCH=$PP HEAP=${HEAP:-2g} MEM=${MEM:-4g} timeout 1800 "$H/quiet-run.sh" "$JF" "$LIB" "$jdk" "$@" > "$o.tmp" 2>&1
        d=$(python3 "$H/classify.py" "$o.tmp" "$EXPECT")
        log "$o attempt $attempt: $d"
        if [ "${d%% *}" = ok ]; then mv "$o.tmp" "$o"; break; fi
        mv "$o.tmp" "${o%.txt}-${d%% *}$attempt.txt"
      done
    done
  done
done
log "DONE"
