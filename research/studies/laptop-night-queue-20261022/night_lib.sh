# REMOVE WHEN: the campaign ends (December) or the laptop timed queue is retired. Sourced by night_queue.sh and by every study's run_ab.sh in the queue (README.md here).
# One shared lock decides who times on the laptop's cores 6-7: every queued study (per ROUND, a pair or triple of runs, minutes) and any study started by hand; studies simply interleave by round.
# The 03:00 nightly A/B (nightly/nightly-ab.sh) is RETIRED (DECISIONS #209); its priority path stays here, inert: it would write $NIGHT_WANT and a queue round that has not started waits for it.
# NIGHT_DEADLINE (epoch seconds, set by night_queue.sh) is a ROLLING deadline, runner start + 12 h (DECISIONS #209): no new round after it; a round already started may wait in its gates until DEADLINE + 30 min, then it is dropped whole and the study exits 75 (the next runner start resumes it).
NIGHT_LOCK=${NIGHT_LOCK:-$HOME/build-scratch/laptop-timed.lock}     # flock(1) target, fd 8 inside a study
NIGHT_WANT=${NIGHT_WANT:-$HOME/build-scratch/laptop-timed.want}     # written by the nightly: its pid; stale when the pid is dead or the file is older than 8 h
NIGHT_FLAG=$HOME/build-scratch/.laptop-quiet                          # quiet_build.sh's flag (a heavy job runs: no new timed run)
night_pkg_thermal() { # path of the package temperature file: the thermal zone whose TYPE is x86_pkg_temp (the zone number is not stable, zone8 was once the Wi-Fi card; startup_check.sh does the same); thermal_zone7 when none matches
  local t r=${NIGHT_THERMAL_ROOT:-/sys/class/thermal}; t=$(grep -l '^x86_pkg_temp$' "$r"/thermal_zone*/type 2> /dev/null | head -1)
  if [ -n "$t" ]; then echo "$(dirname "$t")/temp"; else echo "$r/thermal_zone7/temp"; fi; }
