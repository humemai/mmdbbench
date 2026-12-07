#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# fetch.sh (UNTIMED, needs network, run once through quiet_build / the MEASURE lane): downloads the three official-driver wheels from PyPI into $WHEELS and checks each against the sha256
# pinned in env.sh, then warms the uv cache for every arm so the timed runs can be --offline (one `uv run` per arm that imports everything the arm needs and prints the versions).
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
mkdir -p "$WHEELS"
uv run --no-project --python "$PY" python -I "$H/fetch_wheels.py" "$WHEELS" "arcadedb-driver 0.4.0 $WHL_DRV040 $SHA_DRV040" "arcadedb-driver 0.2.0 $WHL_DRV020 $SHA_DRV020" "arcadedb-driver-grpc 0.4.0 $WHL_GRPC040 $SHA_GRPC040"
for a in $ARMS_HEADLINE $ARMS_COMPAT; do
  UVFLAGS="" "$H/uvrun.sh" "$a" -c "import sys, importlib.metadata as m; print('$a', sys.version.split()[0], sorted((d.metadata['Name'], d.version) for d in m.distributions() if d.metadata['Name'].lower() in ('arcadedb-driver','arcadedb-driver-grpc','httpx','grpcio','neo4j','neo4j-rust-ext','psycopg','pymongo','redis')))"
done
date +%F > "$BASE/fetch.done"; echo "fetch.sh done: $WHEELS"
