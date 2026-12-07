#!/usr/bin/env bash
# Laptop compute-only qualification with the desktop confined, plan 3d20e361a6b8 (15 rounds, ladder 3,5,10,15), started by a transient systemd user unit
# through deploy/laptop/confine-desktop.sh (humem-ops#471). A copy of laptop-compute15-launcher-20261121.sh with the plan, the run directory and the window changed.
# Pre-registration: ~/repos/humemai/mmdbbench/.notes/bench/lanes-qualification/laptop-compute15-confined-20261122-preregistration.md
#
# What it does, in order: checks the window, the plan file sha256, the Worker (drive off), the services and the run lock; disables
# laptop-night-queue.timer (never the service) and re-enables it in an EXIT trap whatever happens; runs the rungs 1-3, 4-5, 6-10, 11-15;
# after each rung runs verify and analyze and decides whether to go on. Every decision is a line in RUNDIR/TONIGHT.log; RUNDIR/DONE holds the verdict.
#
# A rung that exits 1 with only failed rows (refused runs, each a permanent failed row by the plan's rules) goes on. A rung that exits 1 with
# "STOPPED:" in its log, exits 2 (cannot start), or runs past its dead-man ends the launcher with exit 1.
# Run again with the same RUNDIR to resume: `qualify run` skips the runs that already have rows.
# TONIGHT_* variables are test hooks (a fake uv and systemctl in the test); the arming command sets none.
set -euo pipefail

UV="${TONIGHT_UV:-~/.local/bin/uv}"
REPO="${TONIGHT_REPO:-$REPOS/tae898/humem-ops}"
PLAN="${TONIGHT_PLAN:-~/lanes-qual/plan-laptop-compute15-confined-20261122.json}"
PLAN_SHA256="${TONIGHT_PLAN_SHA256:-e3b9756672d25f3035104239acee2e2ee6d4fa1341f7f18ec2b7084f8f1f89ff}"
CONFIG="${TONIGHT_CONFIG:-~/.config/controlplane/worker.toml}"
RUNDIR="${TONIGHT_RUNDIR:-~/lanes-qual/run-laptop-compute15-confined-20261122}"
NOT_BEFORE="${TONIGHT_NOT_BEFORE:-2026-11-22 21:00}"   # KST: a start before this is a mistake
NOT_AFTER="${TONIGHT_NOT_AFTER:-2026-11-23 09:00}"     # KST: no new rung after this
TIMER="laptop-night-queue.timer"
NIGHT_SERVICE="laptop-night-queue.service"
RUNGS=(1-3 4-5 6-10 11-15)
SEC_PER_ROUND="${TONIGHT_SEC_PER_ROUND:-2592}"     # 0.72 h per round, the plan's assumed hours
DEADMAN_EXTRA="${TONIGHT_DEADMAN_EXTRA:-1800}"     # plus 30 minutes, as docs/qualification.md says
DECIDED_TEXT="the verdict is decided for this plan"

LOG="$RUNDIR/TONIGHT.log"
LAST_VERDICT="none"
LAST_COMPLETE=0
FINISHED=0
TIMER_TOUCHED=0
TIMER_WAS_ENABLED=no

log() {
    local line
    line="$(TZ=Asia/Seoul date '+%F %T KST') $*"
    printf '%s\n' "$line" >> "$LOG"
    printf '%s\n' "$line"
}

write_done() {  # write_done VERDICT REASON
    {
        printf 'verdict: %s\n' "$1"
        printf 'rounds_complete: %s\n' "$LAST_COMPLETE"
        printf 'reason: %s\n' "$2"
        printf 'plan_sha: 3d20e361a6b8\n'
        printf 'finished: %s\n' "$(TZ=Asia/Seoul date '+%F %T KST')"
    } > "$RUNDIR/DONE.new"
    mv "$RUNDIR/DONE.new" "$RUNDIR/DONE"
    FINISHED=1
    log "DONE: verdict $1, $LAST_COMPLETE complete rounds: $2"
}

on_exit() {
    local code=$?
    trap - EXIT
    if [[ "$FINISHED" -eq 0 ]]; then
        write_done "$LAST_VERDICT" "the launcher ended before a decision (exit code $code)" || true
    fi
    if [[ "$TIMER_TOUCHED" -eq 1 && "$TIMER_WAS_ENABLED" == "yes" ]]; then
        if systemctl --user enable --now "$TIMER"; then
            log "re-enabled $TIMER"
        else
            log "ERROR: could not re-enable $TIMER: run 'systemctl --user enable --now $TIMER'"
            code=1
        fi
    fi
    exit "$code"
}

die() {  # die REASON: a failure that ends the launcher with exit 1
    log "STOP: $1"
    write_done "$LAST_VERDICT" "$1"
    exit 1
}

epoch_kst() { TZ=Asia/Seoul date -d "$1" +%s; }

