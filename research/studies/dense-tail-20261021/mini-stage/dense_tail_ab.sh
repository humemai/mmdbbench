#!/usr/bin/env bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped. Installed on mini 2026-10-21 (run by jobs/bindings_job.sh, mini-ab-prep/QUEUE.md).
# dense_tail_ab.sh: interleaved A/B of the cold-pass tail of the l3d dense search under page-cache pressure, on a prebuilt 1M SIFT LSM_VECTOR database (the lane's DDL).
# Arms (4 per round, Latin-square order so every pair meets both orders equally): old = 26.10.2 (conf/oldsha) defaults; new = newest main (conf/newsha) defaults;
# new10 / new2 = main with -Darcadedb.freePageRAM=10 / 2 (the control: how much of the read cache one eviction run drops; default 50). All arms: -Darcadedb.maxPageRAM=640
# (6144 MB page cache / 7230 MB data on the mini 10M fp32 cell = 0.85 -> 0.85 x 806 MB = 685 -> 640), heap 4g in 6g, cores = the stage's timed cores.
# One run = fresh copy of the database, OS page cache of the copy dropped (dd oflag=nocache), fresh JVM: open, 20 held-out warm-up queries, then 980 timed (pass 1) and
# 980 new queries (pass 2). Figures: pass-1 p99 ms, pass-1 p50 ms (ab.py per pair). Round 0 = warm-up (dropped by ab.py). Rounds 1..NR then top-up until every pair has WANT clean pairs.
# PREP (once, untimed, part of this job): build the 1M database per jar set with DenseTail build (parallelism 1 on 2 cpus: about 30 min each).
# Env: DRY=1 (laptop: cores 12,13, arms new+new2 only, one round, uses the laptop 1M database /work/f32 for both).
# LAPTOP=1 (laptop full run, added 2026-10-22, see LAPTOP.md): cores 6,7 (the laptop's timed lane), all four arms, Latin square, prep builds included, gated on tools/quiet_gate.py (waits while ~/build-scratch/.laptop-quiet exists)
# and the 65 C x86_pkg_temp gate (thermal_zone7); --noise ~/build-scratch/laptop_noise.jsonl. Jars are copied once into $SC/jars-{old,new} from OLDLIB_SRC / NEWLIB_SRC. Mini mode (neither variable set) is unchanged.
set -u
H=$(cd "$(dirname "$0")" && pwd)
if [ -n "${DRY:-}" ]; then
  CORES=12,13; OLDLIB=$HOME/build-scratch/jars-2eed9d4a93/arcadedb-lib; NEWLIB=$OLDLIB; DATA=$HOME/bench-data/dense1m; SC=$HOME/build-scratch/dense-tail-dry; ARMS="new new2"; NR=1; WANT=1; NMAX=1; GATE_C=99; GATE_CAP_S=0; PREPDB=$HOME/build-scratch/dense-tail-work/f32
  PERMS=("new new2")
elif [ -n "${LAPTOP:-}" ]; then
  CORES=6,7; SC=${DT_SC:-$HOME/build-scratch/dense-tail-laptop}; DATA=${DT_DATA:-$HOME/bench-data/dense1m}
  OLDLIB_SRC=${OLDLIB_SRC:-$HOME/build-scratch/jars-e5040d0339/arcadedb-lib}
  NEWLIB_SRC=${NEWLIB_SRC:-$BUILD_SCRATCH/sync-7f65a6e642/src/package/target/arcadedb-26.11.1-SNAPSHOT-base.dir/arcadedb-26.11.1-SNAPSHOT/lib}
  OLDLIB=$SC/jars-old/lib; NEWLIB=$SC/jars-new/lib
  mkdir -p "$SC/jars-old" "$SC/jars-new"; [ -s "$OLDLIB/.copied" ] || { rm -rf "$OLDLIB"; cp -r "$OLDLIB_SRC" "$OLDLIB" && touch "$OLDLIB/.copied"; }; [ -s "$NEWLIB/.copied" ] || { rm -rf "$NEWLIB"; cp -r "$NEWLIB_SRC" "$NEWLIB" && touch "$NEWLIB/.copied"; }
  TEMP_FILE=/sys/class/thermal/thermal_zone7/temp; GATE_C=65; GATE_CAP_S=300; QG=$(cd "$H/../../../tools" && pwd)/quiet_gate.py
  ARMS="old new new10 new2"; NR=${NR:-12}; WANT=${WANT:-10}; NMAX=${NMAX:-22}
  PERMS=("old new new10 new2" "new new10 new2 old" "new10 new2 old new" "new2 old new new10")
else
  . "$HOME/ab-2610/conf/env.sh"; CORES=$AB_CPUS; SC=$AB/scratch/dt; DATA=${DT_DATA:-$AB/scratch/dense1m}
  OLD=$(cat "$AB/conf/oldsha"); NEW=$(cat "$AB/conf/newsha"); OLDLIB=$AB/scratch/jars-$OLD/arcadedb-lib; NEWLIB=$AB/scratch/jars-$NEW/arcadedb-lib
  ARMS="old new new10 new2"; NR=${NR:-12}; WANT=${WANT:-10}; NMAX=${NMAX:-22}
  PERMS=("old new new10 new2" "new new10 new2 old" "new10 new2 old new" "new2 old new new10")
  QG=$AB/tools/quiet_gate.py
