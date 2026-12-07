#!/usr/bin/env bash
# pull.sh m|s <work folder L>: after the claims of one study are done (m: the smoke; s: the three rounds): judge each claim on the mini
# (s_judge.py), pull its files into L/claims/<label>, check the sums, and check the rows (rows_check.py). Read only on the mini, every remote
# command niced and pinned to cores 18,19. Exit 0 only when every claim is judged OK and the rows are OK.
# The landing then takes the rows with the checklist's own line, which also matches these folders:
#   cat L/claims/s*/results/runs_page_a3a5d1245_2611_s*.jsonl > L/cmp_rows.jsonl
# PULL_STANDIN=<folder holding the two study folders> reads a local stand-in instead of the mini (the laptop rehearsal).
# The 10 us rerun (humemai/mmdbbench#114): only s exists here; every row is held to the 10 us idle hold (s_judge.py and kit/hold_check.py).
set -euo pipefail
K="${1:?usage: pull.sh m|s <L>}"
L="${2:?usage: pull.sh m|s <L>}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
export PYTHONDONTWRITEBYTECODE=1
STUDY="$(nice -n 19 uv run --no-project python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$K")"
case "$K" in
m)
    labels=(m1-sdbsmoke)
    only=(--smoke)
    ;;
s)
    labels=(s1-sdblife s2-sdblife s3-sdblife)
    only=()
    ;;
*)
    echo "usage: pull.sh m|s <L>" >&2
    exit 2
    ;;
esac
# remote <command>: run it in the study folder. The command is read from standard input by the remote shell, so the whole of it is niced and pinned.
if [ -n "${PULL_STANDIN:-}" ]; then
    remote() { (cd "$PULL_STANDIN/$STUDY" && bash -c "$1"); }
else
    remote() { printf 'cd humem-drill/repros/%s || exit 1\n%s\n' "$STUDY" "$1" | ssh -o BatchMode=yes mini "exec taskset -c 18,19 nice -n 19 bash -s"; }
fi
mkdir -p "$L/claims"
fails=0
files=()
for c in "${labels[@]}"; do
    echo "== judge $c"
    remote "cat $c/SUMMARY.txt && PYTHONDONTWRITEBYTECODE=1 python3 s_judge.py $c" || fails=$((fails + 1))
    test ! -e "$L/claims/$c"
    for f in SUMMARY.txt results results.sha256 lane-evidence.json lane-samples.jsonl image-ids.json lane-check.json; do
        if remote "test -e $c/$f"; then files+=("$c/$f"); fi
    done
done
remote "tar -cf - ${files[*]}" | tar -C "$L/claims" -xf -
rows=()
for c in "${labels[@]}"; do
    if (cd "$L/claims/$c/results" && sha256sum --quiet -c ../results.sha256); then echo "sums ok: $c"; else
        echo "BAD sums: $c"
        fails=$((fails + 1))
    fi
    rows+=("$L/claims/$c/results/runs_page_a3a5d1245_2611_$c.jsonl")
done
nice -n 19 uv run --no-project python -I "$NOTES/kit/hold_check.py" "${rows[@]}" || fails=$((fails + 1))
nice -n 19 uv run --no-project python -I "$NOTES/rows_check.py" "${only[@]}" "${rows[@]}" || fails=$((fails + 1))
if [ "$fails" = 0 ]; then echo "PULL OK: $K"; else
    echo "PULL FAILED: $fails problem(s)"
    exit 1
fi