main() {
    mkdir -p "$RUNDIR"
    trap on_exit EXIT
    trap 'exit 143' TERM INT HUP
    cd "$REPO"
    log "launcher start: plan $PLAN, humem-ops $(git -C "$REPO" rev-parse --short=10 HEAD), nice $(nice), pid $$"

    local now before after
    now="$(date +%s)"
    before="$(epoch_kst "$NOT_BEFORE")"
    after="$(epoch_kst "$NOT_AFTER")"
    if [[ "$now" -lt "$before" ]]; then die "refused to start: it is before $NOT_BEFORE KST"; fi
    if [[ "$now" -ge "$after" ]]; then die "refused to start: it is after $NOT_AFTER KST"; fi

    local actual
    actual="$(sha256sum "$PLAN" | cut -d' ' -f1)"
    if [[ "$actual" != "$PLAN_SHA256" ]]; then die "refused to start: plan file sha256 is $actual, the note says $PLAN_SHA256"; fi
    log "plan sha256 ok: $actual"

    if [[ "$(nice)" != "0" ]]; then die "refused to start: this process runs at nice $(nice), the lanes need nice 0"; fi

    local status_out drive_off=0 line
    status_out="$("$UV" run humemops worker status --config "$CONFIG" 2>&1)" || true
    while IFS= read -r line; do
        if [[ "$line" == "drive: off" ]]; then drive_off=1; fi
    done <<< "$status_out"
    if [[ "$drive_off" -ne 1 ]]; then die "refused to start: 'humemops worker status' does not say 'drive: off'"; fi
    log "worker status: drive off"

    local svc
    svc="$(systemctl --user is-active "$NIGHT_SERVICE" || true)"
    if [[ "$svc" == "active" || "$svc" == "activating" ]]; then die "refused to start: $NIGHT_SERVICE is $svc (a queue job runs)"; fi

    if ! flock -n "$RUNDIR/.run.lock" true; then die "refused to start: another 'qualify run' holds $RUNDIR/.run.lock"; fi
    log "run lock free"

    TIMER_WAS_ENABLED="$(systemctl --user is-enabled "$TIMER" || true)"
    if [[ "$TIMER_WAS_ENABLED" == "enabled" ]]; then TIMER_WAS_ENABLED=yes; else TIMER_WAS_ENABLED=no; fi
    TIMER_TOUCHED=1
    systemctl --user disable --now "$TIMER"
    log "disabled $TIMER (was enabled: $TIMER_WAS_ENABLED); the service is not touched; the EXIT trap re-enables it"

    local rung first last rounds limit rc arc vrc out parsed v c d stopped_line
    for rung in "${RUNGS[@]}"; do
        first="${rung%-*}"
        last="${rung#*-}"
        now="$(date +%s)"
        if [[ "$now" -ge "$after" ]]; then
            write_done "$LAST_VERDICT" "no new rung after $NOT_AFTER KST: rung $rung was not started"
            exit 0
        fi
        rounds=$((last - first + 1))
        limit=$((rounds * SEC_PER_ROUND + DEADMAN_EXTRA))
        log "rung $rung start (dead-man ${limit} s), log $RUNDIR/rung-$rung.log"
        rc=0
        timeout --kill-after=120 "$limit" "$UV" run humemops worker lanes qualify run "$PLAN" --dir "$RUNDIR" --rounds "$rung" --config "$CONFIG" \
            > "$RUNDIR/rung-$rung.log" 2>&1 || rc=$?
        stopped_line="$(grep 'STOPPED:' "$RUNDIR/rung-$rung.log" || true)"
        if [[ "$rc" -eq 0 ]]; then
            log "rung $rung ended: exit 0, every requested run has its rows"
        elif [[ "$rc" -eq 1 && -z "$stopped_line" ]]; then
            log "rung $rung ended: exit 1 with failed rows only (refused runs are permanent failed rows by the plan's rules); going on"
        elif [[ "$rc" -eq 124 || "$rc" -eq 137 ]]; then
            die "rung $rung ran past its dead-man of $limit s (exit $rc)"
        else
            die "rung $rung exited $rc: ${stopped_line:-see $RUNDIR/rung-$rung.log}"
        fi

        vrc=0
        "$UV" run humemops worker lanes qualify verify "$RUNDIR/rows.jsonl" --rounds "1-$last" > "$RUNDIR/verify-after-$last.txt" 2>&1 || vrc=$?
        if [[ "$vrc" -ne 0 ]]; then die "verify after rung $rung exited $vrc (not COMPLETE): $(tail -n 1 "$RUNDIR/verify-after-$last.txt")"; fi
        log "verify after rung $rung: $(tail -n 1 "$RUNDIR/verify-after-$last.txt")"

        out="$RUNDIR/analysis-after-$last.json"
        arc=0
        "$UV" run humemops worker lanes qualify analyze "$PLAN" "$RUNDIR/rows.jsonl" --json > "$out.new" 2> "$out.err" || arc=$?
        if [[ "$arc" -ne 0 && "$arc" -ne 1 && "$arc" -ne 3 ]]; then die "analyze after rung $rung exited $arc: $(tail -n 1 "$out.err")"; fi
        mv "$out.new" "$out"
        "$UV" run humemops worker lanes qualify analyze "$PLAN" "$RUNDIR/rows.jsonl" > "$RUNDIR/analysis-after-$last.txt" 2>&1 || true
        parsed="$("$UV" run --no-project python -I -c '
import json, sys
d = json.load(open(sys.argv[1]))
print(d["verdict"], d["rounds_complete"], "yes" if d["next"] == sys.argv[2] else "no", sep="|")
' "$out" "$DECIDED_TEXT")"
        IFS='|' read -r v c d <<< "$parsed"
        LAST_VERDICT="$v"
        LAST_COMPLETE="$c"
        log "analysis after rung $rung: verdict $v, $c complete rounds, decided $d (analyze exit $arc), $out"

        if [[ "$v" == "QUALIFIED" && "$c" -ge 10 ]]; then
            write_done "$v" "QUALIFIED with $c complete rounds"
            exit 0
        fi
        if [[ "$v" == "NOT QUALIFIED" && "$d" == "yes" ]]; then
            write_done "$v" "the verdict is decided after rung $rung"
            exit 0
        fi
    done
    write_done "$LAST_VERDICT" "all rungs ran (rounds 1 to 15 of the plan)"
    exit 0
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
