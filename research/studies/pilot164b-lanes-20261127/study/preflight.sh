#!/usr/bin/env bash
# preflight.sh: read-only checks on the IDLE mini, in the study folder, before the smoke of the new lane pilot of #164 is queued:  bash preflight.sh
# It starts no container and writes nothing. FAIL: do not queue. WARN: read it. Exit 0 no FAIL, 1 otherwise.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
export PATH="$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
set -a
# shellcheck source=/dev/null
. "$HERE/config.env"
set +a
fails=0
ok() { echo "PASS $*"; }
warn() { echo "WARN $*"; }
bad() { echo "FAIL $*"; fails=$((fails + 1)); }

if sha256sum --quiet -c SHA256SUMS; then ok "SHA256SUMS of $(basename "$HERE")"; else bad "files differ from SHA256SUMS"; fi
if bash -n run_ab.sh; then ok "bash -n run_ab.sh"; else bad "bash -n run_ab.sh"; fi
if jobs="$(systemctl --user list-units 'humem-job-*' --state=active --no-legend --plain 2>/dev/null)"; then
    if [ -z "$jobs" ]; then ok "no Worker job runs"; else warn "a Worker job runs: $(echo "$jobs" | awk '{print $1}' | tr '\n' ' ')"; fi
else
    warn "the Worker's job units cannot be listed from this shell"
fi
if running="$(docker ps --format '{{.Names}}' 2>&1)"; then
    if [ -z "$running" ]; then ok "no container runs"; else warn "containers run: $(echo "$running" | tr '\n' ' ')"; fi
else
    bad "docker cannot be asked: $running"
fi
while IFS=$'\t' read -r name was; do
    now="$(docker image inspect --format '{{.Id}}' "$name" 2>/dev/null)"
    if [ -z "$now" ]; then bad "image absent: $name"; elif [ "$now" = "$was" ]; then ok "image of the solo selection data: $name"; else
        warn "image changed since the comparator rerun: $name is $now, was $was (allowed: the smoke locks the ids; say so in the report)"
    fi
done < <(python3 -I -c 'import json; d={n:i for t in json.load(open("targets.json"))["targets"] for n,i in t["images"].items()}; print("\n".join(f"{n}\t{i}" for n,i in sorted(d.items())))')
if docker image inspect "$CMP_ARCADEDB_SERVER_IMAGE" >/dev/null 2>&1; then ok "release pair image $CMP_ARCADEDB_SERVER_IMAGE"; else bad "release pair image absent: $CMP_ARCADEDB_SERVER_IMAGE"; fi
found=""
for d in $CMP_ARCADEDB_WHEEL_DIRS; do
    f="${d/#\~/$HOME}/$CMP_ARCADEDB_WHEEL_NAME"
    if [ -f "$f" ] && [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$CMP_ARCADEDB_WHEEL_SHA256" ]; then found="$f"; break; fi
done
if [ -n "$found" ]; then ok "release pair wheel $found"; else bad "release pair wheel with the pinned sha256 not found"; fi
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then PY=(uv run --no-project python); fi
if cells="$("${PY[@]}" cell_run.py --list 2>&1)" && [ "$(echo "$cells" | grep -c -- '--only-reps 1')" = 5 ]; then
    ok "five targets staged by the frozen generator:"
    echo "$cells"
else
    bad "target list: $cells"
fi
if g="$("${PY[@]}" cell_run.py --guards 2>&1)"; then ok "the stage guards (data files) of the targets"; else bad "stage guards: $(echo "$g" | tail -n 5)"; fi
govs="$(for c in 0 1 2 3 4 5 6 7 8 9 10 11; do cat "/sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor" 2>/dev/null; done | sort -u | tr '\n' ' ')"
if [ "$govs" = "powersave " ]; then ok "governor powersave on cpus 0-11"; else bad "governor on cpus 0-11: $govs"; fi
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 30 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 30"; fi
mem_gb="$(($(awk '/^MemAvailable:/ {print $2}' /proc/meminfo) / 1048576))"
if [ "$mem_gb" -ge 32 ]; then ok "available memory $mem_gb GiB"; else warn "available memory $mem_gb GiB (the solo claim declares 12, floor 8; cells cap 12g plus client)"; fi
if ls -d r[1-6]-* t[12]-* >/dev/null 2>&1; then bad "data claim folders exist already"; else ok "no data claim folder yet"; fi
if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else echo "PREFLIGHT FAILED: $fails"; exit 1; fi
