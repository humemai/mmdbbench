#!/usr/bin/env bash
# The LadybugDB cells of the comparator rerun of humemai/mmdbbench#114, at LadybugDB 0.23.1 (humemai/mmdbbench#138, #248), at the 10 us CPU idle
# hold of the published rows. Made from cmp-rerun-hold10-20261130 (b5): same kit, release pair, group cells (11), lane, caps, seed, and
# repetitions (3). Differences: harness c74f9926ce (ladybug==0.23.1 and its vector extension sha256), one group (ladybug), and an
# images claim s0-images that rebuilds dbbench:client and dbbench:dense; the cell claims accept only the image ids that claim recorded
# (CMP_EXPECTED_IMAGES) and refuse (exit 4) before it ended PASS. The images claim replaces dbbench:client and dbbench:dense under every
# other comparator, so it runs only after every claim of #114 has ended (the b5, CrateDB and SurrealDB lifecycle claims check the old ids).
#   bash build_and_copy.sh build   builds the folder under ~/build-scratch/lb0231, runs the static gates, lists the cells, seals SHA256SUMS
#   bash build_and_copy.sh copy    rsync to the mini, then sha256sum -c and bash -n THERE, pinned to cores 18,19 at nice 19
# This script starts nothing on the mini and queues nothing.
set -euo pipefail
MODE="${1:?usage: build_and_copy.sh build|copy}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$NOTES/../../../.." && pwd)"
SHA=c74f9926cebddc0c4e380c9f005258e43e492d8d # main with humemai/mmdbbench#248 (LadybugDB 0.23.1)
ADB_COMMIT=a3a5d124572608412aa187f9c4b290e071699473
ADB_WHEEL=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
ADB_WHEEL_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
ADB_IMAGE=arcadedb-c25:a3a5d1245
ADB_DIRS="~/dress-2611/wt/jvm/bindings/python/dist ~/leanov-wt/jvm/bindings/python/dist ~/fourarm-catchup-wt/jvm/bindings/python/dist"
PYRUN=(nice -n 19 uv run --no-project python -I)
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
export PYTHONDONTWRITEBYTECODE=1

plan_of() { "${PYRUN[@]}" -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$1"; }
BUILD="$(plan_of build)"
BASE="$HOME/build-scratch/lb0231/build" # disk, not /tmp (RAM)
KIT_PY=(cell_driver.py image_check.py lane_runner.py check_run.py s_judge.py hold_check.py)

(cd "$NOTES" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit sources differ from $NOTES/SHA256SUMS: reseal on purpose, then build" >&2
    exit 2
}

if [ "$MODE" = build ]; then
    test "$(git -C "$REPO" cat-file -t "$SHA")" = commit
    df -h "$HOME" | tail -1
    mkdir -p "$BASE"
    for k in s; do
        case "$k" in
        s) secs=14400 ;;
        m) secs=3600 ;;
        esac
        st="$(plan_of "$k")"
        d="$BASE/$st"
        test ! -e "$d"
        mkdir -p "$d/repo"
        git -C "$REPO" archive "$SHA" experiments | tar -x -C "$d/repo"
        (cd "$d/repo/experiments" && "${PYRUN[@]}" version_pin_check.py)
        for f in "${KIT_PY[@]}" run_ab.sh preflight.sh; do cp -p "$NOTES/kit/$f" "$d/$f"; done
        cp -p "$NOTES/images-arms.json" "$NOTES/expected-cells.json" "$d/"
        cp -p "$NOTES/groups-$k.json" "$d/groups.json"
        chmod +x "$d/run_ab.sh"
        {
            printf 'COMMIT=%s\nCMP_CHAIN_PIN=%s\nPHASE=%s\nBENCH_HOST=mini\nALLOWED_LANES="solo"\nEXPECT_GOVERNOR=powersave\n' "$SHA" "$ADB_COMMIT" "$k"
            printf 'CMP_LANE_MEM_GB=48\nCMP_MAX_SECONDS=%s\nSEED=20261125\nBUILD=%s\nIMAGE_LANES="solo"\nCMP_IMAGES_MAX_SECONDS=3600\n' "$secs" "$BUILD"
            printf 'CMP_ARCADEDB_WHEEL_NAME=%s\nCMP_ARCADEDB_WHEEL_SHA256=%s\nCMP_ARCADEDB_SERVER_IMAGE=%s\n' "$ADB_WHEEL" "$ADB_WHEEL_SHA" "$ADB_IMAGE"
            printf 'CMP_ARCADEDB_WHEEL_DIRS="%s"\nBENCH_CPU_DMA_LATENCY_US=10\nCMP_EXPECTED_IMAGES=s0-images/image-ids.json\n' "$ADB_DIRS"
        } >"$d/config.env"
        # static gates on THESE bytes: bash -n, compile (scope errors too), pyflakes; then the cell list of every group of the study
        bash -n "$d/run_ab.sh"
        bash -n "$d/preflight.sh"
        bash -n "$d/config.env"
        files=()
        for f in "${KIT_PY[@]}"; do files+=("$d/$f"); done
        "${PYRUN[@]}" -c '
