#!/usr/bin/env bash
# REMOVE WHEN: the laptop lane qualification (E3, E4b of research/lane-qualification-20261114) is recorded. WRITTEN 2026-11-14, NEVER RUN. Runs ON THE LAPTOP; nothing here sends a message, queues a job or pins a process by itself.
# laptop_lanes.sh: the laptop side of E3 (two compare lanes: compare1 on cores 6,7, compare2 on 10,11) and E4b (fault injection with fake jobs), with the Stateloop coordination protocol of the
# lane-qualification README section 6. It wraps lanes.sh with the LAPTOP host profile (profiles/laptop.toml: turbo on, the owner's cores 0-3 forbidden).
#   laptop_lanes.sh stage                 copy the pilot study and the four pinned wheels into $LANE_ROOT (sha256 checked); then `prep` (unpack, hash, warm the uv cache online once; niced on the harness cores 14,15)
#   laptop_lanes.sh preflight             profile-check against this laptop, no lane of ours on cores 0-3, the coordination state
#   laptop_lanes.sh message [--from T --to T]   print the proposal to send to the Stateloop session (stdout only: the parent sends it with SendMessage, on the owner's word)
#   laptop_lanes.sh hold-on [HOURS]       write the audit hold file for the window (default 6 h); hold-off removes it; hold-status prints it (see the message for who honours it)
#   laptop_lanes.sh check-cores [WAIT_S]  wait up to WAIT_S (default 600) for cores 10,11 to be free of pinned foreign processes; exit 3 with `COORDINATION: cores 10,11 busy` when they are not
#   laptop_lanes.sh start STUDY_ARGS...   check-cores, then lanes.sh start --lanes 2 --mem-gb 3 with the laptop profile (STUDY_ARGS: --study DIR --run ID --seed S --until 'T')
#   laptop_lanes.sh stop RUN | status [RUN] | kill-switch on|off    lanes.sh
#   laptop_lanes.sh e3-line RUN STUDY     print the MEASURE-QUEUE line of E3 (a template: the owner or the parent adds it to MEASURE-QUEUE.txt)
#   laptop_lanes.sh e4b-lines             print one MEASURE 0 line per E4b case L1 to L6 (fake jobs, a bulk job with the core request 14,15, checked by lanes.sh job-cpus; templates, nothing is queued)
#   laptop_lanes.sh fake CASE             the fake job of an E4b case (sleeps only; L6 starts a short foreign process pinned to 10,11 through uv's python: a fake Stateloop audit)
# Test hooks (dry runs only): LANE_PROC (a fake /proc root for check-cores), AUDIT_HOLD (the hold file), LANE_ROOT, LANE_FAKE.
set -u
H=$(cd "$(dirname "$0")" && pwd)
ROOT=${LANE_ROOT:-$HOME/ab-lanes-laptop}; export LANE_ROOT=$ROOT       # a folder of its own: the laptop never shares ~/ab-lanes with the mini kit layout
HOLD=${AUDIT_HOLD:-$HOME/build-scratch/audit-hold}
PROC=${LANE_PROC:-/proc}
LANE2_CPUS=${LANE2_CPUS:-"10 11 10,11 10-11"}       # affinity lists that mean 'pinned inside compare2'
export LANE_PROFILE=${LANE_PROFILE:-$H/profiles/laptop.toml}
die() { echo "$*" >&2; exit "${2:-1}"; }
now() { date +%s; }

