#!/usr/bin/env bash
# preflight.sh: read-only checks on the mini before the claims of the parallel pass are queued (humemai/mmdbbench#195). Run it there, in the study folder.
# It starts no container. FAIL: do not queue. WARN: read it. Exit 0 no FAIL, 1 otherwise.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
unset BENCH_CPU_DMA_LATENCY_US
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
if sha256sum --quiet -c SHA256SUMS; then ok "SHA256SUMS of $(basename "$HERE")"; else bad "files differ from SHA256SUMS"; fi
if [ -e STANDIN.txt ]; then bad "this folder was built from stand-in solo data: rebuild from the real runs"; fi
if bash -n run_ab.sh; then ok "bash -n run_ab.sh"; else bad "bash -n run_ab.sh"; fi
if [ "${BENCH_CPU_DMA_LATENCY_US:-unset}" = 10 ]; then ok "idle hold 10 us"; else bad "idle hold is '${BENCH_CPU_DMA_LATENCY_US:-unset}'"; fi
if [ -w /dev/cpu_dma_latency ]; then ok "/dev/cpu_dma_latency is writable"; else bad "/dev/cpu_dma_latency is not writable"; fi
# the images of the three solo studies, id for id (a rebuilt tag is another image: LadybugDB 0.23.1 or a 26.12.1 build would move dbbench:*)
if said="$(python3 -c '
import json, subprocess, sys
off, n = [], 0
for st in ("b5", "crate", "sdblife"):
    for ref, i in sorted(json.load(open(f"src/{st}/expected-image-ids.json")).items()):
        r = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", ref], capture_output=True, text=True)
        got = r.stdout.strip() if r.returncode == 0 else "ABSENT"
        n += 1
        if got != i:
            off.append(f"{st} {ref[:60]} is {got[:19]}, was {i[:19]}")
print(f"{n} image refs compared, {len(off)} differ " + "; ".join(off))
sys.exit(1 if off or not n else 0)')"; then ok "$said"; else bad "images: $said"; fi
if jobs="$(systemctl --user list-units 'humem-job-*' --state=active --no-legend --plain 2>/dev/null)"; then
    if [ -z "$jobs" ]; then ok "no Worker job runs"; else warn "a Worker job runs (the claims wait behind it): $(echo "$jobs" | awk '{print $1}' | tr '\n' ' ')"; fi
else warn "the Worker's job units cannot be listed from this shell"; fi
left="$(docker ps -aq --filter label=dbbench=1 | wc -l)"
if [ "$left" = 0 ]; then ok "no bench container exists"; else warn "$left bench container(s) exist"; fi
govs="$(for c in 0 1 2 3 4 5 6 7 8 9 10 11; do cat "/sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor" 2>/dev/null; done | sort -u | tr '\n' ' ')"
if [ "$govs" = "powersave " ]; then ok "governor powersave on cpus 0-11"; else bad "governor on cpus 0-11: $govs"; fi
for p in 0:0-1 6:6-7; do
    s="$(cat "/sys/devices/system/cpu/cpu${p%%:*}/topology/thread_siblings_list" 2>/dev/null)"
    if [ "$s" = "${p#*:}" ]; then ok "cpu ${p%%:*} shares its core with ${p#*:}: the slots are whole cores"; else bad "siblings of cpu ${p%%:*}: '$s', wanted ${p#*:}"; fi
done
nt="$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)"
if [ "$nt" = 1 ]; then ok "turbo off"; else warn "no_turbo is '${nt:-unreadable}'"; fi
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 150 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 150"; fi
if compgen -G '*/records.jsonl' >/dev/null; then warn "records exist: claims of this study have already run here"; else ok "nothing ran in this study yet"; fi
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "src/b5/repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then PY=(uv run --no-project python); fi
tmp="$(mktemp -d)"
for st in b5 crate sdblife; do
    if said="$("${PY[@]}" cellspec.py "src/$st" --specs "$tmp/$st.json" 2>&1)"; then ok "$st: $said"; else bad "$st cell specs: $said"; fi
done
if said="$(python3 -c '
import json, sys
have = set()
for st in ("b5", "crate", "sdblife"):
    have |= {k for k, v in json.load(open(f"{sys.argv[1]}/{st}.json")).items() if not v["censored"]}
want = {r["cell"] for c in json.load(open("schedule.json"))["claims"].values() for u in c["units"] for r in u["runs"]}
print(f"{len(want)} scheduled cells, {len(want - have)} that no study builds {sorted(want - have)[:5]}")
sys.exit(1 if want - have else 0)' "$tmp")"; then ok "$said"; else bad "$said"; fi
rm -rf "$tmp"
if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else
    echo "PREFLIGHT FAILED: $fails"
    exit 1
fi
