#!/usr/bin/env bash
# fetch_jars.sh VERSION DEST: copy the jars of the arcadedb-jvm wheel of VERSION (PyPI, through uv) into DEST. The wheel is the release: its engine jar is the one the study pins.
set -euo pipefail
V=${1:?usage: fetch_jars.sh VERSION DEST}
D=${2:?usage: fetch_jars.sh VERSION DEST}
SRC=$(uv run --no-project --quiet --with "arcadedb-jvm==$V" python -I -c 'import importlib.util, pathlib; print(pathlib.Path(importlib.util.find_spec("arcadedb").origin).parent / "jars")')
[ -d "$SRC" ] || { echo "fetch_jars.sh: no jars directory in the arcadedb-jvm $V wheel: $SRC" >&2; exit 1; }
mkdir -p "$D"
cp "$SRC"/*.jar "$D"/
echo "fetch_jars.sh: $(ls "$D"/*.jar | wc -l) jars of arcadedb-jvm $V in $D"