pinned_foreign() {      # pid name cpus of every non-kernel process whose affinity lies inside compare2's cores (the Stateloop audits look like this)
  local d p name list ppid
  for d in "$PROC"/[0-9]*; do
    p=${d##*/}; [ -r "$d/status" ] || continue
    name=$(awk '/^Name:/{print $2}' "$d/status" 2> /dev/null) || continue
    ppid=$(awk '/^PPid:/{print $2}' "$d/status" 2> /dev/null); [ "$ppid" = 2 ] || [ "$p" = 2 ] && continue
    list=$(awk '/^Cpus_allowed_list:/{print $2}' "$d/status" 2> /dev/null)
    for pat in $LANE2_CPUS; do [ "$list" = "$pat" ] && { echo "$p $name $list"; break; }; done
  done
}
check_cores() {
  local wait=${1:-600} t0=$SECONDS out
  while :; do
    out=$(pinned_foreign | grep -v " ksoftirqd\| kworker\| migration\| cpuhp\| irq/")
    [ -z "$out" ] && { echo "COORDINATION: cores 10,11 free"; return 0; }
    [ $((SECONDS - t0)) -lt "$wait" ] || { echo "COORDINATION: cores 10,11 busy"; echo "$out" | sed 's/^/  pinned: /'; return 3; }
    sleep 5
  done
}
hold_active() { [ -f "$HOLD" ] && [ "$(sed -n 's/^until=//p' "$HOLD")" -gt "$(now)" ] 2> /dev/null; }

case ${1:-} in
preflight)
  bad=0
  if pc=$(bash "$H/lanes.sh" profile-check 2>&1); then echo "PASS  $(echo "$pc" | tail -1)"; else echo "FAIL  profile: $pc"; bad=1; fi
  mine=$(for d in "$PROC"/[0-9]*; do l=$(awk '/^Cpus_allowed_list:/{print $2}' "$d/status" 2> /dev/null); case $l in 0|1|2|3|0-3|0,1,2,3) [ -r "$d/cmdline" ] && tr '\0' ' ' < "$d/cmdline" | grep -q "lanes.py\|lanes.sh" && echo "$d";; esac; done)
  [ -z "$mine" ] && echo "PASS  no lane process on cores 0-3 (the owner's)" || { echo "FAIL  a lane process is pinned to the owner's cores: $mine"; bad=1; }
  if hold_active; then echo "INFO  audit hold active: $(tr '\n' ' ' < "$HOLD")"; else echo "INFO  no audit hold file: the Stateloop session must be asked by message (laptop_lanes.sh message)"; fi
  echo "INFO  turbo is ON on the laptop (profile): ratios only, record the frequencies (lane-qualification README section 6)"
  exit $bad;;
message)
  shift; FROM="<WINDOW_START>"; TO="<WINDOW_END>"
  while [ $# -gt 0 ]; do case $1 in --from) FROM=$2;; --to) TO=$2;; *) die "unknown option $1";; esac; shift 2; done
  cat << EOF
PROPOSAL from the HumemAI session (host lane qualification, E3), for the Stateloop session to apply or decline.
I would like cores 10,11 of the laptop for two timed compare lanes from $FROM to $TO (a night window, the owner's cores 0-3 are not touched). Your browser audits pin to 10,11 today (taskset -c 10,11, PRECHECK_CPUS).
Could you, for that window only, either (a) set PRECHECK_CPUS=14,15 for the audit runs, or (b) hold the audits? I write ~/build-scratch/audit-hold (until=<epoch>, cpus=10,11) while the window is open; if you prefer a check on your side, three lines in the audit pre-check would honour it:
  hold=\$HOME/build-scratch/audit-hold
  [ -f "\$hold" ] && [ "\$(sed -n 's/^until=//p' "\$hold")" -gt "\$(date +%s)" ] && export PRECHECK_CPUS=\${PRECHECK_CPUS_HELD:-14,15}
My side waits up to 10 minutes for 10,11 to be free before it starts and records any foreign CPU on the lane cores (an overlap costs me the pair, never silently). Nothing of yours is touched by me. A short reply with yes, no or a different window is enough.
EOF
  exit 0;;
hold-on)
  H_=${2:-6}; mkdir -p "$(dirname "$HOLD")" && printf 'until=%s\ncpus=10,11\nwindow=E3\nwritten=%s\n' "$(( $(now) + H_ * 3600 ))" "$(date -Is)" > "$HOLD.new" && mv "$HOLD.new" "$HOLD" && echo "audit hold written: $HOLD"; exit 0;;
hold-off) rm -f "$HOLD" && echo "audit hold removed"; exit 0;;
hold-status) if hold_active; then echo "HOLD ACTIVE"; cat "$HOLD"; else echo "no active hold"; fi; exit 0;;
check-cores) check_cores "${2:-600}"; exit $?;;
start)
  shift; check_cores "${LANE_COORD_WAIT_S:-600}" || exit 3
  export LANE_PYTHON=${LANE_PYTHON:-$(uv python find 3.12 2> /dev/null || echo python3)}      # never the system python3 on the laptop
  exec bash "$H/lanes.sh" start "$@" --lanes 2 --mem-gb "${LANE_MEM_GB:-3}";;
