#!/usr/bin/env bash
# prep-added-dims.sh: untimed data prep of the two added dimensions (README "Added dimensions (2026-10-26, before any run on them)"). Launch through quiet_build:
#   NEED_GB=3 JOB_MEM_GB=4 bash ../../tools/quiet_build.sh bash $PWD/prep-added-dims.sh > prep-added-dims.out 2>&1
# REMOVE WHEN: the added cells are scored into the README.
set -u; . "$(dirname "$0")/env.sh"
for ds in dbpedia-openai3-768 dbpedia-openai3-256; do py "$HERE/prep_data.py" "$ds" 100000 1000 "$DATA" || { echo "PREP FAILED $ds"; exit 1; }; done
echo "PREP-ADDED-DONE"
