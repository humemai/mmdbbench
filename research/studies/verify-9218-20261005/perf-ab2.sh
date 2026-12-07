#!/usr/bin/env bash
# perf-ab2.sh ROUNDS OUTSUB CLASS...: perf-ab.sh with the classes and the output subdirectory as arguments (copied, not
# edited, while perf-ab.sh was running). Original header:
# perf-ab.sh ROUNDS: before (422a5f6e9c) vs after (1addb51950) for the two filed performance repros, unchanged and with
# their filed arguments, through run1.sh on E cores 4-5. Every round runs SqlIndexStats (#9173, args 200000 200000) and
# DmlPlan (#9207, args 10 3 2000, -Darcadedb.txWalFlush=0 as filed) on both arms and both JDKs; the JDK order and the arm
# order alternate from round to round, so the arms are interleaved run by run. A run whose VERDICT is not ok is kept under
# a suffixed name and re-run, at most 3 attempts. Outputs out/perf/CLASS-ARM-jdkJDK-rN.txt are never overwritten.
H=$(dirname "$(readlink -f "$0")")
ROUNDS=${1:-10}; OD=$H/out/$2; shift 2; CLS="$*"; mkdir -p "$OD"; LOGF=$OD/driver.log
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOGF"; }
log "start ROUNDS=$ROUNDS classes=$CLS"
for round in $(seq 1 "$ROUNDS"); do
  if [ $((round % 2)) -eq 1 ]; then jdks="25 21"; arms="before after"; else jdks="21 25"; arms="after before"; fi
  for cls in $CLS; do
    case $cls in
      SqlIndexStats) args="200000 200000"; xj="" ;;
      DmlPlan|SelectPlanOnly) args="10 3 2000"; xj="-Darcadedb.txWalFlush=0" ;;
    esac
    for jdk in $jdks; do
      for arm in $arms; do
        o=$OD/$cls-$arm-jdk$jdk-r$round.txt
        [ -s "$o" ] && continue
        for attempt in 1 2 3; do
          EXTRA_JOPT="$xj" timeout 1800 "$H/run1.sh" "$cls" "$arm" "$jdk" "$o.tmp" $args > /dev/null 2>&1
          v=$(grep -E '^VERDICT' "$o.tmp" | tail -1)
          log "$cls $arm jdk$jdk r$round attempt $attempt: ${v:-no verdict}"
          if [ "$(echo "$v" | awk '{print $2}')" = ok ]; then mv "$o.tmp" "$o"; break; fi
          mv "$o.tmp" "${o%.txt}-$(echo "${v:-VERDICT none}" | awk '{print $2}')$attempt.txt"
        done
      done
    done
  done
done
log "DONE"
