#!/usr/bin/env bash
# run_isolation.sh jvm|native   Isolation follow-up of case 4 (isolation.py): does REPEATABLE_READ stop a scan from seeing part of a commit?
# Resumable: a unit with a non-empty results/isolation/<engine>-<unit>.json is skipped. jvm = the released arcadedb-embedded 26.10.2.post1 wheel
# (env ~/build-scratch/isolation-probe-20261025/jvm from envs/jvm), native = the probe's prototype wheel env of run_all.sh.
# Launch (heavy-job discipline, never cores 6,7):
#   cd .../repros/native-columnar-faults-20261025 && HEAVY_CPUS=8-11 NEED_GB=4 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh bash $PWD/run_isolation.sh jvm
#   cd .../repros/native-columnar-faults-20261025 && HEAVY_CPUS=12-15 NEED_GB=4 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh bash $PWD/run_isolation.sh native
set -u
R=$(dirname "$(readlink -f "$0")"); E=${1:?jvm|native}; OUT=$R/results/isolation; mkdir -p "$OUT"
export PROBE_WORK=${PROBE_WORK:-$HOME/build-scratch/isolation-probe-20261025/work}; mkdir -p "$PROBE_WORK"
if [ "$E" = jvm ]; then cd "$HOME/build-scratch/isolation-probe-20261025/jvm" || exit 1; else cd "$HOME/build-scratch/native-columnar-faults-20261025/env" || exit 1; fi
unit() {   # unit NAME iso scan writer reps
  local name=$E-$1; [ -s "$OUT/$name.json" ] && { echo "$(date +%T) skip $name"; return; }
  echo "$(date +%T) start $name"
  ENGINE=$E uv run --frozen python -u "$R/isolation.py" --iso "$2" --scan "$3" --writer "$4" --total 300000 --chunk 10000 --readers 4 --reps "$5" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1 < /dev/null
  echo "$(date +%T) end $name rc=$? $( [ -s "$OUT/$name.json" ] && echo result || echo NO-RESULT )"
}
for I in none rc rr; do unit insert_many-ids-$I $I ids insert_many 5; done
if [ "$E" = jvm ]; then
  for I in none rr; do unit sql-ids-$I $I ids sql 3; done
  for I in none rr; do unit insert_many-count-$I $I count insert_many 5; done
fi
echo "$(date +%T) DONE $E"