import sys
for n in sys.argv[1:]:
    compile(open(n, encoding="utf-8").read(), n, "exec")
print("compile ok:", len(sys.argv) - 1, "files")' "${files[@]}"
        nice -n 19 uv run --no-project --with pyflakes python -m pyflakes "${files[@]}"
        echo "pyflakes ok"
        for g in $("${PYRUN[@]}" -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))["groups"]))' "$d/groups.json"); do
            (cd "$d" && set -a && . ./config.env && set +a && PHASE="$k" OUT="${k}1-$g" nice -n 19 uv run --no-project python cell_driver.py --list) |
                "${PYRUN[@]}" -c '
import json, sys
got = sorted(x.split("\t")[0] for x in sys.stdin.read().splitlines())
want = sorted(json.load(open(sys.argv[1]))[sys.argv[2]])
print(f"group {sys.argv[2]}: {len(got)} cells listed, {len(want)} in the b5 claim:", "same" if got == want else "DIFFERENT")
sys.exit(0 if got == want else 1)' "$d/expected-cells.json" "$g"
        done
        find "$d" -name __pycache__ -prune -exec rm -rf {} +
        (cd "$d" && find . -type f ! -name SHA256SUMS ! -name '*.pyc' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sed 's# \./# #' >SHA256SUMS &&
            sha256sum --quiet -c SHA256SUMS && echo "$st sums ok: $(wc -l <SHA256SUMS) files")
    done
    got="$(cd "$BASE" && sha256sum "$(plan_of s)/SHA256SUMS")"
    printf '%s\n' "$got"
    if [ -f "$NOTES/built.sha256" ]; then
        if [ "$got" = "$(cat "$NOTES/built.sha256")" ]; then
            echo "built folders match built.sha256"
        else
            echo "the built folders differ from $NOTES/built.sha256" >&2
            exit 2
        fi
    fi
    echo "built under $BASE; nothing copied, nothing queued"
elif [ "$MODE" = copy ]; then
    test -f "$NOTES/built.sha256"
    (cd "$BASE" && sha256sum --quiet -c "$NOTES/built.sha256")
    pin="taskset -c 18,19 nice -n 19"
    for k in s; do
        st="$(plan_of "$k")"
        d="$BASE/$st"
        (cd "$d" && sha256sum --quiet -c SHA256SUMS)
        ssh -o BatchMode=yes mini "exec $pin bash -c 'test ! -e humem-drill/repros/$st && echo target-name-free:$st'"
        rsync -az --rsync-path="$pin rsync" "$d/" "mini:humem-drill/repros/$st/"
        printf 'set -euo pipefail\ncd humem-drill/repros/%s\nsha256sum --quiet -c SHA256SUMS\nbash -n run_ab.sh\nls -l run_ab.sh\necho sums-ok:%s\n' "$st" "$st" |
            ssh -o BatchMode=yes mini "exec $pin bash -s"
    done
    echo "copied; nothing is queued: run preflight.sh on the mini, then queue s0-images after every #114 claim has ended, then s1 to s3"
else
    echo "usage: build_and_copy.sh build|copy" >&2
    exit 2
fi
