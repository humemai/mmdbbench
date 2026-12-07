#!/usr/bin/env bash
# preflight.sh: read-only checks on the IDLE mini before the claims of humemai/mmdbbench#107 are queued. Run it on the mini, in the study folder:
#   bash preflight.sh
# It builds nothing and writes nothing. FAIL: do not queue. WARN: read it. Exit 0 no FAIL, 1 otherwise.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
fails=0
ok() { echo "PASS $*"; }
warn() { echo "WARN $*"; }
bad() {
    echo "FAIL $*"
    fails=$((fails + 1))
}

if sha256sum --quiet -c SHA256SUMS; then ok "SHA256SUMS of $(basename "$HERE"): $(sha256sum SHA256SUMS | cut -c1-16)"; else bad "files differ from SHA256SUMS"; fi
for f in run_ab.sh stages.sh; do if bash -n "$f"; then ok "bash -n $f"; else bad "bash -n $f"; fi; done
open=""
for v in VC_WHEEL_URL VC_WHEEL_SHA256 VC_ENGINE_JAR_SHA256 VC_ENGINE_BUILD; do [ "${!v}" != OPEN ] || open="$open $v"; done
if [ -z "$open" ]; then ok "engine pins filled (build $VC_ENGINE_BUILD)"; else bad "pins OPEN:$open"; fi
for v in 25 21; do
    d="VC_JDK$v"
    want="VC_JDK${v}_RUNTIME"
    if grep -qF "\"${!want}\"" "${!d}/release"; then ok "JDK ${!want}"; else bad "JDK ${!want} not at ${!d}"; fi
done
wheel="$VC_BASE/wheel/$(basename "$VC_WHEEL_URL")"
if [ -f "$wheel" ]; then
    if echo "$VC_WHEEL_SHA256  $wheel" | sha256sum --quiet -c -; then ok "engine wheel cached"; else bad "cached engine wheel differs from its pin"; fi
elif [ "$VC_WHEEL_URL" != OPEN ] && curl -fsSIL --max-time 30 -o /dev/null "$VC_WHEEL_URL"; then
    ok "engine wheel not cached, its URL answers (the first stage downloads it)"
else
    bad "engine wheel not cached and no URL that answers"
fi
if command -v uv >/dev/null; then ok "uv"; else bad "uv missing"; fi
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 30 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 30"; fi
mem_gb="$(($(awk '/^MemAvailable:/ {print $2}' /proc/meminfo) / 1048576))"
if [ "$mem_gb" -ge 8 ]; then ok "available memory $mem_gb GiB"; else warn "available memory $mem_gb GiB, the claims ask for 5"; fi
for o in smoke a b; do
    if [ -e "$o" ]; then bad "output folder $o exists (a label runs once)"; else ok "no output folder $o"; fi
done

if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else
    echo "PREFLIGHT FAILED: $fails"
    exit 1
fi