fi
O=${DT_OUT:-$SC/out}; mkdir -p "$O" "$SC/classes" "$SC/db"
CPUSET=$CORES
temp() { echo $(( $(cat "${TEMP_FILE:-/sys/class/thermal/thermal_zone1/temp}") / 1000 )); }
thr() { local s=0 c; for c in ${CORES//,/ }; do s=$(( s + $(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms 2>/dev/null || echo 0) )); done; echo $s; }
lib() { case $1 in old) echo $OLDLIB;; *) echo $NEWLIB;; esac; }
opts() { case $1 in new10) echo "-Darcadedb.freePageRAM=10";; new2) echo "-Darcadedb.freePageRAM=2";; *) echo "";; esac; }
D() { local libdir=$1; shift; docker run --rm --name "mab-dt-$$-$RANDOM" --cpuset-cpus "$CPUSET" --user "$(id -u):$(id -g)" --memory 6g -e HOME=/tmp \
  -v "$libdir:/alib:ro" -v "$DATA:/data:ro" -v "$H:/src:ro" -v "$SC:/sc" -w /sc eclipse-temurin:25-jdk "$@"; }
JAVAC='javac --add-modules jdk.incubator.vector -cp "/alib/*" -d /sc/classes-$TAG /src/Npy.java /src/DenseTail.java'
prep() { # prep ARM-LIBTAG LIBDIR: compile against the jar set and build the 1M database once
  local tag=$1 libdir=$2; mkdir -p "$SC/classes-$tag"
  [ -s "$SC/classes-$tag/DenseTail.class" ] || D "$libdir" bash -c "TAG=$tag; $JAVAC" > "$O/javac-$tag.log" 2>&1
  [ -n "${DRY:-}" ] && return 0
  [ -s "$SC/db/$tag/.built" ] && return 0
  rm -rf "$SC/db/$tag"; mkdir -p "$SC/db/$tag"
  D "$libdir" java -Xmx4g -Xms2g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/sc/classes-$tag:/alib/*" DenseTail build /sc/db/$tag/db /data/sift_train.npy 1000000 NONE false build-$tag > "$O/build-$tag.log" 2>&1 \
    && touch "$SC/db/$tag/.built"
}
run1() { # run1 ARM K
  local arm=$1 k=$2 tag; local f=$O/$arm.$k; [ -s "$f.txt" ] && grep -q '"event":"pass","tag":"dt","pass":2' "$f.txt" && return 0
  [ "$arm" = old ] && tag=old || tag=new; local libdir; libdir=$(lib $arm); local src
  if [ -n "${DRY:-}" ]; then src=$PREPDB; else src=$SC/db/$tag/db; fi
  [ -z "${DRY:-}" ] && { python3 -I "$QG" 30 900 || true; }
  local g0=$SECONDS; while [ "$(temp)" -gt "${GATE_C:-70}" ] && [ $((SECONDS - g0)) -lt "${GATE_CAP_S:-600}" ]; do sleep 5; done
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  rm -rf "$SC/run"; mkdir -p "$SC/run"; cp -r "$src" "$SC/run/db"
  D "$libdir" bash -c "for f in /sc/run/db/*; do [ -f \"\$f\" ] && dd of=\"\$f\" oflag=nocache conv=notrunc,fdatasync count=0 2>/dev/null; done; \
     nice -n 0 java -Xmx4g -Xms2g -XX:+UseCompactObjectHeaders -Darcadedb.maxPageRAM=640 $(opts $arm) -Dpasses=2 --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
     -cp /sc/classes-$tag:/alib/* DenseTail query /sc/run/db /data/sift_test.npy dt" 2>&1 | grep -a -o 'RESULT .*' > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; rm -rf "$SC/run"
  echo "$(date +%T) $arm r$k: $(grep -a -o '"tag":"dt","pass":1,[^}]*' "$f.txt" | grep -o '"p50_ms":[0-9.]*,"p95_ms":[0-9.]*,"p99_ms":[0-9.]*')"
}
round() { local k=$1 order; order=${PERMS[$((k % ${#PERMS[@]}))]}; for a in $order; do run1 $a $k; done; }
prep new "$NEWLIB"; [ -z "${DRY:-}" ] && prep old "$OLDLIB"
for ((k=0; k<=NR; k++)); do round $k; done
while :; do res=$(python3 -I "$H/to_jsonl_dt.py" "$O" --clean); mc=$(echo "$res" | sed -n 's/^MINCLEAN //p'); [ "${mc:-0}" -ge "$WANT" ] && break; [ "$k" -gt "$NMAX" ] && break; round $k; k=$((k+1)); done
echo "$res" > "$O/verdicts.txt"; echo "$res"; echo ALLDONE > "$O/ALLDONE"; [ -n "${LAPTOP:-}" ] && echo ALLDONE > "$H/laptop-ALLDONE"; echo ALLDONE
