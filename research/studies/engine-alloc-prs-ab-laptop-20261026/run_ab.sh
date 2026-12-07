#!/usr/bin/env bash
# REMOVE WHEN: the upstream PRs #10682 and #10681 are merged or withdrawn and the numbers are in them (engine-alloc-prs-ab-laptop-20261026, README in this folder).
# run_ab.sh (timed): do the two open allocation PRs of ArcadeData/arcadedb change engine SPEED? Arms (pairs.txt): A = upstream main 9b7cd9a5eb, B = PR #10682 head f9a1848199, C = PR #10681 head 0cb8efb30b, D = B+C merged (bench-only commit), Z = A again (A/A control).
# Two JVM families as separate gating families (docker, cores $CPUS, nice 0): g1 = JDK 25 default G1, -Xmx4g in 5g (what the arcadedb-jvm wheel runs, no compact object headers), ser = JDK 21 -XX:+UseSerialGC -Xmn48m, -Xmx3g in 4g (the model of the native library, as in the 10661 study).
# One run = one JVM (LsmScanAlloc.java): 2M-row setup, W1 unique-key inserts, W2 filtered scans, W3 indexed lookups; the three workloads share the setup, each prints its own wall and allocation (README.md).
# One UNIT = one family of one round, all 5 arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first wait until
# the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string rotated by (k/2) positions and REVERSED on odd rounds (ABBA over blocks of rounds); ab.py drops round 0.
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until the rule's figures are all not weak, at most round MAXR (default 30). Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole
# and the script exits 75; at every start a unit with only some of its timed runs finished (a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file or jar changed, 3 runs in a row without CHECK ok, score.py crashed), 2 = round 0 failed its checks or a library is missing and its build failed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway),
# BASE_N / W1_N / PER_TX / CHUNK / SCANS / LOOK (dry runs: smaller shapes), FAMS (default "g1 ser"), TMO.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N; TOOLS=$H/../../tools
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; FAMS=${FAMS:-g1 ser}
BASE_N=${BASE_N:-2000000}; W1_N=${W1_N:-300000}; PER_TX=${PER_TX:-10000}; CHUNK=${CHUNK:-100000}; SCANS=${SCANS:-3}; LOOK=${LOOK:-500000}
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D"
fam_cfg() { case $1 in g1) JDK=25; XMX=4g; MEM=5g; JF="-XX:-UseCompactObjectHeaders";; ser) JDK=21; XMX=3g; MEM=4g; JF="-XX:+UseSerialGC -Xmn48m";; *) echo "unknown family $1"; exit 1;; esac; }
ensure() { libdir "$1" > /dev/null || NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash "$TOOLS/quiet_build.sh" bash "$H/build.sh" "$1" > "$H/build-$1.log" 2>&1; libdir "$1"; }
for a in A B C D; do l=$(ensure "$(arm_sha $a)") || { echo "no library for arm $a $(arm_sha $a) (see build-$(arm_sha $a).log)"; exit 2; }; eval "L$a=\$l"; done
ej() { ls "$1"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1; }
PIN=""; for a in A B C D; do eval "l=\$L$a"; PIN="$PIN$(sha256sum "$(ej "$l")" | cut -c1-64) $a $(arm_sha $a)
"; done; PIN="$PIN$(sha256sum "$PROG" | cut -c1-64) LsmScanAlloc.java"
if [ -s "$O/jars.sha" ]; then [ "$(cat "$O/jars.sha")" = "$PIN" ] || { echo "pinned jar or program changed since the first round: stop (jars.sha)"; exit 1; }; else echo "$PIN" > "$O/jars.sha"; fi
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
printf 'arms: A=%s (%s) B=%s C=%s D=%s Z=A again\nfamilies %s: g1 = JDK 25 image eclipse-temurin:25-jdk default G1 -Xmx4g -m 5g -XX:-UseCompactObjectHeaders; ser = JDK 21 image eclipse-temurin:21-jdk -XX:+UseSerialGC -Xmn48m -Xmx3g -m 4g\nshape base=%s w1=%s perTx=%s chunk=%s scans=%s look=%s\ncpus %s nice 0; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$(arm_sha A)" "$LA" "$(arm_sha B)" "$(arm_sha C)" "$(arm_sha D)" "$FAMS" "$BASE_N" "$W1_N" "$PER_TX" "$CHUNK" "$SCANS" "$LOOK" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$O/jars.sha" "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local fam=$1 k=$2 a; for a in A B C D Z; do [ -s "$D/$fam.$a.$k.txt" ] && [ -s "$D/$fam.$a.$k.meta" ] || return 1; done; return 0; }
drop_unit() { local fam=$1 k=$2 a; for a in A B C D Z; do rm -f "${D:?}/$fam.$a.$k".{txt,meta,raw,stderr}; done; }
sweep() { local f p fam k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); fam=${p%%.*}; k=${p##*.}
  timed_done "$fam" "$k" || { echo "$(date +%T) unit $fam round $k incomplete from an earlier start: deleted"; drop_unit "$fam" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # score.py (ab.py figures, ab-score.md, ab.txt, weak.txt); under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # fam arm k: 0 done, 1 night_arm_gate gave up or the memory gate skipped (drop the unit); exits 1 after three runs in a row without CHECK ok
  local fam=$1 arm=$2 k=$3 f=$D/$1.$2.$3 lib t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  case $arm in B) lib=$LB;; C) lib=$LC;; D) lib=$LD;; *) lib=$LA;; esac
  fam_cfg "$fam"
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  # shellcheck disable=SC2086
  ( export CORES=$CPUS NICE=0 XMX MEM TMO=${TMO:-2700} GATE_WAIT=${GATE_WAIT:-1800} JVMFLAGS="$JF"; "$RUN1" "$PROG" "$lib" "$JDK" "$f" "$fam" $BASE_N $W1_N $PER_TX $CHUNK $SCANS $LOOK > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q '^# SKIPPED' "$f.txt" 2> /dev/null; then rm -f "$f".{txt,meta,raw,stderr}; return 1; fi
  if grep -a -q '^# exit 0' "$f.txt" 2> /dev/null && grep -a -q '^CHECK ok lsmscan' "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $fam $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt, $f.raw)"; fi
  echo "$(date +%T) $fam $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # fam k
  local fam=$1 k=$2 a
  timed_done "$fam" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $fam round $k not started"; analyse; exit 75; }
  for a in $(perm ABCDZ "$k" | grep -o .); do
    timed "$fam" "$a" "$k" || { night_release; drop_unit "$fam" "$k"; echo "$(date +%T) $fam round $k dropped (gate gave up or memory gate)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in A B C D Z; do grep -a -q '^CHECK ok lsmscan' "$D/$fam.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($fam $a)"; exit 2; }; done; fi; }
round() { local fam; for fam in $FAMS; do unit "$fam" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -80; echo ALLDONE
