#!/usr/bin/env bash
# fetch_wheels.sh: download the two pinned wheels from PyPI into wheels/ and check their sha256 (config.env). Untimed.
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
. "$H/config.env"
for k in NATIVE_WHEEL NATIVE_SHA NATIVE_URL JVM_WHEEL JVM_SHA JVM_URL; do [ "${!k}" != PENDING ] || { echo "fetch_wheels.sh: $k is PENDING: run fill_pins.py VERSION first" >&2; exit 4; }; done
mkdir -p "$H/wheels"
for k in NATIVE JVM; do
    w="${k}_WHEEL"; s="${k}_SHA"; u="${k}_URL"
    f="$H/wheels/${!w}"
    if [ ! -f "$f" ]; then curl -fsSL -o "$f.part" "${!u}"; mv "$f.part" "$f"; fi
    [ "$(sha256sum "$f" | cut -d' ' -f1)" = "${!s}" ] || { echo "fetch_wheels.sh: $f has another sha256 than config.env" >&2; exit 4; }
    echo "ok $f"
done
