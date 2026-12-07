#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study (README in this folder) is finished and its numbers are published or dropped.
# run_ab_x.sh = the shared body of run_ab_vec.sh (LINE=vec, units vec128 vec768 vec1536 of vec.py, full size) and run_ab_wb.sh (LINE=wb, the which-package units of wb.py, all tiers); those two are one-line wrappers that SOURCE this file (so the queue's process check sees their own name).
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arm sets vec A C R O Q Z, wb A C O Z.
# Same images and arm mechanism as run_ab.sh: one native wheel tree, only libarcadedb.so differs per arm (A = CE -O3 reference, C = CE -O2 shipped, O = Oracle -O3, Q = Oracle -O3 + Vector API, provider panama (vec only; absent when img/Q/SKIP), Z = A again (A/A)).
# Protocol of run_ab.sh (ONE UNIT = one unit of one round, all its arms, under ONE hold of the shared timed lock; night_arm_gate before every timed arm; arm order = the arm string rotated by (k/2) places, REVERSED on odd rounds (ABBA); round 0 dropped by ab.py; tools/ab.py --noise via score_x.py).
# Stop rule (score_x.py exit 3 = WEAK): rounds 0..NROUNDS (default 12), then +2 rounds while WEAK, at most round MAXR (default 20). Deadline / exit codes as run_ab.sh (0 ALLDONE, 75 paused, 1 refused or 3 runs in a row without CHECK ok, 2 round 0 failed its checks).
# Needs img/READY (release-real.sh) AND img/READY.<LINE> (release-x.sh); dry runs (NIGHT_DRY=1) need only img/READY. Env: OUT (default = LINE, relative to this folder), UNITS, NROUNDS, MAXR, CPUS (default 6,7; dry 14,15), SCALE (dry runs only: refused on 6,7), NIGHT_DRY, NIGHT_LOCK, ARMS_OVERRIDE, RUN_TIMEOUT_S.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
case ${LINE:-} in vec) UNITS_ALL=$UNITS_VEC;; wb) UNITS_ALL=$UNITS_WB;; *) echo "run_ab_x.sh: LINE must be vec or wb (use run_ab_vec.sh / run_ab_wb.sh)"; exit 1;; esac
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-20}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export OPT_FROM_RUN_AB=1
[ "$CPUS" = 6,7 ] && [ -n "${SCALE:-}" ] && [ "${SCALE:-1}" != 1 ] && { echo "SCALE is for dry runs only (timed runs use the full size): refusing"; exit 1; }
UL=${UNITS:-$UNITS_ALL}; UL=${UL//,/ }
for u in $UL; do case " $UNITS_ALL " in *" $u "*) ;; *) echo "unknown unit '$u' (known: $UNITS_ALL)"; exit 1;; esac; done
UL=$(for u in $UNITS_ALL; do case " $UL " in *" $u "*) echo "$u";; esac; done | tr '\n' ' '); UL=${UL% }
[ -e "$IMG/READY" ] || { echo "$IMG/READY missing: the images are not released (release-real.sh)"; exit 1; }
[ -n "${NIGHT_DRY:-}" ] || [ -e "$IMG/READY.$LINE" ] || { echo "$IMG/READY.$LINE missing: the line is not released (release-x.sh)"; exit 1; }
AS=$(line_arms "$LINE"); O=${OUT:-$LINE}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
if [ -s "$O/arms.key" ] && [ "$(cat "$O/arms.key")" != "$AS" ]; then echo "$O was started with arms '$(cat "$O/arms.key")', now '$AS': stop (use another OUT)"; exit 1; fi
if [ -s "$O/units.txt" ] && [ "$(cat "$O/units.txt")" != "$UL" ]; then echo "$O was started with units '$(cat "$O/units.txt")', now '$UL': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep_x.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS && nice -n 19 sha256sum -c --quiet SHA256SUMS.x ) || { echo "pinned file changed: stop"; exit 1; }
echo "$AS" > "$O/arms.key"; echo "$UL" > "$O/units.txt"
{ printf 'line %s of oracle-graalvm-eval-laptop-20261101: one native wheel tree %s (wheel sha256 %s), only libarcadedb.so differs per arm (Oracle images: GFTC, internal evaluation only)\nisolate args -Xmx%sm (50%% of RAM, every arm)\narms %s; images:\n' "$LINE" "$TREE" "$WANT_SHA" "$NATIVE_XMX_MIB" "$AS"
  for a in $(echo "$AS" | grep -o .); do printf '  %s  %s  flags %s  ver %s  %s\n' "$a" "$(arm_img "$a")" "$(arm_flags "$a")" "$(arm_ver "$(arm_img "$a")")" "$(sha256sum "$(arm_img "$a")/libarcadedb.so" | cut -d' ' -f1)"; done
  printf 'units %s; python %s, numpy %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' "$UL" "$PYV" "$NP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')"
  cat "$H/SHA256SUMS" "$H/SHA256SUMS.x"; cat "$IMG/IMAGES.sha256" "$IMG/IMAGES-X.sha256" 2> /dev/null; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0; for a in $(echo "$AS" | grep -o .); do [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "${#AS}" ]; }
drop_unit() { local wl=$1 k=$2 a; for a in $(echo "$AS" | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
sweep() { local f p wl k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); wl=${p%%.*}; k=${p##*.}
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # score_x.py: ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free, at low priority
  if night_take; then nice -n 19 $PYI "$H/score_x.py" "$LINE" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 $PYI "$H/score_x.py" "$LINE" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # wl arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local wl=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one_x.sh" "$LINE" "$arm" "$wl" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q -E "^CHECK ok $wl *\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $wl $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm "$AS" "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(echo "$AS" | grep -o .); do grep -a -q -E "^CHECK ok $wl *\$" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { local u; for u in $UL; do unit "$u" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score_x.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^VERDICT" "$O/ab-score.md" | head -80; echo ALLDONE
