#!/usr/bin/env bash
# preflight.sh: read-only checks on the IDLE mini before the claims of humemai/tiervec#72 are queued. Run it on the mini, in the study folder:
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
if bash -n run_ab.sh; then ok "bash -n run_ab.sh"; else bad "bash -n run_ab.sh"; fi
if grep -qF "\"$SQ_JDK_RUNTIME\"" "$SQ_JDK/release"; then ok "JDK $SQ_JDK_RUNTIME"; else bad "JDK $SQ_JDK_RUNTIME not at $SQ_JDK"; fi
if (cd "$SQ_DBPEDIA_ROOT" && grep -E '  real(100k|1m)/' "$HERE/data.sha256" | sha256sum --quiet -c -); then ok "DBpedia data"; else bad "DBpedia data differs or is missing"; fi
if (cd "$SQ_SIFT_ROOT" 2>/dev/null && grep -E '  sift128-l2/' "$HERE/data.sha256" | sha256sum --quiet -c -); then ok "SIFT data"; else bad "SIFT data not at $SQ_SIFT_ROOT/sift128-l2 (copy it as for tiervec#4)"; fi
tarball="$SQ_BASE/dl/$(basename "$SQ_GRAAL_URL")"
if [ -f "$tarball" ]; then
    if echo "$SQ_GRAAL_SHA256  $tarball" | sha256sum --quiet -c -; then ok "GraalVM tarball"; else bad "GraalVM tarball differs from its pin"; fi
elif curl -fsSIL --max-time 30 -o /dev/null "$SQ_GRAAL_URL"; then
    ok "GraalVM tarball not cached, its URL answers (the first stage downloads it)"
else
    bad "GraalVM tarball not cached and its URL does not answer"
fi
if command -v gcc >/dev/null && [ -f /usr/include/zlib.h ]; then ok "gcc and zlib.h (the image builder needs them)"; else bad "gcc or zlib.h missing"; fi
if command -v uv >/dev/null; then ok "uv"; else bad "uv missing"; fi
if [ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)" = 1 ]; then ok "turbo off"; else bad "turbo is on"; fi
govs="$(for c in 0 1 2 3 4 5 6 7 8 9 10 11; do cat "/sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor" 2>/dev/null; done | sort -u | tr '\n' ' ')"
if [ "$govs" = "powersave " ]; then ok "governor powersave on cpus 0-11"; else bad "governor on cpus 0-11: $govs"; fi
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 20 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 20"; fi
mem_gb="$(($(awk '/^MemAvailable:/ {print $2}' /proc/meminfo) / 1048576))"
if [ "$mem_gb" -ge 24 ]; then ok "available memory $mem_gb GiB"; else warn "available memory $mem_gb GiB, the 1M claim asks for 24"; fi
for o in smoke main100k main1m; do
    if [ -e "$o" ]; then warn "output folder $o exists (finished runs in it are skipped)"; else ok "no output folder $o"; fi
done

if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else
    echo "PREFLIGHT FAILED: $fails"
    exit 1
fi
