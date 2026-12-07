#!/usr/bin/env bash
# stage-cratedb-oltp.sh gen-only | gen | static | check | install [--apply] | verify | plan   (thin wrapper: the work is cratedb_oltp.py)
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PATH="$HOME/.local/bin:$PATH"
PYRUN=${CRATEOLTP_PY:-python3 -I}     # the laptop and the mini: CRATEOLTP_PY='uv run --no-project --python 3.12 python -I'
exec $PYRUN "$HERE/cratedb_oltp.py" "$@"
