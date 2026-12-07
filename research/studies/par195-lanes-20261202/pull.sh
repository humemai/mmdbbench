#!/usr/bin/env bash
# pull.sh m|s L [BUILD]: pull the parallel pass from the mini into the fresh folder L, read only, every remote command pinned to cores 18,19 at nice 19.
#   m  after the smoke: pulls m1 and judges it (smoke_judge.py). Exit 0: queue the other claims.
#   s  after the claims (and again after a top-up): pulls every claim's records, samples, rows and the Worker's evidence, then runs analyze.py.
# BUILD is the built study folder on this laptop (default ~/build-scratch/par195/build/<study>).
set -euo pipefail
K="${1:?usage: pull.sh m|s L [BUILD]}"
L="${2:?usage: pull.sh m|s L [BUILD]}"
NOTES="$(cd "$(dirname "$0")" && pwd)"
STUDY=cmp-par195-2612-s-20261202
BUILD="${3:-$HOME/build-scratch/par195/build/$STUDY}"
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
export PYTHONDONTWRITEBYTECODE=1
test ! -e "$L"
mkdir -p "$L/runs"
case "$K" in
m) pat='m1 m1-r[0-9]' ;;
s) pat='q[0-9][0-9] q[0-9][0-9]-r[0-9] t[12] t[12]-r[0-9]' ;;
*)
    echo "usage: pull.sh m|s L [BUILD]" >&2
    exit 2
    ;;
esac
printf 'set -eu\ncd humem-drill/repros/%s\nshopt -s nullglob\nfiles=()\nfor d in %s; do\n  for f in SUMMARY.txt records.jsonl samples.jsonl runs lane-evidence.json lane-check.json pre logs; do\n    if [ -e "$d/$f" ]; then files+=("$d/$f"); fi\n  done\ndone\ntar -czf - "${files[@]}"\n' "$STUDY" "$pat" |
    ssh -o BatchMode=yes mini "exec taskset -c 18,19 nice -n 19 bash -s" | tar -xzf - -C "$L/runs"
cat "$L"/runs/*/SUMMARY.txt | grep -E '^(RESULT|FAIL|TIMEOUT|REFUSED)' || true
if [ "$K" = m ]; then
    nice -n 19 uv run --no-project python -I "$NOTES/smoke_judge.py" "$BUILD" "$L/runs"
else
    nice -n 19 uv run --no-project --with numpy --with scipy python -I "$BUILD/analyze.py" "$BUILD" "$L/runs" "$L/analysis"
    echo "report: $L/analysis/report.md"
fi