stop|status|kill-switch) c=$1; shift; exec bash "$H/lanes.sh" "$c" "$@";;
stage)
  mkdir -p "$ROOT"/{studies/pilot,wheels/A/native,wheels/A/jvm,wheels/B/native,wheels/B/jvm,runs,conf,work,tmp,uv-cache} || die "cannot create $ROOT"
  ( . "$H/pilot/env.sh"
    A_N=$HOME/build-scratch/merged-wheels-pair-post2/native/$(basename "$WHL_A_native"); A_J=$HOME/build-scratch/merged-wheels-pair-post2/jvm/$(basename "$WHL_A_jvm")
    B_N=$HOME/build-scratch/post3-ci-gate/native/$(basename "$WHL_B_native"); B_J=$HOME/build-scratch/post3-ci-gate/jvm/$(basename "$WHL_B_jvm")
    for t in "A/native $A_N $SHA_A_native" "A/jvm $A_J $SHA_A_jvm" "B/native $B_N $SHA_B_native" "B/jvm $B_J $SHA_B_jvm"; do set -- $t
      [ "$(sha256sum "$2" | cut -d" " -f1)" = "$3" ] || die "laptop wheel $2 has another sha256 than the pin" 1; cp -f "$2" "$ROOT/wheels/$1/" || exit 1; done
    for f in post3_ab.py score.py run_one.sh prep.sh env.sh study.json SHA256SUMS; do cp -f "$H/pilot/$f" "$ROOT/studies/pilot/" || exit 1; done
    chmod +x "$ROOT/studies/pilot/run_one.sh" "$ROOT/studies/pilot/prep.sh" && ( cd "$ROOT/studies/pilot" && sha256sum -c --quiet SHA256SUMS ) && echo "staged $ROOT (pilot study and four wheels, sha256 checked); next: laptop_lanes.sh prep" ); exit $?;;
prep) exec bash "$H/lanes.sh" prep "$ROOT/studies/pilot";;
e3-line)
  RUN=${2:?run id}; STUDY=${3:-$ROOT/studies/pilot}; UNTIL=${4:-<now + 6 h>}
  echo "# E3: MEASURE 1 alone on the laptop. JOB_MEM_GB 8 is deliberate: a line with JOB_MEM_GB >= 8 starts only while the heavy lane is open, and it opens at 01:00 KST (CORES.md), so the line cannot start in the daytime."
  echo "lane-qual-e3-$RUN | 1 | 10 | 8 | 6,7,10,11 | LANE_MEM_GB=4 bash $H/laptop_lanes.sh start --study $STUDY --run $RUN --seed 20261114 --until '$UNTIL' | after=timed-deciding"
  exit 0;;
