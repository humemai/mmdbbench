#!/usr/bin/env bash
# build.sh build SOLO | copy
#   build SOLO  makes the study folder under ~/build-scratch/par195/build from the three solo studies' sealed folders (harness trees, drivers, group
#               and image files, byte for byte) and from SOLO (fetch_solo.sh's folder): cells.json, bounds.txt, schedule.json, claims.tsv and
#               estimate.txt; runs the static gates and equiv_check.py, seals SHA256SUMS, copies the generated files back here and fills PREREG.md.
#               Touches no host.
#   copy        rsync of the built folder to the mini and sha256sum -c there, pinned to cores 18,19 at nice 19. Starts and queues nothing.
# Run `build` under the heavy-work locks of the laptop (~/repos/humemai/CLAUDE.md memory: flock, nice 19, cores 12-15).
set -euo pipefail
MODE="${1:?usage: build.sh build SOLO | copy}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
STUDY=cmp-par195-2612-s-20261202
SRCBASE="${PAR_SRC_BASE:-$HOME/build-scratch/cmpb5/build}"
BASE="${PAR_BASE:-$HOME/build-scratch/par195/build}"
D="$BASE/$STUDY"
declare -A SRC=([b5]=cmp-small-2612-s-20261130-b5 [crate]=cmp-crateoltp-2612-s-20261130-b2 [sdblife]=cmp-sdblife-2611-s-20261130-b2)
declare -A KIT=([b5]=cmp-rerun-hold10-20261130 [crate]=cratedb-oltp-2612-hold10-20261130 [sdblife]=sdb-lifecycle-2611-hold10-20261130)
CODE=(analyze.py cellspec.py common.py inventory.py odds.py pair_driver.py plan.py slot_runner.py smoke_judge.py)
export PYTHONDONTWRITEBYTECODE=1
PY=(nice -n 19 uv run --no-project python)

if [ "$MODE" = build ]; then
    SOLO="$(cd "${2:?build needs the folder of the solo runs}" && pwd)"
    GEN="$NOTES/generated"
    # a stand-in solo folder (rehearsal only) is marked, goes to its own place, and can be neither copied nor pass preflight
    if [ -e "$SOLO/STANDIN.txt" ]; then
        BASE="$HOME/build-scratch/par195/standin-build"
        D="$BASE/$STUDY"
        GEN="$NOTES/generated-standin"
    fi
    for k in b5 crate sdblife; do
        st="${SRC[$k]}"
        want="$(awk -v n="$st/SHA256SUMS" '$2 == n {print $1}' "$NOTES/../${KIT[$k]}/built.sha256")"
        got="$(sha256sum "$SRCBASE/$st/SHA256SUMS" | cut -d' ' -f1)"
        if [ -z "$want" ] || [ "$want" != "$got" ]; then
            echo "$st: the built folder is not the one that was sealed and copied ($got, wanted $want)" >&2
            exit 2
        fi
        (cd "$SRCBASE/$st" && sha256sum --quiet -c SHA256SUMS)
    done
    test ! -e "$D"
    mkdir -p "$D/src" "$D/slot/A" "$D/slot/B"
    for k in b5 crate sdblife; do
        st="${SRC[$k]}"
        # exactly the files the solo study's own SHA256SUMS names (no results, no cache)
        mkdir -p "$D/src/$k"
        (cd "$SRCBASE/$st" && cut -d' ' -f3- SHA256SUMS | tar -cf - -T - SHA256SUMS) | tar -xf - -C "$D/src/$k"
        for s in A B; do
            mkdir -p "$D/slot/$s/$k"
            cp -a "$D/src/$k/repo" "$D/slot/$s/$k/repo"
        done
    done
    for f in "${CODE[@]}" run_ab.sh preflight.sh config.env; do cp -p "$NOTES/$f" "$D/$f"; done
    bash -n "$D/run_ab.sh"
    bash -n "$D/preflight.sh"
    bash -n "$D/config.env"
    bash -n "$NOTES/pull.sh"
    bash -n "$NOTES/fetch_solo.sh"
    files=()
    for f in "${CODE[@]}"; do files+=("$D/$f"); done
    files+=("$NOTES/equiv_check.py" "$NOTES/fake_runner.py" "$NOTES/rehearse_check.py" "$NOTES/build_prereg.py")
    "${PY[@]}" -I -c '
import sys
for n in sys.argv[1:]:
    compile(open(n, encoding="utf-8").read(), n, "exec")
print("compile ok:", len(sys.argv) - 1, "files")' "${files[@]}"
    nice -n 19 uv run --no-project --with pyflakes python -m pyflakes "${files[@]}"
    echo "pyflakes ok"
    "${PY[@]}" "$D/inventory.py" "$SOLO" "$D/cells.json"
    "${PY[@]}" "$D/analyze.py" --bounds "$D"
    "${PY[@]}" "$D/plan.py" "$D"
    "${PY[@]}" -I "$NOTES/equiv_check.py" "$D" "$BASE/equiv-work"
    if [ -e "$SOLO/STANDIN.txt" ]; then cp "$SOLO/STANDIN.txt" "$D/STANDIN.txt"; fi
    find "$D" -name __pycache__ -prune -exec rm -rf {} +
    (cd "$D" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sed 's# \./# #' >SHA256SUMS && sha256sum --quiet -c SHA256SUMS)
    mkdir -p "$GEN"
    for f in cells.json bounds.txt schedule.json claims.tsv estimate.txt SHA256SUMS; do cp "$D/$f" "$GEN/$f"; done
    if [ ! -e "$D/STANDIN.txt" ]; then cp "$D/claims.tsv" "$NOTES/claims.tsv"; fi
    "${PY[@]}" -I "$NOTES/build_prereg.py" "$NOTES" "$D"
    echo "built $D ($(du -sh "$D" | cut -f1)); nothing copied, nothing queued"
elif [ "$MODE" = copy ]; then
    export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
    pin="taskset -c 18,19 nice -n 19"
    test ! -e "$D/STANDIN.txt"
    (cd "$D" && sha256sum --quiet -c SHA256SUMS)
    cmp "$D/SHA256SUMS" "$NOTES/generated/SHA256SUMS"
    ssh -o BatchMode=yes mini "exec $pin bash -c 'test ! -e humem-drill/repros/$STUDY && echo target-name-free:$STUDY'"
    rsync -a --rsync-path="$pin rsync" "$D/" "mini:humem-drill/repros/$STUDY/"
    printf 'set -euo pipefail\ncd humem-drill/repros/%s\nsha256sum --quiet -c SHA256SUMS\nbash -n run_ab.sh\necho sums-ok:%s\n' "$STUDY" "$STUDY" |
        ssh -o BatchMode=yes mini "exec $pin bash -s"
    echo "copied; nothing is queued: run preflight.sh on the mini, then queue claims.tsv (the smoke m1 first)"
else
    echo "usage: build.sh build SOLO | copy" >&2
    exit 2
fi
