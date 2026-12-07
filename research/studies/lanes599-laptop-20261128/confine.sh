#!/usr/bin/env bash
# confine.sh CMD...: keep the owner's editor, browser, and agent sessions on the owner cores 0-3 while CMD runs, and put every affinity back afterwards.
# The work is done by the Humem Ops script deploy/laptop/confine-desktop.sh (a user's own processes only, affinity only, no sudo; docs/qualification.md,
# "Confining the desktop on the laptop"), with the options of the qualification window of 2026-11-22. After a hard kill: confine-desktop.sh --restore.
set -euo pipefail
REPO="${HUMEMOPS_REPO:-$HOME/repos/tae898/humem-ops}"
export CONFINE_CPUS=0-3
export CONFINE_RUN="env PYTHONPATH=$REPO/src uv run --no-project --offline python"
export KIT_CONFINED="yes: code, chrome, and claude on cores 0-3, humem-ops $(git -C "$REPO" rev-parse --short=10 HEAD)"
exec bash "$REPO/deploy/laptop/confine-desktop.sh" --apply --name code --name chrome --name claude -- "$@"
