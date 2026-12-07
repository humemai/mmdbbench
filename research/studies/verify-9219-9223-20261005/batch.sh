#!/usr/bin/env bash
# batch.sh PHASE...: the verification runs of PR #9219 (#9209, #9210, #9200) and PR #9223 (#9094, #9076, #9048), one
# container at a time through run1.sh on cores 10-11 (run this script itself under `taskset -c 12-15`).
# Arms: before = CI jars of 1addb51950 (upstream main just before both merges), after = CI jars of ad42f5f32e (the merge
# of PR #9223, which contains the merge of PR #9219). Per round the JDK order and the arm order alternate (odd rounds
# 25 then 21, before then after; even rounds 21 then 25, after then before), so the arms are interleaved run by run.
# Phases:
#   correct  the three filed #9223 repros and their adjacent cases, 1 run per arm per JDK, -m 2g -Xmx1g
#   ids      SparseTopKIds (the #9200 answers check), 1 run per arm per JDK, -m 4g -Xmx2g
#   miss     SparseQueryMissesFlushedDocs (#9209) as filed (-Xms3g -Xmx3g, 4g container), 3 runs per arm per JDK
#   misscmp  SparseMissesDuringCompactIndex (#9209 through COMPACT INDEX), 1 run per arm per JDK, same flags
#   block    SparseQueryBlockedByCompaction (#9210) as filed (-Xms3g -Xmx3g), 3 runs per arm per JDK
#   cost     SparseScorerCost (#9200) as filed (run-repro.sh flags: -Xms2g -Xmx2g, stackdepth 64, 6 rounds), 5 runs per arm per JDK
# A run is kept when its VERDICT is acceptable (ok for the timed phases block and cost; ok or dirty for the answer and
# count phases, where a memory stall cannot change an answer); otherwise the output is kept under a suffixed name and the
# run is repeated, at most 3 attempts. Outputs out/PHASE/CLASS-ARM-jdkJDK-rN.txt are never overwritten.
H=$(dirname "$(readlink -f "$0")")
LOGF=$H/out/driver.log; mkdir -p "$H/out"
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOGF"; }
one() { # one PHASE CLASS ROUND JDK ARM ACCEPT args...
  local ph=$1 cls=$2 round=$3 jdk=$4 arm=$5 acc=$6; shift 6
  local od=$H/out/$ph; mkdir -p "$od"
  local o=$od/$cls-$arm-jdk$jdk-r$round.txt
  [ -s "$o" ] && return 0
  for attempt in 1 2 3; do
    "$H/run1.sh" "$cls" "$arm" "$jdk" "$o.tmp" "$@" > /dev/null 2>&1
    local v; v=$(grep -E '^VERDICT' "$o.tmp" 2>/dev/null | tail -1)
    local w; w=$(echo "${v:-VERDICT none}" | awk '{print $2}')
    log "$ph $cls $arm jdk$jdk r$round attempt $attempt: ${v:-no verdict}"
    if echo " $acc " | grep -q " $w "; then mv "$o.tmp" "$o"; return 0; fi
    mv "$o.tmp" "${o%.txt}-$w$attempt.txt" 2>/dev/null
  done
}
order() { # order ROUND -> "jdks|arms"
  if [ $(($1 % 2)) -eq 1 ]; then echo "25 21|before after"; else echo "21 25|after before"; fi
}
for ph in "$@"; do
  log "phase $ph start"
  case $ph in
    correct) rounds=1 ;; ids) rounds=1 ;; miss) rounds=3 ;; misscmp) rounds=1 ;; block) rounds=3 ;; cost) rounds=5 ;;
    *) log "unknown phase $ph"; continue ;;
  esac
  for round in $(seq 1 $rounds); do
    o=$(order "$round"); jdks=${o%|*}; arms=${o#*|}
    for jdk in $jdks; do
      for arm in $arms; do
        case $ph in
          correct)
            for cls in GeoPoints ContainsAllCondition NullArgs GeoAdjacent ContainsAdjacent NullAdjacent; do
              MEM=2g XMX=1g one $ph $cls $round $jdk $arm "ok dirty void"
            done ;;
          ids) MEM=4g XMX=2g one $ph SparseTopKIds $round $jdk $arm "ok dirty void" /data/base_small.csr /data/queries.dev.csr /data/base_small.dev.gt @DB@ ;;
          miss) MEM=4g XMX=3g one $ph SparseQueryMissesFlushedDocs $round $jdk $arm "ok dirty" ;;
          misscmp) MEM=4g XMX=3g one $ph SparseMissesDuringCompactIndex $round $jdk $arm "ok dirty" ;;
          block) MEM=4g XMX=3g one $ph SparseQueryBlockedByCompaction $round $jdk $arm "ok" ;;
          cost) MEM=4g XMX=2g EXTRA_JOPT="-XX:FlightRecorderOptions:stackdepth=64" one $ph SparseScorerCost $round $jdk $arm "ok" \
                  /data/base_small.csr /data/queries.dev.csr /data/base_small.dev.gt @DB@ 6 ;;
        esac
      done
    done
  done
  log "phase $ph done"
done
log "DONE $*"