e4b-lines)
  E4B_CPUS=$(bash "$H/lanes.sh" job-cpus --class bulk --cores "${E4B_CORES:-14,15}") || die "E4b core request refused: $E4B_CPUS" 4
  echo "# E4b fake-job cases, in file order. Fake jobs only (sleep). The actions in the comments are done by the parent with the pids the lines print; nothing else is signalled."
  echo "# L1: a MEASURE 1 fake holds the quiet flag; check ~/build-scratch/.laptop-quiet exists meanwhile and is gone within 10 s after it ends"
  echo "lane-qual-e4b-L1 | 1 | 2 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L1"
  echo "# L2: queued behind L1; cancel it WHILE WAITING with: touch ~/build-scratch/qb-cancel/<its quiet_build pid>; expect the line 'quiet_build: cancelled while waiting'"
  echo "lane-qual-e4b-L2 | 0 | 1 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L2"
  echo "# L3: kill -9 its quiet_build wrapper (its own pid, from qb-live/); expect no stale flag after the next wrapper ends"
  echo "lane-qual-e4b-L3 | 0 | 1 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L3"
  echo "# L4: takes the timed lock itself, so it must carry after=timed-deciding (CORES.md); kill -9 the holder, then flock -n ~/build-scratch/laptop-timed.lock true must succeed within 2 s"
  echo "lane-qual-e4b-L4 | 0 | 1 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L4 | after=timed-deciding"
  echo "# L5: stands in for a lane; the kill switch case itself (touch ~/ab-lanes/STOP with two fake lanes) is run by dry_test_k-style fakes through laptop_lanes.sh start, not by this line"
  echo "lane-qual-e4b-L5 | 0 | 1 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L5"
  echo "# L6: a fake Stateloop audit pinned to 10,11 for 20 s inside a compare2 round; the noise log must show noisy true (run it while E3 lane 2 is in a round)"
  echo "lane-qual-e4b-L6 | 0 | 1 | 1 | $E4B_CPUS | bash $H/laptop_lanes.sh fake L6"
  exit 0;;
night-plan)
  D=${2:?date YYYY-MM-DD}; F=${3:-01:00}; T_=${4:-06:00}; RUN=${5:-lap1}; STUDY=${6:-$ROOT/studies/pilot}
  echo "NIGHT PLAN $D $F to $T_ KST (print only; the parent runs each step, the Stateloop message is sent by the parent on the owner's word)"
  echo "  evening before (any quiet time; nothing timed): bash $H/laptop_lanes.sh stage && bash $H/laptop_lanes.sh prep    (copies the study and the wheels, warms the uv cache online once; niced on cores 14,15)"
  echo "  00:30  bash $H/laptop_lanes.sh message --from '$D $F' --to '$D $T_'   (print; the parent sends it with SendMessage; Stateloop's hold is confirmed)"
  echo "  00:45  bash $H/laptop_lanes.sh hold-on 7         (writes the audit hold until $D $T_ + 1 h)"
  echo "  00:50  bash $H/laptop_lanes.sh preflight         (profile-check, nothing on cores 0-3, hold state)"
  echo "  00:55  queue, in this order in MEASURE-QUEUE.txt (head of line: E4b first, then E3):"
  bash "$0" e4b-lines | sed 's/^/         /'
  bash "$0" e3-line "$RUN" "$STUDY" "$D $T_" | sed 's/^/         /'
  echo "  $F    the heavy lane opens: E4b L1 to L6 run on 14,15 (about 1 h), then E3 starts by itself (its first step is check-cores: exit 3 and COORDINATION: cores 10,11 busy abandons the window)"
  echo "  $T_    E3's dead-man deadline: no new round starts; bash $H/laptop_lanes.sh hold-off; judge with e3_thresholds.py and the kit's replicate.py (n 2); then qual_record.py"
  exit 0;;
fake)
  case ${2:-} in
    L1) sleep 300;;                                  # a MEASURE 1 job: the quiet flag must exist for its lifetime
    L2) sleep 120;;                                  # queued behind L1: cancelled while waiting with touch ~/build-scratch/qb-cancel/<pid>
    L3) sleep 300;;                                  # the wrapper is killed with -9 by the test
    L4) flock "${LANE_TIMED_LOCK:-$HOME/build-scratch/laptop-timed.lock}" sleep 300;;   # holds the timed lock; killed with -9 by the test
    L5) sleep 60;;                                   # stands in for a lane while the kill switch is tried
    L6) uv run --no-project python -I -c "import os, time; os.sched_setaffinity(0, {10, 11}); t = time.time()
while time.time() - t < 20:
    s = time.time()
    while time.time() - s < 0.1: pass
    time.sleep(0.05)";;                              # a fake audit: pinned to 10,11, about 60 percent of a core
    *) die "fake L1..L6";;
  esac; exit 0;;
*) sed -n 3,20p "$0"; exit 2;;
esac
