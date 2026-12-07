#!/usr/bin/env bash
# jars_dir.sh: print the directory of the jars inside the arcadedb-jvm wheel QS_WHEEL (the engine and jvector the Java layer runs against). Installs the wheel into uv's cache if needed.
set -euo pipefail
: "${QS_WHEEL:?QS_WHEEL (the wheel version) is required}"
uv run --no-project --python 3.12 --with "arcadedb-jvm==$QS_WHEEL" python -I -c 'import os, arcadedb; print(os.path.join(os.path.dirname(arcadedb.__file__), "jars"))' 2> /dev/null | tail -1
