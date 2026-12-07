#!/usr/bin/env bash
# REMOVE WHEN: the quant-matrix rerun is fetched and scored (README 'Rerun 2026-10-24'). Wrapper: the slim rerun of quant-matrix with turbo off. Arms NONE PQ10 PQ30 only (the user's decision 2026-10-24: ArcadeDB's own INT8, BINARY and ENC8 are out of the timed matrix),
# new out dir out/quant-matrix-20261024, tag quant-matrix-r2 (skip file conf/skip-quant-matrix-r2). Same tiers (t1 IN 0.95, t2 OUT 0.95, build-ab, t3, t4); no untimed build-extra / memory probes / build-mem (QM_SLIM=1 in mini_driver.sh). Run only through fallback_stage.sh quant-matrix-r2.
export QM_SLIM=1 QM_STUDY=quant-matrix-20261024 QM_TAG=quant-matrix-r2 ARMS="NONE PQ10 PQ30" ARMS_T12="NONE PQ10 PQ30" MEMARMS="NONE PQ10 PQ30" BARMS="NONE PRODUCT"
exec bash "$(cd "$(dirname "$0")" && pwd)/mini_driver.sh"
