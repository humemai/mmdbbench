#!/usr/bin/env bash
# pairs.sh N: N alternating pairs on cores 0-3: the lane's Python path (py_lane.py, official 26.10.1 wheel, lane+raw arms)
# then the Java driver (official 26.10.1 jars, JDK 25) -- all timed work on P cores 0-3, nothing else timed meanwhile.
H=$(dirname "$(readlink -f "$0")"); W=~/hunt-work/commit-20261008; N=${1:-7}
WHL=~/build-scratch/repin-official-26101/wheel3/arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl
L=~/build-scratch/repin-official-26101/lib-official
for i in $(seq 1 $N); do
  echo "== pair $i $(date -u +%T) pkgC=$(( $(cat /sys/class/thermal/thermal_zone*/temp | sort -n | tail -1) / 1000 ))" | tee -a $H/out/pairs.txt
  taskset -c 0-3 uv run --no-project --python 3.12 --with $WHL python -I $H/src/py_lane.py $W/pydb 9 2000 1000 2>&1 | grep -E '^PY(RESULT|ENV)|Error|Trace' | tee -a $H/out/pairs.txt
  $H/run.sh $L 25 pairs-java-$i 9 4 1000 lane,ro,ins,upd 2>&1 | grep -E '^RESULT|^ENV' | tee -a $H/out/pairs.txt
done
