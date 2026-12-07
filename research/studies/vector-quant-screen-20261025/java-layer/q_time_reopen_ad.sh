#!/usr/bin/env bash
# q_time_reopen_ad.sh: laptop night-queue entry for the TIMED reopen study on the AD variant (README "Re-pin 2026-10-29"). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=reopen-ad-<cell-id> SCRIPT=q_time_reopen_ad.sh CELL=<cell>
# q_time_reopen.sh with the ArcadeDB jars swapped to upstream main L1AD (default a3a5d12457). Needs prep_ad_cell.sh CELL first (it rebuilds the ad databases on main's engine: the float storage format changed in #10904).
# Results in layer1-out-ext-ad<sha10>/<cell>/ab-reopen/. REMOVE WHEN: run_ab_ext.sh is removed.
export L1AD=${L1AD:-a3a5d12457}
exec bash "$(cd "$(dirname "$0")" && pwd)/q_time_reopen.sh"
