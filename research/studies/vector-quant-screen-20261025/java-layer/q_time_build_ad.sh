#!/usr/bin/env bash
# q_time_build_ad.sh: laptop night-queue entry for the TIMED build time study on the AD variant (README "Re-pin 2026-10-29"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=build-ad-<cell-id> SCRIPT=q_time_build_ad.sh CELL=<cell> [BUILD_SET=core]
# q_time_build.sh with the ArcadeDB jars swapped to upstream main L1AD (default a3a5d12457, the RELEASED 26.11.1 engine, re-pinned 2026-11-06 from a3a5d12457): ad arms on main's engine, jv arms on main's jvector 4.0.2 too, lu arms unchanged (lucene-core 10.5.2), cores 6,7, the timed lock.
# Results in layer1-out-lucene-ad<sha10>/<cell>/ab-build/. REMOVE WHEN: run_ab_java.sh is removed.
export L1AD=${L1AD:-a3a5d12457}
exec bash "$(cd "$(dirname "$0")" && pwd)/q_time_build.sh"
