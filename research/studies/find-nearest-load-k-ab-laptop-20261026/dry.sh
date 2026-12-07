#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started by the ordered lane (MEASURE-QUEUE.txt line dryrun-find-nearest-load-k, MEASURE 0, quiet_build, HEAVY_CPUS=14,15):
#   NEED_GB=8 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Needs the wheels (wheels.sh A, wheels.sh B). Writes data.sha256 the first time (then pin_sums.sh), runs prep.sh (tree identity + correctness differential), then cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock,
# rounds 0..1, SCALE=10 (10,000 vectors, 200 timed queries per block), equal explicit 5 GiB heaps, output in dry/. Waits first until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
if [ ! -s "$H/data.sha256" ]; then ( cd "$FNK_DATA_DIR" && sha256sum sift128-100000/base.npy sift128-100000/q.npy dbpedia-openai3-1536-100000/base.npy dbpedia-openai3-1536-100000/q.npy ) > "$H/data.sha256" && bash "$H/pin_sums.sh"; fi
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/find-nearest-load-k-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry} SCALE=${SCALE:-10} EXTRA_JVM=${EXTRA_JVM:--Xmx5g}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
