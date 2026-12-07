#!/usr/bin/env bash
# REMOVE WHEN: the mini A/B window is over (with requeue_bindings.sh). Runs ON MINI (~/ab-2610/repros/bindings-ab-20261021/).
# jvcall_last.sh: ONE waiting runner, the LAST item of mini's queue (2026-10-23): the jvector native call-overhead JMH study (was stage qMA06, skipped in place with conf/skip-qMA06; the laptop study of the same
# arms is posted on datastax/jvector#771, so this only confirms on P cores). Waits for `bindings-r2 ALL-DONE`; runs only if at least 156 min remain before conf/deadline (the study takes about 2 h and does not stop
# at the deadline by itself), else writes `jvcall-last SKIP` and its marker `jvcall-last ALL-DONE`. That marker is what the 2026-11 subset's first stage should wait for (not qMA06, which now ends early).
# Never name this *_job.sh / qMA*.sh (native-scale's gate). Cancel: touch ~/ab-2610/conf/skip-jvcall-last.
# Start from BASH: setsid nohup bash ~/ab-2610/repros/bindings-ab-20261021/jvcall_last.sh > /dev/null 2>&1 < /dev/null &
set -u
AB=$HOME/ab-2610; S=$HOME/STATUS.txt; ID=jvcall-last
. "$AB/lib/stage_lib.sh"
say "$ID: armed (PID $$): waits for bindings-r2 to end, runs the jvector call study only if >= 156 min remain before conf/deadline; cancel: conf/skip-$ID"
until grep -qx 'bindings-r2 ALL''-DONE' "$S" 2>/dev/null || grep -q '\] STOPPED bindings-r2 by hand' "$S" 2>/dev/null; do [ -e "$AB/conf/skip-$ID" ] && break; sleep 60; done
trap 'stop_sampler; echo "$ID ALL-DONE" >> "$S"' EXIT
left=$(( AB_DEADLINE - $(date +%s) ))
[ "${AB_DEADLINE:-0}" -gt 0 ] && [ "$left" -lt 9360 ] && { say "$ID SKIP: only $((left / 60)) min before conf/deadline, the study needs about 156"; exit 0; }
prelude "jvector native call-overhead JMH (squareL2/dot at 128/768/1536: 4.0.2 base vs wrapper fix vs head vs Panama), last item, leftover time" || exit 0
job jvcall "$AB/repros/jvector-402-20261021/ab_jvector_call.sh"
say "$ID finished"   # the EXIT trap writes the marker
