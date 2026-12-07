#!/usr/bin/env bash
# preflight.sh: read-only checks on the IDLE mini before the claims of humemai/mmdbbench#211 are queued. Run it on the mini, in a study folder:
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

# THE CPU IDLE HOLD (humemai/mmdbbench#114): the published rows and the ArcadeDB 26.12.1 rows run at 10 us; the runner reads an unset value as 0.
if [ "${BENCH_CPU_DMA_LATENCY_US:-unset}" = 10 ]; then ok "idle hold BENCH_CPU_DMA_LATENCY_US=10"; else bad "idle hold BENCH_CPU_DMA_LATENCY_US is '${BENCH_CPU_DMA_LATENCY_US:-unset}', not 10"; fi
if [ -w /dev/cpu_dma_latency ]; then ok "/dev/cpu_dma_latency is writable"; else bad "/dev/cpu_dma_latency is not writable: the rows would say held false"; fi

# THE SAME IMAGES as the rows at 0 us (their image-ids.json): a rebuilt tag is another image.
if said="$(python3 -c '
import json, subprocess, sys
want = json.load(open("expected-image-ids.json"))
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
if running="$(docker ps --format '{{.Names}}' 2>&1)"; then
    if [ -z "$running" ]; then ok "no container runs"; else warn "containers run: $(echo "$running" | tr '\n' ' ')"; fi
else
    bad "docker cannot be asked: $running"
fi

cid="$(docker image inspect --format '{{.Id}}' dbbench:client 2>/dev/null)"
if [ -z "$cid" ]; then
    bad "dbbench:client absent (the images claim ${PHASE}0-images of this study builds it: only when no comparator rerun claim is pending)"
elif [ "$cid" = "$CMP_CLIENT_IMAGE" ]; then
    ok "dbbench:client is the image of the b4 comparator cells ($cid)"
else
    warn "dbbench:client changed since the b4 comparator cells: $cid, was $CMP_CLIENT_IMAGE (find out what rebuilt it before queueing; the claim verifies its packages)"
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

# the lane's databases live in a host directory (runner.LC_HOST_DIR) that must be writable by the user and on a real filesystem (a cold open)
LC=/var/tmp/arcadedb-lifecycle
if [ -e "$LC" ]; then
    if [ -d "$LC" ] && [ -w "$LC" ]; then ok "$LC is writable"; else bad "$LC exists and is not a writable directory"; fi
    probe="$LC"
else
    if [ -w /var/tmp ]; then ok "$LC is absent, the runner creates it"; else bad "/var/tmp is not writable"; fi
    probe=/var/tmp
fi
fs="$(stat -f -c %T "$probe")"
case "$fs" in
tmpfs | ramfs | overlayfs) bad "$probe is on $fs: no cold open can be produced there" ;;
*) ok "$probe is on $fs" ;;
esac

govs="$(for c in 0 1 2 3 4 5 6 7 8 9 10 11; do cat "/sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor" 2>/dev/null; done | sort -u | tr '\n' ' ')"
if [ "$govs" = "powersave " ]; then ok "governor powersave on cpus 0-11"; else bad "governor on cpus 0-11: $govs"; fi
nt="$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)"
if [ "$nt" = 1 ]; then ok "turbo off, as for the b4 comparator cells"; else warn "no_turbo is '${nt:-unreadable}', the comparator cells ran with 1 (the Worker's solo lane decides)"; fi
for h in /sys/class/hwmon/hwmon*; do
    if [ "$(cat "$h/name" 2>/dev/null)" = coretemp ]; then
        echo "INFO package temperature $(($(cat "$h/temp1_input") / 1000)) C (each cell waits for 70 C or less, up to 15 min)"
    fi
done
free_gb="$(df -BG --output=avail "$probe" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 50 ]; then ok "free disk $free_gb GB under $probe"; else bad "free disk ${free_gb:-?} GB under $probe, wanted 50"; fi
mem_gb="$(($(awk '/^MemAvailable:/ {print $2}' /proc/meminfo) / 1048576))"
if [ "$mem_gb" -ge 32 ]; then ok "available memory $mem_gb GiB"; else warn "available memory $mem_gb GiB, the claim declares 24 and admission adds 8"; fi

if [ -e rep-state.tsv ]; then warn "rep-state.tsv exists ($(wc -l <rep-state.tsv) lines): a claim of this study has already run here"; else ok "no rep-state.tsv: nothing ran in this study yet"; fi

group="$(python3 -c 'import json; print(next(iter(json.load(open("groups.json"))["groups"])))')"
want="$(python3 -c 'import json; print(len(next(iter(json.load(open("groups.json"))["groups"].values()))["expect_labels"]))')"
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then PY=(uv run --no-project python); fi
if cells="$(OUT="${PHASE}1-$group" "${PY[@]}" cell_driver.py --list 2>&1)" && [ "$(echo "$cells" | grep -c '^lifecycle/lc[0-9a-z]*/surrealdb_lifecycle/')" = "$want" ] && [ "$(echo "$cells" | wc -l)" = "$want" ]; then
    ok "$want cells selected:"
    echo "$cells"
else
    bad "cell list ($want wanted): $cells"
fi

if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else
    echo "PREFLIGHT FAILED: $fails"
    exit 1
fi
