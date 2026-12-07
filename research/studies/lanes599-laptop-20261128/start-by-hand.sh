#!/usr/bin/env bash
# start-by-hand.sh smoke|main|main-r2 : start the laptop study without a Tower claim, as the earlier laptop qualification windows were started
# (PREREG.md, "Starting the laptop study"). It starts a transient user unit, pinned to the solo lane's cores 4-13, which
#   1. refuses unless no timed job runs (the night queue service, both drive lanes of the Worker, and the night lock),
#   2. holds the night lock, drains the Worker's compare1 and compare2 for the window, and resumes exactly what it drained when it ends,
#   3. runs run_ab.sh (which confines the desktop to cores 0-3 through confine.sh).
# Output: <OUT>.night.log in this folder. Stop it with: systemctl --user stop lanes599-laptop-<OUT>.service
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${HUMEMOPS_REPO:-$HOME/repos/tae898/humem-ops}"
STATE="${HUMEMOPS_STATE:-$HOME/.local/state/controlplane/worker}"
LOCK="$HERE/../laptop-night-queue-20261022/.runner.lock"
OUT="${1:?smoke, main, or main-r2}"

if [ "${2:-}" != --inside ]; then
    systemd-run --user --unit="lanes599-laptop-$OUT" --collect -p CPUAffinity=4-13 \
        -p StandardOutput="append:$HERE/$OUT.night.log" -p StandardError="append:$HERE/$OUT.night.log" \
        --setenv=PATH="$HOME/.local/bin:$PATH" --working-directory="$HERE" bash "$HERE/start-by-hand.sh" "$OUT" --inside
    echo "started lanes599-laptop-$OUT.service; log: $HERE/$OUT.night.log"
    exit 0
fi

humemops() { uv run --offline --project "$REPO" humemops "$@"; }
refuse() { echo "refused: $1" >&2; exit 5; }

state="$(systemctl --user is-active laptop-night-queue.service || true)"
[ "$state" != active ] && [ "$state" != activating ] || refuse "laptop-night-queue.service is $state (a timed job runs on compare1)"
exec 9>>"$LOCK"
flock -n 9 || refuse "the night lock is held (a timed job runs on compare1)"

resume=()
restore() {
    for lane in "${resume[@]}"; do
        if [ "$lane" = compare1 ]; then humemops worker drive resume || echo "RESUME FAILED: humemops worker drive resume" >&2
        else humemops worker drive resume --lane "$lane" || echo "RESUME FAILED: humemops worker drive resume --lane $lane" >&2; fi
    done
}
trap restore EXIT
trap 'exit 143' TERM INT HUP
# drain first, so that the Worker takes no new claim; `status --idle` then says yes only for a drained lane with no job in hand
if [ ! -e "$STATE/drive/drain-timed" ] && [ ! -e "$STATE/drive/drain-compare1" ]; then
    resume+=(compare1)
    humemops worker drive drain
fi
if [ ! -e "$STATE/drive/drain-compare2" ]; then
    resume+=(compare2)
    humemops worker drive drain --lane compare2
fi
humemops worker drive status --idle || refuse "the Worker's compare1 has a job in hand"
humemops worker drive status --lane compare2 --idle || refuse "the Worker's compare2 has a job in hand"
OUT="$OUT" KIT_BY_HAND=1 bash "$HERE/run_ab.sh"
