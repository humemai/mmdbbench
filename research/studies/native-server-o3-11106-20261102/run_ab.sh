#!/usr/bin/env bash
# REMOVE WHEN: the native-server-o3-11106 study is finished and its table is posted on ArcadeData/arcadedb#11106. run_ab.sh: the timed runner of this study (README.md),
# a copy of ../server-jvm-native-ab-20261022/laptop_run_ab.sh with the arms changed: A = native server image built at -O2 (PR base), B = the same at -O3 (PR head), both
# run identically (srvrun.py); ratio B/A. Same protocol otherwise: containers on cores 6,7 (CPUS) with -m 4g, the HTTP client on cores 4,5 (HELPERS), ABBA (even rounds A,B,
# odd rounds B,A), round 0 dropped by ab.py, rounds 0..ROUNDS (12) then +2 while any figure has < 10 clean pairs, cap MAXR (20); every round holds the shared timed lock
# (night_lib.sh), night_gate before every run, ab.py --noise ~/build-scratch/laptop_noise.jsonl. No insub rounds (INSUB_ROUNDS=0 in version.conf).
# Resumable and deadline-aware as the original. Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (an image missing or not the one build.sh recorded,
# cache build failed, 3 runs in a row without their CHECK lines), 2 = round 0 failed its checks.
# Env: OUT (default ab), CPUS (default 6,7; smoke 14,15), HELPERS (default 4,5; smoke 12,13), ROUNDS, MAXR, CACHE, NIGHT_LOCK, NIGHT_DRY=1 (no gates, no timing claims).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/version.conf"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
CPUS=${CPUS:-6,7}; HELPERS=${HELPERS:-4,5}; T0=${CPUS%,*}; T1=${CPUS#*,}; MAXR=${MAXR:-20}; [ "$MAXR" -lt "$ROUNDS" ] && MAXR=$ROUNDS
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
export CACHE=${CACHE:-$WORK/cache}; mkdir -p "$CACHE"
[ -s "$O/deadline" ] || { [ -n "${NIGHT_DEADLINE:-}" ] && echo "$NIGHT_DEADLINE" > "$O/deadline" || date -d 'tomorrow 01:30' +%s > "$O/deadline"; }
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(cat "$O/deadline")}
ref() { awk -v img="$1" '$1 == "INFO" && $2 == "image" && $3 == img && $4 == "id" {print $5}' "$WORK/build-$2/result.txt" 2> /dev/null; }   # the image id build.sh recorded
REF_A=$(ref "$IMG_A" A); REF_B=$(ref "$IMG_B" B); export REF_A REF_B MEM INSUB_CAP_S CPUS HELPERS; export SRVAB_OWNER=$$
trap 'docker rm -f -v $(docker ps -aq --filter "label=srvab.owner=$SRVAB_OWNER") > /dev/null 2>&1' EXIT
trap 'echo "$(date +%T) terminated"; exit 143' TERM INT HUP
img_ok() { [ -n "$2" ] && [ "$(docker image inspect -f '{{.Id}}' "$1" 2> /dev/null)" = "$2" ]; }
img_ok "$IMG_A" "$REF_A" && img_ok "$IMG_B" "$REF_B" || { echo "image missing or not the one build.sh recorded ($WORK/build-A|B/result.txt): run build.sh A and B first"; exit 1; }
if [ ! -s "$O/arms.txt" ]; then
  { echo "study $(basename "$H") (laptop run); timed containers on cpuset $CPUS, memory cap $MEM (+ --memory-swap), HTTP client on cores $HELPERS; rounds $ROUNDS cap $MAXR; no insub rounds; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
    echo "A -O2 build  $IMG_A  id $REF_A  (sha $SHA_A)"; cat "$WORK/build-A/result.txt"
    echo "B -O3 build  $IMG_B  id $REF_B  (sha $SHA_B)"; cat "$WORK/build-B/result.txt"
    echo "docker: $(docker version -f '{{.Server.Version}}' 2>&1) storage $(docker info -f '{{.Driver}} cgroup {{.CgroupVersion}}' 2>&1)"
    echo "== srvrun.py against its source ../server-jvm-native-ab-20261022/laptop_srvrun.py (only the docstring, the arm lines and the 26.11.1 vector row parsing may differ):"
    diff "$H/../server-jvm-native-ab-20261022/laptop_srvrun.py" "$H/srvrun.py"; } > "$O/arms.txt" 2>&1
