#!/usr/bin/env bash
# preflight.sh: read-only checks on the mini before the claims of this study are queued (humemai/mmdbbench#114). Run it on the mini, in a study folder:
#   bash preflight.sh
# It starts no container and writes nothing. FAIL: do not queue. WARN: read it, the claim's own preconditions decide. Exit 0 no FAIL, 1 otherwise.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
unset BENCH_CPU_DMA_LATENCY_US # config.env alone decides, as in a claim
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
if bash -n run_ab.sh; then ok "bash -n run_ab.sh"; else bad "bash -n run_ab.sh"; fi

# THE CPU IDLE HOLD: the published rows and the ArcadeDB 26.12.1 rows run at 10 us; the runner reads an unset value as 0.
if [ "${BENCH_CPU_DMA_LATENCY_US:-unset}" = 10 ]; then ok "idle hold BENCH_CPU_DMA_LATENCY_US=10"; else bad "idle hold BENCH_CPU_DMA_LATENCY_US is '${BENCH_CPU_DMA_LATENCY_US:-unset}', not 10"; fi
if [ -w /dev/cpu_dma_latency ]; then ok "/dev/cpu_dma_latency is writable"; else bad "/dev/cpu_dma_latency is not writable: the rows would say held false"; fi

# THE IMAGES of the images claim of this study (s0-images/image-ids.json): before it ran, the cell claims refuse (exit 4).
if [ ! -f "${CMP_EXPECTED_IMAGES:-none}" ]; then
    warn "the images claim has not run (no ${CMP_EXPECTED_IMAGES:-CMP_EXPECTED_IMAGES unset}): queue s0-images first, after every claim of humemai/mmdbbench#114 has ended"
elif ! grep -q "RESULT PASS" "$(dirname "$CMP_EXPECTED_IMAGES")/analysis.txt" 2>/dev/null; then
    bad "the images claim did not end PASS: $(dirname "$CMP_EXPECTED_IMAGES")/analysis.txt"
elif said="$(python3 -c '
import json, os, subprocess, sys
want = json.load(open(os.environ["CMP_EXPECTED_IMAGES"]))
off = []
for ref, i in sorted(want.items()):
    r = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", ref], capture_output=True, text=True)
    got = r.stdout.strip() if r.returncode == 0 else "ABSENT"
    if got != i:
        off.append(f"{ref[:60]} is {got[:19]}, was {i[:19]}")
print(f"{len(want)} images compared, {len(off)} differ " + "; ".join(off))
sys.exit(1 if off or not want else 0)')"; then ok "$said"; else bad "images: $said"; fi

if jobs="$(systemctl --user list-units 'humem-job-*' --state=active --no-legend --plain 2>/dev/null)"; then
    if [ -z "$jobs" ]; then ok "no Worker job runs"; else warn "a Worker job runs (the claims wait behind it): $(echo "$jobs" | awk '{print $1}' | tr '\n' ' ')"; fi
else
    warn "the Worker's job units cannot be listed from this shell"
fi
if docker image inspect "$CMP_ARCADEDB_SERVER_IMAGE" >/dev/null 2>&1; then ok "release pair image $CMP_ARCADEDB_SERVER_IMAGE"; else bad "release pair image absent: $CMP_ARCADEDB_SERVER_IMAGE"; fi
found=""
for d in $CMP_ARCADEDB_WHEEL_DIRS; do
    f="${d/#\~/$HOME}/$CMP_ARCADEDB_WHEEL_NAME"
    if [ -f "$f" ] && [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$CMP_ARCADEDB_WHEEL_SHA256" ]; then
        found="$f"
        break
    fi
done
if [ -n "$found" ]; then ok "release pair wheel $found"; else bad "release pair wheel with the pinned sha256 not found"; fi

govs="$(for c in 0 1 2 3 4 5 6 7 8 9 10 11; do cat "/sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor" 2>/dev/null; done | sort -u | tr '\n' ' ')"
if [ "$govs" = "powersave " ]; then ok "governor powersave on cpus 0-11"; else bad "governor on cpus 0-11: $govs"; fi
nt="$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)"
if [ "$nt" = 1 ]; then ok "turbo off, as for the rows at 0 us"; else warn "no_turbo is '${nt:-unreadable}', the rows at 0 us ran with 1 (the Worker's solo lane decides)"; fi
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 100 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 100"; fi

if [ -e rep-state.tsv ]; then warn "rep-state.tsv exists ($(wc -l <rep-state.tsv) lines): a claim of this study has already run here"; else ok "no rep-state.tsv: nothing ran in this study yet"; fi

# THE SAME CELLS as the rows at 0 us, group by group, from the generator of the frozen tree.
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then PY=(uv run --no-project python); fi
for group in $(python3 -c 'import json; print(" ".join(json.load(open("groups.json"))["groups"]))'); do
    if cells="$(OUT="${PHASE}1-$group" "${PY[@]}" cell_driver.py --list 2>&1)" &&
        said="$(printf '%s\n' "$cells" | python3 -c '
import json, sys
got = sorted(x.split("\t")[0] for x in sys.stdin.read().splitlines())
want = sorted(json.load(open("expected-cells.json"))[sys.argv[1]])
print(f"{len(got)} cells, wanted {len(want)}")
sys.exit(0 if got == want else 1)' "$group")"; then
        ok "group $group: $said"
    else
        bad "group $group: cell list differs: $cells"
    fi
done

if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else
    echo "PREFLIGHT FAILED: $fails"
    exit 1
fi
