#!/usr/bin/env bash
# queue_rerun.sh: the three upstream drafts re-run on upstream main 0bb737d458, one container at a time on cores 4-5,
# arms interleaved as the drafts' own queues did (queue2, queue3, queue1 step 1), then the JFR aggregates.
# Each step is idempotent on its output name (skipped when out/rerun-0bb737d458/NAME.txt ends with rc=0).
cd "$(dirname "$0")"
O=../out/rerun-0bb737d458; mkdir -p "$O"
W=$HOME/hunt-work/lsqb-20261004
done_ok() { [ -f "$O/$1.txt" ] && grep -q "^rc=0" "$O/$1.txt"; }
r() { local name=$1; shift; done_ok "$name" && { echo "skip $name"; return; }; echo "== $name $(date -u +%T)"; "$@"; }
# 1. small correctness programs (as queue2): JDK 25 then 21, main then the September snapshot, MatchNot then WhereTwice
for J in 25 21; do for L in 0bb7 oct; do
  r matchnot-$L-j$J ./rerun.sh MatchNotRepro $L $J matchnot-$L-j$J
  r wheretwice-$L-j$J ./rerun.sh WhereTwice $L $J wheretwice-$L-j$J
done; done
r matchnot-2691-j25 ./rerun.sh MatchNotRepro 2691 25 matchnot-2691-j25
# 2. the minimal anti-join repro (as queue3)
for a in "0bb7 25" "0bb7 21" "oct 25"; do set -- $a
  r antijoin-$1-j$2 ./rerun.sh AntiJoinRepro $1 $2 antijoin-$1-j$2
done
# 3. JFR over the property-form q9 (64 frames, query only) and PROFILE plans on the LDBC slice, main then the snapshot
for L in 0bb7 oct; do
  r jfr-$L-j25 env JOPTS="-Djfr=cy_lane -Dcap=200" ./rerun.sh LsqbQ9 $L 25 jfr-$L-j25 p1000_m20000 1 nogav cy_lane,profile:cy_lane,profile:q6_lane,profile:cy_lsqb,profile:cy_pairs
done
# 4. the LDBC slice ratios on main, both JDKs (as queue1 step 4)
for J in 25 21; do
  r recA-0bb7-j$J env JOPTS="-Dcap=60" ./rerun.sh LsqbQ9 0bb7 $J recA-0bb7-j$J p1000_m20000 2 nogav,lanegav cy_lane,cy_lsqb,q6_lane,q6_lsqb,java_floor,java_rows
done
# 5. JFR aggregates (jfr print --stack-depth 64, query thread only), on cores 4-5
for L in 0bb7 oct; do
  D=$W/jfr/rerun-jfr-$L-j25
  for f in "$D"/*.jfr; do
    [ -f "$f" ] || continue
    b=$(basename "$f" .jfr)
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 4-5 -m 3g --memory-swap 3g -v "$D:/j" eclipse-temurin:25-jdk \
      jfr print --events jdk.ExecutionSample --stack-depth 64 "/j/$b.jfr" > "$D/$b.print.txt"
    python3 ./jfr_top.py "$D/$b.print.txt" 30 > "$O/jfr-jfr-$L-j25-$b.txt"
  done
done
echo "QUEUE-RERUN DONE $(date -u +%T)"
