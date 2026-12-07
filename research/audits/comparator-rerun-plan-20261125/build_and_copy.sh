#!/usr/bin/env bash
# Builds the study folders of the comparator rerun (humemai/mmdbbench#114) and, on request, copies them to the mini. Read README.md first.
#   bash build_and_copy.sh build          builds KITS locally (default m = the smoke), runs the static gates, prints the sums: touches no host
#   bash build_and_copy.sh copy           rsync -az of the built kits to the mini, then sha256sum -c and bash -n THERE (the target name must be free)
# Environment: KITS="m s p" (m smoke, s solo kit of phase S, p compare2 kit of phase P; default m), BUILD (the suffix of the study names:
# a folder name is never reused after a failed job, so a rebuild is the next BUILD, default b3), HARNESS_SHA=<40 hex> (default: the squash of PR 185
# on main, which is PR 178 plus the list cpuset fix; before another commit read `git diff <old>..<new> --stat -- experiments/`).
# This script starts nothing on the mini and queues nothing. Light local work only (uv, tar, sha256sum, bash -n, compile, pyflakes).
set -euo pipefail
MODE="${1:?usage: build_and_copy.sh build|copy}"
KITS="${KITS:-m}"
export BUILD="${BUILD:-b4}"
# THE COMPARATOR CHAIN'S PIN: the installed pair of the latest stable ArcadeDB release the page is on (26.11.1, JVM wheel + matched server image), read on
# the mini on 2026-11-25. No ArcadeDB arm runs; rows are stamped with this commit and land with it in BENCH_COMPARATOR_PIN (README, third addendum).
ADB_COMMIT=a3a5d124572608412aa187f9c4b290e071699473
ADB_WHEEL=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
ADB_WHEEL_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
ADB_IMAGE=arcadedb-c25:a3a5d1245
ADB_DIRS="~/dress-2611/wt/jvm/bindings/python/dist ~/leanov-wt/jvm/bindings/python/dist ~/fourarm-catchup-wt/jvm/bindings/python/dist"
SHA="${HARNESS_SHA:-e7ddfe6548b8acc020d476ad0053e1787cba54c4}"
REPO="$HOME/repos/humemai/mmdbbench"
NOTES="$REPO/.notes/bench/comparator-rerun-plan-20261125"
BASE="$HOME/build-scratch/cmp-rerun-$BUILD"           # disk, not /tmp (RAM)
PYRUN=(nice -n 19 uv run --no-project python -I)
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh

study_of() { "${PYRUN[@]}" -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$1"; }

if [ "$MODE" = build ]; then
    test "$(git -C "$REPO" cat-file -t "$SHA")" = commit
    df -h "$HOME/build-scratch" | tail -1
    mkdir -p "$BASE"
    # the plan outputs for this BUILD: studies.json, kit-groups-*.json, claims*.tsv (the claims name the studies built here)
    (cd "$NOTES" && "${PYRUN[@]}" plan.py >/dev/null)
    for k in $KITS; do
        case "$k" in
        s) lanes="solo"; mem=48; secs=14400 ;;
        p) lanes="compare2"; mem=12; secs=14400 ;;
        m) lanes="compare2"; mem=12; secs=1800 ;;
        *) echo "unknown kit $k" >&2; exit 2 ;;
        esac
        st="$(study_of "$k")"
        d="$BASE/$st"
        test ! -e "$d"
        mkdir -p "$d/repo"
        git -C "$REPO" archive "$SHA" experiments | tar -x -C "$d/repo"
        (cd "$d/repo/experiments" && "${PYRUN[@]}" version_pin_check.py)
        for f in cell_driver.py image_check.py lane_runner.py check_run.py run_ab.sh; do cp -p "$NOTES/kit/$f" "$d/$f"; done
        cp -p "$NOTES/images-arms.json" "$d/images-arms.json"
        chmod +x "$d/run_ab.sh"
        cp -p "$NOTES/kit-groups-$k.json" "$d/groups.json"
        printf 'COMMIT=%s\nCMP_CHAIN_PIN=%s\nPHASE=%s\nBENCH_HOST=mini\nALLOWED_LANES="%s"\nEXPECT_GOVERNOR=powersave\nCMP_LANE_MEM_GB=%s\nCMP_MAX_SECONDS=%s\nSEED=%s\nBUILD=%s\nIMAGE_LANES="solo"\nCMP_IMAGES_MAX_SECONDS=3600\nCMP_ARCADEDB_WHEEL_NAME=%s\nCMP_ARCADEDB_WHEEL_SHA256=%s\nCMP_ARCADEDB_SERVER_IMAGE=%s\nCMP_ARCADEDB_WHEEL_DIRS="%s"\n' \
            "$SHA" "$ADB_COMMIT" "$k" "$lanes" "$mem" "$secs" "$(study_of seed_s)" "$BUILD" "$ADB_WHEEL" "$ADB_WHEEL_SHA" "$ADB_IMAGE" "$ADB_DIRS" > "$d/config.env"
        # static gates on THESE bytes: bash -n, compile (scope errors too), pyflakes; then the cell list of every group of the kit
        bash -n "$d/run_ab.sh"
        "${PYRUN[@]}" -c '
import sys
for n in sys.argv[1:]:
    compile(open(n, encoding="utf-8").read(), n, "exec")
print("compile ok:", len(sys.argv) - 1, "files")' "$d/cell_driver.py" "$d/image_check.py" "$d/lane_runner.py" "$d/check_run.py"
        nice -n 19 uv run --no-project --with pyflakes python -m pyflakes "$d/cell_driver.py" "$d/image_check.py" "$d/lane_runner.py" "$d/check_run.py"
        for g in $("${PYRUN[@]}" -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))["groups"]))' "$d/groups.json"); do
            n=$(cd "$d" && set -a && . ./config.env && set +a && PHASE="$k" OUT="${k}1-$g" nice -n 19 uv run --no-project python cell_driver.py --list 2>&1 | wc -l || true)
            echo "kit $k group $g: $n lines from cell_driver.py --list (the cell list of the generator, cut to the group's exact arms)"
        done
        find "$d" -name __pycache__ -prune -exec rm -rf {} +
        (cd "$d" && find . -type f ! -name SHA256SUMS ! -name '*.pyc' -print0 | sort -z | xargs -0 sha256sum | sed 's# \./# #' > SHA256SUMS && sha256sum --quiet -c SHA256SUMS && echo "$st sums ok")
        sha256sum "$d/SHA256SUMS"
    done
    echo "built under $BASE; nothing copied, nothing queued"
elif [ "$MODE" = copy ]; then
    for k in $KITS; do
        st="$(study_of "$k")"
        d="$BASE/$st"
        test -f "$d/SHA256SUMS"
        ssh mini "cd ~/humem-drill/repros && test ! -e $st && echo target-name-free:$st"
        rsync -az "$d/" "mini:humem-drill/repros/$st/"
        ssh mini "docker image inspect $ADB_IMAGE >/dev/null && sha256sum ~/leanov-wt/jvm/bindings/python/dist/$ADB_WHEEL | grep -q ^$ADB_WHEEL_SHA && echo release-pair-ok"
        ssh mini "cd ~/humem-drill/repros/$st && sha256sum --quiet -c SHA256SUMS && bash -n run_ab.sh && ls -l run_ab.sh && echo sums-ok:$st"
    done
    echo "copied; nothing is queued: the claims are in claims-smoke.tsv, claims.tsv"
else
    echo "usage: build_and_copy.sh build|copy" >&2
    exit 2
fi
