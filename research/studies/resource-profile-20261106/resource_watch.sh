#!/usr/bin/env bash
# REMOVE WHEN: the resource-profile standard (DECISIONS #240 point 11) is moved into tools/, or dropped.
# resource_watch.sh [resource_watch.py options]: starts the attach-by-discovery watcher through the default uv launcher.
# The python process pins ITSELF to core 15 (--cpu, $SIDECAR_CPU) before it reads anything; under systemd the unit's CPUAffinity=15 pins uv too.
# Not installed or enabled by anything; see resource-watch.service.example. `resource_watch.sh --dry-list` is read-only.
set -u
H=$(cd "$(dirname "$0")" && pwd)
cd /tmp || exit 1    # uv reads the working directory's config; the watcher needs none
exec uv run --no-project python -I "$H/resource_watch.py" "$@"
