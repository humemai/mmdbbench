#!/usr/bin/env bash
# pull.sh m|s <work folder L>: after the claims of one study are done (m: the smoke; s: the 27 claims of the three rounds): judge each claim on the
# mini (s_judge.py, which holds every row to the 10 us idle hold), pull its files into L/claims/<label>, check the sums, hold the pulled rows to
# 10 us again (hold_check.py) and, for s, pull the dense second-pass folder into L/cmp. Read only on the mini, every remote command pinned to cores
# 18,19 at nice 19. Exit 0 only when every claim is judged OK and every row is OK. L/claims/<label> must not exist: use a fresh L.
# The landing then takes the rows with the checklist's own line:
#   cat L/claims/s*/results/runs_page_a3a5d1245_2611_s*.jsonl > L/cmp_rows.jsonl
# PULL_STANDIN=<folder holding the study folders> reads a local stand-in instead of the mini (the laptop rehearsal).
set -euo pipefail
K="${1:?usage: pull.sh m|s <L>}"
L="${2:?usage: pull.sh m|s <L>}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
export PYTHONDONTWRITEBYTECODE=1
STUDY="$(nice -n 19 uv run --no-project python -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$NOTES/studies.json" "$K")"
mapfile -t labels < <(awk -F'\t' -v s="$STUDY" '$6 == s && $7 !~ /0-images$/ {print $7}' "$NOTES/claims.tsv")
case "$K" in
m) want=1 ;;
s) want=3 ;;
*)
    echo "usage: pull.sh m|s <L>" >&2
    exit 2
    ;;
esac
if [ "${#labels[@]}" != "$want" ]; then
    echo "claims.tsv names ${#labels[@]} claims of $STUDY, wanted $want" >&2
    exit 2
fi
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
results=()
for c in "${labels[@]}"; do
    if (cd "$L/claims/$c/results" && sha256sum --quiet -c ../results.sha256); then echo "sums ok: $c"; else
        echo "BAD sums: $c"
        fails=$((fails + 1))
    fi
    results+=("$L/claims/$c/results")
done
nice -n 19 uv run --no-project python -I "$NOTES/kit/hold_check.py" "${results[@]}" || fails=$((fails + 1))
if [ "$K" = s ]; then
    test ! -e "$L/cmp/dense_mp5_small_a3a5d1245_2611"
    mkdir -p "$L/cmp"
    remote "tar -C repo/experiments/results -cf - dense_mp5_small_a3a5d1245_2611" | tar -C "$L/cmp" -xf -
    n="$(find "$L/cmp/dense_mp5_small_a3a5d1245_2611" -name '*.json' | wc -l)"
    if [ "$n" = 21 ]; then echo "dense second-pass files: $n"; else
        echo "BAD dense second-pass files: $n, wanted 21"
        fails=$((fails + 1))
    fi
fi
if [ "$fails" = 0 ]; then echo "PULL OK: $K"; else
    echo "PULL FAILED: $fails problem(s)"
    exit 1
fi
