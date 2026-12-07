#!/usr/bin/env bash
# fetch_solo.sh OUT [--standin DIR]: copy the solo runs this pass is compared with from the mini into OUT (a new folder on disk, never /tmp).
# For each of the three solo studies: SUMMARY.txt, results/, lane-samples.jsonl and lane-evidence.json of every s* claim; for the rerun study also the
# dense second-pass files, under OUT/<study>/cmp/. Read only on the mini; every remote command is pinned to cores 18,19 at nice 19.
# --standin SRC reads the same layout from a local folder instead of the mini (rehearsal).
# Use the rerun kits' own pull.sh for the landing: this script judges nothing.
set -euo pipefail
OUT="${1:?usage: fetch_solo.sh OUT [--standin SRC]}"
STANDIN=""
if [ "${2:-}" = --standin ]; then STANDIN="${3:?--standin needs a folder}"; fi
test ! -e "$OUT"
mkdir -p "$OUT"
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
STUDIES=(cmp-small-2612-s-20261130-b5 cmp-crateoltp-2612-s-20261130-b2 cmp-sdblife-2611-s-20261130-b2)
for st in "${STUDIES[@]}"; do
    mkdir -p "$OUT/$st"
    # shellcheck disable=SC2016
    script='set -eu
    shopt -s nullglob
    files=()
    for d in s[1-9]-*/; do
        d="${d%/}"
        for f in SUMMARY.txt results lane-samples.jsonl lane-evidence.json; do
            if [ -e "$d/$f" ]; then files+=("$d/$f"); fi
        done
    done
    if [ "${#files[@]}" = 0 ]; then tar -czf - -T /dev/null; else tar -czf - "${files[@]}"; fi'
    if [ -n "$STANDIN" ]; then
        (cd "$STANDIN/$st" && bash -c "$script") | tar -xzf - -C "$OUT/$st"
    else
        printf 'cd humem-drill/repros/%s || exit 1\n%s\n' "$st" "$script" |
            ssh -o BatchMode=yes mini "exec taskset -c 18,19 nice -n 19 bash -s" | tar -xzf - -C "$OUT/$st"
    fi
done
st="${STUDIES[0]}"
mkdir -p "$OUT/$st/cmp"
if [ -n "$STANDIN" ]; then
    cp -r "$STANDIN/$st/cmp/." "$OUT/$st/cmp/"
else
    ssh -o BatchMode=yes mini "exec taskset -c 18,19 nice -n 19 bash -c 'cd humem-drill/repros/$st/repo/experiments/results && tar -czf - dense_mp5_small_*'" |
        tar -xzf - -C "$OUT/$st/cmp"
fi
for st in "${STUDIES[@]}"; do
    echo "$st: $(find "$OUT/$st" -maxdepth 2 -name SUMMARY.txt | wc -l) claims"
done
