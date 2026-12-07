#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished and its figures are in the native-image report / the upstream post. laptop_run_ab.sh: the LAPTOP runner of this study (README "Laptop run"); the mini files (mini_*.sh, lane_lib.sh) are untouched.
# Same protocol as README.md (arms A JVM image defaults, B native image, ratio B/A; fairness rules; ABBA: even rounds A,B, odd rounds B,A; round 0 dropped by ab.py; rounds 0..ROUNDS (12), then +2 while any figure has < 10 clean pairs, cap MAXR (20);
# then the insub rounds X/Y 0..INSUB_ROUNDS (9), cap INSUB_CAP_S (90)). Arm C is not run. Laptop differences: containers on cores 6,7 (CPUS) with -m 4g, the HTTP client on cores 4,5 (HELPERS; on mini it ran on helper cores 16-19),
# every ROUND (a pair) holds the shared timed lock (night_lib.sh night_take/night_release), night_gate runs before every run, ab.py scores with --noise ~/build-scratch/laptop_noise.jsonl.
# Resumable: finished runs are skipped, a round with only one of its two runs is deleted at the start. Deadline: no round starts after $NIGHT_DEADLINE (default: the stored $OUT/deadline, else tomorrow 01:30 KST, then stored); a round that cannot
# finish by DEADLINE + 30 min (night_gate gave up) is deleted whole. Exit 0 = ALLDONE, 75 = paused at the deadline (start it again), 1 = refused (image digest differs, cache build failed, 3 runs in a row without their CHECK lines), 2 = round 0 failed its checks.
# Env: OUT (default laptop-ab, relative to this folder), CPUS (default 6,7; dry runs 14,15), HELPERS (default 4,5; dry runs 12,13), ROUNDS, MAXR, INSUB_ROUNDS, INSUB_CAP_S, CACHE, NIGHT_LOCK (dry runs: a throwaway), NIGHT_DRY=1 (no gates, no timing claims).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/version.conf"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
CPUS=${CPUS:-6,7}; HELPERS=${HELPERS:-4,5}; T0=${CPUS%,*}; T1=${CPUS#*,}; MAXR=${MAXR:-20}; [ "$MAXR" -lt "$ROUNDS" ] && MAXR=$ROUNDS
O=${OUT:-laptop-ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
export CACHE=${CACHE:-$HOME/build-scratch/srvab-cache-laptop-20261023}; mkdir -p "$CACHE"
[ -s "$O/deadline" ] || { [ -n "${NIGHT_DEADLINE:-}" ] && echo "$NIGHT_DEADLINE" > "$O/deadline" || date -d 'tomorrow 01:30' +%s > "$O/deadline"; }
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(cat "$O/deadline")}
REF_JVM=${IMG_JVM%%:*}@$DIGEST_JVM; REF_NATIVE=${IMG_NATIVE%%:*}@$DIGEST_NATIVE; export REF_JVM REF_NATIVE MEM VER INSUB_CAP_S CPUS HELPERS; export SRVAB_OWNER=$$
trap 'docker rm -f -v $(docker ps -aq --filter "label=srvab.owner=$SRVAB_OWNER") > /dev/null 2>&1' EXIT
trap 'echo "$(date +%T) terminated"; exit 143' TERM INT HUP
img_ok() { docker image inspect -f '{{json .RepoDigests}}' "$1" 2> /dev/null | grep -q "${2#sha256:}"; }
img_ok "$REF_JVM" "$DIGEST_JVM" && img_ok "$REF_NATIVE" "$DIGEST_NATIVE" || { echo "image missing or its digest differs from version.conf (docker pull by digest first; untimed, through quiet_build)"; exit 1; }
[ -z "$(diff <(sed 's/>= 0.70/>= 0.95/' "$H/laptop_srvrun.py") "$H/srvrun.py")" ] || { echo "laptop_srvrun.py differs from srvrun.py by more than the recall floor: stop"; exit 1; }
if [ ! -s "$O/arms.txt" ]; then   # the PrintFlagsFinal container runs on the HELPER cores (2 cpus like the lane), never on the timed cores
  { echo "study $(basename "$H") (laptop run) version $VER; timed containers on cpuset $CPUS, memory cap $MEM (+ --memory-swap), HTTP client on cores $HELPERS (mini: helper cores 16-19); rounds $ROUNDS cap $MAXR, insub rounds $INSUB_ROUNDS cap ${INSUB_CAP_S} s; arm C not run; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
    echo "A JVM image  $REF_JVM   id $(docker image inspect -f '{{.Id}}' "$REF_JVM")   digests $(docker image inspect -f '{{json .RepoDigests}}' "$REF_JVM")"
    echo "B native img $REF_NATIVE   id $(docker image inspect -f '{{.Id}}' "$REF_NATIVE")   digests $(docker image inspect -f '{{json .RepoDigests}}' "$REF_NATIVE")"
    echo "docker: $(docker version -f '{{.Server.Version}}' 2>&1) storage $(docker info -f '{{.Driver}} cgroup {{.CgroupVersion}}' 2>&1)"
    echo "== JVM image defaults as the container sees them (-m $MEM, a 2-cpu cpuset on the helper cores; the image's own ARCADEDB_OPTS_GC / ARCADEDB_OPTS_MEMORY)"
    taskset -c "$HELPERS" nice -n 10 docker run --rm --cpuset-cpus "$HELPERS" -m "$MEM" --memory-swap "$MEM" --entrypoint sh "$REF_JVM" -c 'echo "ARCADEDB_OPTS_GC=$ARCADEDB_OPTS_GC ARCADEDB_OPTS_MEMORY=$ARCADEDB_OPTS_MEMORY"; java $ARCADEDB_OPTS_GC $ARCADEDB_OPTS_MEMORY -XX:+PrintFlagsFinal -version 2>&1 | grep -E " (MaxHeapSize|InitialHeapSize|ConcGCThreads|ParallelGCThreads|ActiveProcessorCount|UseZGC|UseG1GC|CICompilerCount) "' 2>&1
    echo "== native image: no heap flag is passed (image default); srvrun.py prints any heap line of the server log as INFO server_log:"; } > "$O/arms.txt" 2>&1
fi
taskset -c "$HELPERS" nice -n 10 python3 -I "$H/laptop_srvrun.py" --build-cache >> "$O/cache.log" 2>&1 || { echo "request-body cache build failed ($O/cache.log)"; exit 1; }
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
  "$H/laptop_run_one.sh" "$arg" > "$f.txt"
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
