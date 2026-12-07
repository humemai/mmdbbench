#!/usr/bin/env bash
# 01-fetch.sh SHA: MEASURE 0 step before the RC soak. Fetch and verify the native wheel of main commit SHA (fetch_rc_wheel.py), prepare the
# pinned uv environment, then write IDENTITY.ok (the file the soak line waits for). Exit nonzero (no IDENTITY.ok) on any failure.
# Env: RC_ENGINE (default 26.11.1). Output dir: ~/build-scratch/soak-rc-<sha10>/ . Never edit while it runs.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); SHA=${1:?usage: 01-fetch.sh SHA}
ENG=${RC_ENGINE:-26.11.1}
# A main wheel is versioned on the development line (26.12.1.devN since the 26.11.1 engine bump, #258) and links engine $ENG;
# RC_VERSION_PREFIX names that line. The engine and the commit are checked exactly by fetch_rc_wheel.py either way.
uv run --no-project python -I "$HERE/fetch_rc_wheel.py" "$SHA" --engine "$ENG" --version-prefix "${RC_VERSION_PREFIX:-26.12.1}"
FULL=$(gh api "repos/ArcadeData/arcadedb-python/commits/$SHA" --jq .sha)
RC=$HOME/build-scratch/soak-rc-${FULL:0:10}
test -s "$RC/IDENTITY.json" && test -s "$RC/WHEEL_SHA256"
W=$(ls "$RC"/wheel/*.whl | head -1)
want=$(awk '{print $1}' "$RC/WHEEL_SHA256"); have=$(sha256sum "$W" | awk '{print $1}')
[ "$want" = "$have" ] || { echo "01-fetch: wheel sha256 $have != recorded $want" >&2; exit 4; }
# Environment: numpy and scipy from the committed uv.lock; the wheel is layered on with --with (it has no hard dependencies), so the lock
# does not depend on a wheel hash. The environment lives next to the wheel.
export UV_PROJECT_ENVIRONMENT=$RC/venv
uv sync --frozen --project "$HERE" --no-install-project
uv run --frozen --project "$HERE" --with "$W" python -I -c 'import importlib.util as u; s = u.find_spec("arcadedb"); assert s and s.origin, "arcadedb not importable"; print("arcadedb found at", s.origin)'
cp "$RC/IDENTITY.json" "$HERE/IDENTITY-${FULL:0:10}.json"
date -u +%FT%TZ > "$RC/IDENTITY.ok"
echo "01-fetch: identity ok for ${FULL} wheel sha256 $have (IDENTITY.ok written)"
