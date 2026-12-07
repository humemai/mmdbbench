#!/usr/bin/env bash
# REMOVE WHEN: the which-package-ab-laptop study is finished. postcheck.sh: plumbing-only (no claim), through ONE quiet_build slot: the synthetic score.py self-test, then a dry run of the two sqlg units whose query counts were raised after the first dry run.
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./postcheck.sh > postcheck.log 2>&1
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
bash ./selftest.sh; echo "selftest rc=$?"
rm -rf "$H/dry-sqlg"; PHASE1=0 P2_UNITS=sqlg_s,sqlg_l OUT2=$H/dry-sqlg bash ./dry.sh; echo "dry-sqlg rc=$?"
