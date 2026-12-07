#!/bin/bash
# Runs every probe on the official 26.10.1 wheel (venv) and on 26.9.1 from PyPI (venv-old); sysdate under two JVM zones.
# Sequential, one JVM at a time, pinned to cores 4-5, thread pools capped.
R=$BUILD_SCRATCH/release-rehearsal-26101
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 PROBE_TMP=$R/probe-tmp
mkdir -p $R/probe-tmp
out=$R/results/probes.jsonl; : > $out
for pair in "26.9.1:venv-old" "26.10.1:venv"; do
  label=${pair%%:*}; venv=${pair##*:}
  nice -n 10 taskset -c 4-5 $R/$venv/bin/python $R/probes.py $label $(grep -E '^def ' $R/probes.py | sed -E 's/def ([a-z_0-9]+)\(.*/\1/' | grep -v -E '^(probe|newdb|rows|cnt|attempt|main)$' | grep -v sysdate_utc_offset_8892) >> $out 2>> $R/logs/probes-$label.err
  for tz in Asia/Seoul UTC; do
    TZ=$tz nice -n 10 taskset -c 4-5 $R/$venv/bin/python $R/probes.py "$label" sysdate_utc_offset_8892 >> $out 2>> $R/logs/probes-$label.err
  done
done
echo "probes done" >> $R/logs/probes.done
