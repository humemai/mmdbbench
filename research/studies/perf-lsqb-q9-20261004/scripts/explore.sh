#!/usr/bin/env bash
# explore.sh: one exploratory pass per arm at config A (every variant once cold + once warm, EXPLAIN printed), main first.
cd "$(dirname "$0")"
V=cy_lsqb,cy_lane_nodeneq,cy_lane_idfn,q6_lsqb,q6_lane,java_floor,java_rows,cy_pre_tag,cy_pairs,cy_memgraph,cy_lane_exists,cy_lane_named,cy_lane_swap,cy_lane
for L in 98a1 oct; do
  JOPTS="-Dexplain=true -Dcap=60" ./run.sh $L 25 p1000_m20000 explore-$L-j25 -- 1 nogav,lanegav $V
done
