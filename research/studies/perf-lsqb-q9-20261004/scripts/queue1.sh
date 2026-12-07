#!/usr/bin/env bash
# queue1.sh: the hunt's runs after the exploratory pass, one container at a time on cores 6-7, arms interleaved.
# Each step is idempotent on its output name (skipped when out/NAME.txt already ends with rc=0).
cd "$(dirname "$0")"
O=../out
done_ok() { [ -f "$O/$1.txt" ] && grep -q "^rc=0" "$O/$1.txt"; }
r() { local name=$1; shift; done_ok "$name" && { echo "skip $name"; return; }; echo "== $name $(date -u +%T)"; "$@"; }
VA=cy_lane,cy_lsqb,cy_lane_nodeneq,q6_lane,q6_lsqb,q5_lane,q5_nodeneq,q8_lane,q8_nodeneq,java_floor,java_rows,cy_pairs
# 1. JFR over the lane text (64 frames, query only) and PROFILE plans, main then pin
for L in 98a1 oct; do
  r jfr-$L-j25 env JOPTS="-Djfr=cy_lane -Dcap=200" ./run2.sh $L 25 p1000_m20000 jfr-$L-j25 -- 1 nogav cy_lane,profile:cy_lane,profile:q6_lane,profile:cy_lsqb,profile:cy_pairs
done
# 2. SQL MATCH NOT pattern, both arms, both JDKs
for J in 25 21; do for L in 98a1 oct; do
  [ -s ../out/matchnot-$L-j$J.txt ] || ./runsmall.sh ../MatchNotRepro.java $L $J ../out/matchnot-$L-j$J.txt
done; done
# 3. the record pass at config A, JDK 25, arms interleaved pin/main/main/pin
for L in oct 98a1; do r recA1-$L-j25 env JOPTS="-Dcap=60" ./run2.sh $L 25 p1000_m20000 recA1-$L-j25 -- 3 nogav,lanegav,allgav $VA; done
for L in 98a1 oct; do r recA2-$L-j25 env JOPTS="-Dcap=60" ./run2.sh $L 25 p1000_m20000 recA2-$L-j25 -- 3 nogav,lanegav,allgav $VA; done
# 4. JDK 21, config A, the claim's arms
for L in 98a1 oct; do r recA-$L-j21 env JOPTS="-Dcap=60" ./run2.sh $L 21 p1000_m20000 recA-$L-j21 -- 2 nogav,lanegav cy_lane,cy_lsqb,q6_lane,q6_lsqb,java_floor,java_rows; done
# 5. the skeleton slice (2,000 persons, 30,000 messages), the lane's view; the lane text once (cap 1 s = no repeats)
for L in 98a1 oct; do r recS-$L-j25 env JOPTS="-Dcap=1" ./run2.sh $L 25 p2000_m30000 recS-$L-j25 -- 3 lanegav cy_lsqb,q6_lsqb,java_floor,cy_pairs,q6_lane,java_rows,cy_lane; done
# 6. every person (9,892), 30,000 messages: the canonical texts and the floor only
for L in 98a1 oct; do r recP-$L-j25 env JOPTS="-Dcap=120" ./run2.sh $L 25 pall_m30000 recP-$L-j25 -- 3 nogav,lanegav,allgav cy_lsqb,q6_lsqb,java_floor,q5_lane,q5_nodeneq,q8_lane,q8_nodeneq; done
# 7. yardstick: LadybugDB through the lane's adapter on the same slices
r yardA-ladybug ./run_yard.sh 1000 20000 5 yardA-ladybug
r yardS-ladybug ./run_yard.sh 2000 30000 5 yardS-ladybug
r yardP-ladybug ./run_yard.sh 0 30000 3 yardP-ladybug
echo "QUEUE1 DONE $(date -u +%T)"
