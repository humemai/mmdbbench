#!/usr/bin/env bash
# The kit of the SurrealDB lifecycle cells (humemai/mmdbbench#211), in the format of the comparator rerun kit
# (.notes/bench/comparator-rerun-plan-20261125, humemai/mmdbbench#114) and of the CrateDB kit (repros/cratedb-oltp-2612-20261127, #202). Two study
# folders: the smoke (one repetition, never a result) and the three rounds, both on the mini's solo lane. The claims are in claims.tsv; preflight.sh
# runs on the idle mini before they are queued.
#   bash build_and_copy.sh build   builds both folders under ~/build-scratch, runs the static gates, lists the cells, seals each SHA256SUMS and
#                                  holds it to built.sha256: touches no host
#   bash build_and_copy.sh copy    rsync of the built folders to the mini, then sha256sum -c and bash -n THERE (each target name must be free),
#                                  every remote command niced and pinned to cores 18,19
# This script starts nothing on the mini and queues nothing.
# THE 10 us RERUN (2026-11-30, humemai/mmdbbench#114): the kit of the claims at 0 us with the CPU idle hold set to 10 us, refused otherwise
# (cell_driver.py, preflight.sh), checked on every row (s_judge.py, pull.sh), the images held to those of the rows at 0 us, and the three rounds
# only (the one smoke of the rerun is in the comparator kit cmp-rerun-hold10-20261130).
set -euo pipefail
MODE="${1:?usage: build_and_copy.sh build|copy}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$NOTES/../../../.." && pwd)"
# THE HARNESS: d0ae668cac on main (PR 213), which also contains 9254105 (#167). For these cells it runs the same lane, runner, caps, cap rule and
# images as the b4 comparator kit's e7ddfe6548: between the two, the files a cell runs differ only in the ArcadeDB addHierarchy stamp and in the
# generator's --repstate-dir option.
SHA=d0ae668cac9926224b550e96e54c659df8cc3030
B4_SHA=e7ddfe6548b8acc020d476ad0053e1787cba54c4
SAME_AS_B4=(experiments/runner.py experiments/l5_lifecycle.py experiments/l5_lifecycle_surreal.py experiments/surreal_common.py experiments/pagecache.py
    experiments/cap_rule.py experiments/cap_rule_2610.json experiments/Dockerfile.bench experiments/build_images.sh experiments/version_pin_check.py)
# THE COMPARATOR CHAIN'S PIN, as in kit b4: the installed pair of ArcadeDB 26.11.1. No ArcadeDB arm runs; the rows carry this commit and land with it
# in BENCH_COMPARATOR_PIN, beside the other comparator rows. It is the stamp of the rows, not the harness.
ADB_COMMIT=a3a5d124572608412aa187f9c4b290e071699473
ADB_WHEEL=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
ADB_WHEEL_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
ADB_IMAGE=arcadedb-c25:a3a5d1245
ADB_DIRS="~/dress-2611/wt/jvm/bindings/python/dist ~/leanov-wt/jvm/bindings/python/dist ~/fourarm-catchup-wt/jvm/bindings/python/dist"
# the client image of the b4 comparator cells (image-ids.json of s1-sdb, read on 2026-11-27); preflight.sh says when it has changed since
CLIENT_SEEN=sha256:7131cd492415c56e64f6b34dbacfeb9605be5a8a07ffc5679c681030d076c541
PYRUN=(nice -n 19 uv run --no-project python -I)
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
export PYTHONDONTWRITEBYTECODE=1

plan_of() { "${PYRUN[@]}" -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$1"; }
BUILD="$(plan_of build)"
BASE="$HOME/build-scratch/cmpb5/build" # disk, not /tmp (RAM)
KIT_PY=(cell_driver.py image_check.py lane_runner.py check_run.py s_judge.py hold_check.py)

(cd "$NOTES" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit sources differ from $NOTES/SHA256SUMS: reseal on purpose, then build" >&2
    exit 2
}

if [ "$MODE" = build ]; then
    test "$(git -C "$REPO" cat-file -t "$SHA")" = commit
    git -C "$REPO" merge-base --is-ancestor "$SHA" origin/main
    git -C "$REPO" merge-base --is-ancestor 9254105 "$SHA"
    git -C "$REPO" diff --quiet "$B4_SHA" "$SHA" -- "${SAME_AS_B4[@]}"
    echo "harness ${SHA:0:10} is on main, contains 9254105, and the ${#SAME_AS_B4[@]} files a cell runs equal those of ${B4_SHA:0:10}"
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
        cp -p "$NOTES/images-arms.json" "$d/images-arms.json"
        cp -p "$NOTES/expected-image-ids.json" "$d/expected-image-ids.json"
        cp -p "$NOTES/groups-$k.json" "$d/groups.json"
        chmod +x "$d/run_ab.sh"
        {
            printf 'COMMIT=%s\nCMP_CHAIN_PIN=%s\nPHASE=%s\nBENCH_HOST=mini\nALLOWED_LANES="solo"\nEXPECT_GOVERNOR=powersave\n' "$SHA" "$ADB_COMMIT" "$k"
            printf 'CMP_LANE_MEM_GB=48\nCMP_MAX_SECONDS=%s\nSEED=20261127\nBUILD=%s\nIMAGE_LANES="solo"\nCMP_IMAGES_MAX_SECONDS=3600\n' "$secs" "$BUILD"
            printf 'CMP_ARCADEDB_WHEEL_NAME=%s\nCMP_ARCADEDB_WHEEL_SHA256=%s\nCMP_ARCADEDB_SERVER_IMAGE=%s\n' "$ADB_WHEEL" "$ADB_WHEEL_SHA" "$ADB_IMAGE"
            printf 'CMP_ARCADEDB_WHEEL_DIRS="%s"\nCMP_CLIENT_IMAGE=%s\nBENCH_CPU_DMA_LATENCY_US=10\n' "$ADB_DIRS" "$CLIENT_SEEN"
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
            echo "study $st group $g, cells selected by cell_driver.py --list:"
            (cd "$d" && set -a && . ./config.env && set +a && PHASE="$k" OUT="${k}1-$g" nice -n 19 uv run --no-project python cell_driver.py --list)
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
        ssh -o BatchMode=yes mini "exec $pin bash -s" <<REMOTE
set -euo pipefail
cd humem-drill/repros/$st
sha256sum --quiet -c SHA256SUMS
bash -n run_ab.sh
ls -l run_ab.sh
echo sums-ok:$st
REMOTE
    done
    echo "copied; nothing is queued: run preflight.sh on the mini, then queue claims.tsv (smoke first)"
else
    echo "usage: build_and_copy.sh build|copy" >&2
    exit 2
fi