NIGHT_THERMAL=${NIGHT_THERMAL:-$(night_pkg_thermal)}                    # the start gate's sensor (tests point it at a file)
NIGHT_ARM_REF_C=                                                        # night_arm_gate's reference: the start temperature of the first arm of the current lock hold (a plain shell variable of the study)
NIGHT_TOOLS=${NIGHT_TOOLS:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../tools" && pwd)}
night_now() { date +%s; }
night_wanted() { # 0 while the nightly waits for or holds the lock
  [ -s "$NIGHT_WANT" ] || return 1
  local p; p=$(cat "$NIGHT_WANT" 2>/dev/null); kill -0 "$p" 2>/dev/null || return 1
  [ $(( $(night_now) - $(stat -c %Y "$NIGHT_WANT") )) -lt 28800 ]
}
night_take() { # night_take: wait for the lock (fd 8), return 1 when the deadline passes first. Call once per round, night_release after it.
  exec 8>"$NIGHT_LOCK"
  while :; do
    [ "$(night_now)" -ge "${NIGHT_DEADLINE:-0}" ] && { exec 8>&-; return 1; }
    night_wanted && { sleep 15; continue; }
    if flock -w 30 8; then night_wanted && { flock -u 8; continue; }; NIGHT_ARM_REF_C=; return 0; fi
  done
}
night_release() { flock -u 8 2>/dev/null; exec 8>&-; NIGHT_ARM_REF_C=; }
night_pinned_wait() { # night_pinned_wait: (2026-10-25) before a timed run, wait while a busy process tree OTHER than the caller's is pinned inside the timed cores 6,7 (a container of the previous study
  # still shutting down, a job started by hand, a second study without the lock): tools/timed_idle.py reads /proc live, with laptop_noise.py's own definition of a busy pinned tree. Waits at most
  # NIGHT_PINNED_CAP_S (default 120 s), logging once on entry and once at the cap; at the cap the run goes on (ab.py drops the round as a COLLISION and marks the study weak). Fail-open: no tool, or an
  # error inside it (exit 2), counts as idle, so this check can never stop a study. $NIGHT_OWN_PIDS (comma or space separated) lists roots of the study's own that are not its descendants (a server container's containerd-shim pid).
  [ -f "$NIGHT_TOOLS/timed_idle.py" ] || return 0
  local p0=$SECONDS out rc cap=${NIGHT_PINNED_CAP_S:-120} said=
  while :; do
    out=$(python3 -I "$NIGHT_TOOLS/timed_idle.py" --own $$ 2> /dev/null); rc=$?
    [ $rc = 1 ] || return 0
    [ -n "$said" ] || { echo "$(date +%T) night_gate: another busy process tree is pinned inside the timed cores ($out): waiting up to $cap s for it to go idle" >&2; said=1; }
    [ $((SECONDS - p0)) -ge "$cap" ] && { echo "$(date +%T) night_gate: still busy after $cap s ($out): running anyway, ab.py will flag the round" >&2; return 0; }
    sleep 3
  done
}
night_gate() { # night_gate: before every timed run. Waits while quiet_build's flag exists, then tools/quiet_gate.py (sampler quiet 30 s, at most 900 s), then the 65 C start gate (thermal_zone7, 300 s cap).
  # Returns 1 when DEADLINE + 30 min passes while waiting (the caller drops the round). NIGHT_DRY=1: no gates (dry runs, no timed claims).
  [ -n "${NIGHT_DRY:-}" ] && return 0
  local hard=$(( ${NIGHT_DEADLINE:-0} + 1800 )) rc
  while :; do
    while [ -e "$NIGHT_FLAG" ]; do [ "$(night_now)" -ge "$hard" ] && return 1; sleep 30; done
    # 2026-10-23: quiet_gate.py also checks the timed lock. QUIET_GATE_REQUIRE_LOCK=1: a caller that did not night_take gets exit 4 (a study that times without the lock
    # contaminated four studies that night): refuse loudly. Exit 3 (lock held by ANOTHER process past a cap) and 124 (the timeout, the quiet flag appeared) mean wait: loop.
    timeout 1000 env QUIET_GATE_REQUIRE_LOCK=1 python3 -I "$NIGHT_TOOLS/quiet_gate.py" 30 900; rc=$?
    [ $rc = 0 ] && break
    [ $rc = 4 ] && { echo "$(date +%T) night_gate: the timed lock is not held by this run (no night_take): refusing to time" >&2; exit 4; }
    [ $rc = 1 ] && { echo "$(date +%T) quiet gate timed out (noise only; the lock was ours or free), running anyway" >&2; break; }
    [ $rc = 3 ] && sleep 15
    [ "$(night_now)" -ge "$hard" ] && return 1
  done
  night_pinned_wait
  local g0=$SECONDS; while [ $(( $(cat "$NIGHT_THERMAL") / 1000 )) -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  return 0
}
night_temp_c() { # package temperature in whole C from $NIGHT_THERMAL; status 1 and no output when the sensor cannot be read (every caller fails open)
  local m; m=$(cat "$NIGHT_THERMAL" 2> /dev/null) || return 1; case $m in ''|*[!0-9]*) return 1;; esac; echo $((m / 1000)); }
night_cool_to() { # night_cool_to REF_C [TOL_C=2] [CAP_S=120]: (2026-10-25) wait until the package is at most REF_C + TOL_C, polling every NIGHT_COOL_POLL_S (1 s), at most CAP_S seconds. NEVER fails and never hangs a study: at the cap it logs
  # both temperatures and goes on (tools/ab.py then drops the pair if the two arms still started more than 5 C apart); an unreadable sensor counts as cool. It only cools: a package already below REF_C - TOL_C is logged, not heated.
  local ref=$1 tol=${2:-2} cap=${3:-120} c0=$SECONDS t note=
  t=$(night_temp_c) || return 0
  while [ "$t" -gt $((ref + tol)) ] && [ $((SECONDS - c0)) -lt "$cap" ]; do sleep "${NIGHT_COOL_POLL_S:-1}"; t=$(night_temp_c) || return 0; done
  [ "$t" -gt $((ref + tol)) ] && note=", cap reached: going on, ab.py drops the pair if the start temperatures stay more than 5 C apart"
  [ "$t" -lt $((ref - tol)) ] && note=", below the reference (not heated)"
  echo "$(date +%T) night_cool_to: package $t C, reference $ref C (+/- $tol C), waited $((SECONDS - c0)) s of at most $cap s$note" >&2; return 0
}
night_arm_ref_from_meta() { # night_arm_ref_from_meta FILE.meta: an arm finished earlier in this lock hold (a resumed round) donates its recorded pkg_c as the reference, unless one is set
  [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$(sed -n 's/.*"pkg_c": *\([0-9][0-9]*\).*/\1/p' "$1" 2> /dev/null | head -1); return 0; }
night_arm_gate() { # night_arm_gate: (2026-10-25) call INSTEAD of night_gate before every timed ARM of an A/B round (and run the arm with GATE=0 so the gate is not repeated). Arms of one lock hold run back to back, so the
  # second one used to start hotter than the first (13 of 20 pairs of native-maxheap50@ab, 18 of 20 of driver-hotpath@ab2 were dropped by ab.py's 5 C start-temperature rule, which stays). It runs night_gate, then: the FIRST arm after
  # night_take records its start temperature as the reference ($NIGHT_ARM_REF_C); every LATER arm of the same hold calls night_cool_to REF_C $NIGHT_COOL_TOL_C (2) $NIGHT_COOL_CAP_S (120; driver-hotpath keeps 45, its arms are seconds).
  # night_take and night_release clear the reference. Read the arm's pkg_c right AFTER this returns ($NIGHT_ARM_START_C holds the reading it took). Call it in the study's own shell, never inside $(...) (the reference is a shell variable).
  # NIGHT_COOL=0 or NIGHT_DRY=1: no equalisation. Returns 1 as night_gate does (deadline + 30 min: drop the round).
  night_gate || return 1
  if [ -z "${NIGHT_DRY:-}" ] && [ "${NIGHT_COOL:-1}" != 0 ]; then
    [ -n "${NIGHT_ARM_REF_C:-}" ] && night_cool_to "$NIGHT_ARM_REF_C" "${NIGHT_COOL_TOL_C:-2}" "${NIGHT_COOL_CAP_S:-120}"
    NIGHT_ARM_START_C=$(night_temp_c) || NIGHT_ARM_START_C=
    [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$NIGHT_ARM_START_C
  fi
  return 0
}
