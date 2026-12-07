#!/usr/bin/env bash
# A study folder of the SurrealDB lifecycle cells (humemai/mmdbbench#211), the format of the comparator rerun kit. The Worker starts it on a lane as `bash ./run_ab.sh` with OUT=<claim label> in the
# environment, HUMEM_HOST_LANE, HUMEM_HOST_CPUS (the unit is pinned to them: CPUAffinity) and, for a claim that declares it, HUMEM_HOST_MEMORY_GB.
#   OUT = <phase><round>-<group>: s1-sdblife, m1-sdbsmoke. The phase letter must be this kit's (config.env PHASE); the round is the repetition.
#   OUT = <phase>0-images: pull and build every image of the plan and verify them (lane solo, untimed, alone). Cell claims build and pull NOTHING.
# One claim = the cells of ONE group at ONE repetition (cell_driver.py has the rules, SUMMARY.txt one PASS/FAIL/SKIP line per cell).
# Everything is written below ./$OUT (SUMMARY.txt, analysis.txt, lane-check.json, logs/, results/, results.sha256); the Worker adds lane-evidence.json.
# Round 1 of sdblife is expected to end 7 (cells at their cap are valid results), which the Worker records as a failed job.
# Exit status: 0 every cell PASS, 2 usage, missing input, sums differ or plan and generator disagree, 4 a precondition failed, 5 REFUSED (not confined
# to the lane, lane not clean, another runner on the host), 6 a cell FAILED, 7 only censored timeouts, 124 the time limit, other: it broke.
# CMP_LOCAL=1 is the laptop rehearsal only (no lane check, no SHA256SUMS check, CMP_LOCAL_CPUS, CMP_FAKE_ENGINE): never a result.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a

OUT="${OUT:-}"
if ! [[ "$OUT" =~ ^([spm])([1-3]-[a-z0-9]+|0-images)$ ]] || [ "${BASH_REMATCH[1]}" != "$PHASE" ]; then
    echo "OUT must be <$PHASE><round 1-3>-<group> or <$PHASE>0-images (got '$OUT')" >&2
    exit 2
fi
if [[ "$OUT" == ?0-images ]]; then CMP_MAX_SECONDS="${CMP_IMAGES_MAX_SECONDS:-3600}"; fi
export OUT
O="$HERE/$OUT"
LOCAL="${CMP_LOCAL:-0}"
if [ "$LOCAL" != 1 ]; then
    (cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
        echo "the files differ from SHA256SUMS: a partial copy or an edit; rebuild the folder, never edit it" >&2
        exit 2
    }
fi
mkdir -p "$O"
if [ -e "$O/SUMMARY.txt" ]; then
    # a second start with this label (the Worker never reuses a failed job id, so this is a manual rerun): keep the old files aside
    prev="$O/prev-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$prev"
    for item in SUMMARY.txt analysis.txt lane-check.json REFUSED.txt stdout.txt logs results results.sha256 image-ids.json; do
        if [ -e "$O/$item" ]; then mv "$O/$item" "$prev/$item"; fi
    done
fi
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then
    PY=(uv run --no-project python)
fi
rc=0
timeout "${CMP_MAX_SECONDS:-86400}" "${PY[@]}" "$HERE/cell_driver.py" --out "$O" >"$O/stdout.txt" 2>&1 || rc=$?
cat "$O/SUMMARY.txt" 2>/dev/null || tail -n 40 "$O/stdout.txt"
exit "$rc"
