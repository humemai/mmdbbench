#!/usr/bin/env bash
# place.sh DEST: copy this kit to DEST, check SHA256SUMS there, and write DEST/job.toml (the paired-ab job) from job.toml.in.
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
DEST="$(mkdir -p "${1:?usage: place.sh DEST}" && cd "$1" && pwd)"
[ "$DEST" = "$H" ] || cp -a "$H"/. "$DEST"/
(cd "$DEST" && sha256sum --quiet -c SHA256SUMS)
sed "s|@DIR@|$DEST|g" "$DEST/job.toml.in" > "$DEST/job.toml"
echo "placed $DEST; job file $DEST/job.toml (plan: humemops worker ab plan job.toml)"
