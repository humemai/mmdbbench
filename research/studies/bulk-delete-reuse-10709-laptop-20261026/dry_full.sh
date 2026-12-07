#!/usr/bin/env bash
# REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. dry_full.sh: ONE untimed FULL-SHAPE probe (1,000,000 documents, 5 cycles, the real shape) of three runs - native A, jvm A, native B - on cores 14,15, to check that the full shape
# runs (one 500,000-row DELETE transaction, memory under the scope's limit) and to calibrate the estimate. No timed claim. Started through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry_full.sh > dry-full.log 2>&1
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NATIVE_XMX_MB=$(( ${JOB_MEM_GB:-10} * 1024 / 2 )); mkdir -p "$H/dry-full"
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
for spec in "A native" "A jvm" "B native"; do set -- $spec
  s=$(date +%s.%N); bash "$H/run_one.sh" "$1" "$2" > "$H/dry-full/$2.$1.txt" 2>&1; e=$(date +%s.%N)
  echo "$(date +%T) $2 $1 process wall $(python3 -c "print(round($e-$s,1))") s; $(grep -a -c '^CHECK ok' "$H/dry-full/$2.$1.txt") CHECK ok"
done
echo FULLDONE