fi
taskset -c "$HELPERS" nice -n 10 python3 -I "$H/srvrun.py" --build-cache >> "$O/cache.log" 2>&1 || { echo "request-body cache build failed ($O/cache.log)"; exit 1; }
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { nice -n 19 taskset -c "$HELPERS" python3 -I "$H/to_jsonl.py" "$O"; nice -n 19 taskset -c "$HELPERS" python3 -I "$H/score.py" "$O" --noise "$NOISE" --ab "$TOOLS/ab.py"; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt" 2>/dev/null || echo 0; }
FAILS=0
one() { # one LABEL ARG K: 0 done, 1 night_gate gave up (the caller drops the round); 3 runs in a row without their CHECK lines exit the script
  local lab=$1 arg=$2 k=$3 f=$O/$1.$3 t0 p0 m0 need=$N_CHECKS; [ "$lab" = X ] || [ "$lab" = Y ] && need=1
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_gate || return 1
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  "$H/run_one.sh" "$arg" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"cpus\": \"$CPUS\", \"gate\": 1}" > "$f.meta"
  if [ "$(grep -a -c 'CHECK ok' "$f.txt")" -ge "$need" ]; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $lab round $k: fewer than $need CHECK ok lines ($f.txt)"; [ "$FAILS" -ge 3 ] && { echo "3 runs in a row failed: stop"; exit 1; }; fi
  echo "$(date +%T) $lab round $k done (pkg_c at start $p0, $(awk -v a="$t0" -v b="$(date +%s.%N)" 'BEGIN{printf "%.0f", b-a}') s)"; }
rnd() { # rnd K LABEL1 ARG1 LABEL2 ARG2: even rounds LABEL1,LABEL2, odd rounds LABEL2,LABEL1; the round holds the lock
  local k=$1
  [ -s "$O/$2.$k.meta" ] && [ -s "$O/$4.$k.meta" ] && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  if [ $((k % 2)) = 0 ]; then one "$2" "$3" "$k" && one "$4" "$5" "$k"; else one "$4" "$5" "$k" && one "$2" "$3" "$k"; fi \
    || { night_release; rm -f "$O/$2.$k".* "$O/$4.$k".*; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release; }
mrnd() { rnd "$1" A A B B; }
irnd() { rnd "$1" X A:insub Y B:insub; }
for l in A B X Y; do for f in "$O/$l".*.meta; do [ -e "$f" ] || continue; k=${f%.meta}; k=${k##*.}   # an incomplete pair (a SIGTERM between its two runs) is deleted, so every pair is one uninterrupted stretch
  case $l in A|B) o=$([ $l = A ] && echo B || echo A);; *) o=$([ $l = X ] && echo Y || echo X);; esac
  [ -s "$O/$o.$k.meta" ] || { echo "$(date +%T) round $k of $l has no partner: deleted"; rm -f "$O/$l.$k".*; }; done; done
for k in $(seq 0 "$ROUNDS"); do mrnd "$k"
  [ "$k" = 0 ] && for l in A B; do [ "$(grep -a -c 'CHECK ok' "$O/$l.0.txt" 2>/dev/null)" = "$N_CHECKS" ] || { echo "round 0 failed its checks ($O/$l.0.txt)"; exit 2; }; done; done
analyse; k=$ROUNDS
while [ "$k" -lt "$MAXR" ]; do [ "$(min_clean)" -ge 10 ] && break; mrnd $((k + 1)); [ "$((k + 2))" -le "$MAXR" ] && mrnd $((k + 2)); k=$((k + 2)); analyse; done
[ "$INSUB_ROUNDS" -ge 1 ] && for k in $(seq 0 "$INSUB_ROUNDS"); do irnd "$k"; done
analyse; echo "completed: main rounds to $k, min clean pairs $(min_clean), insub rounds 0..$INSUB_ROUNDS"; cat "$O/summary.txt"; echo ALLDONE
