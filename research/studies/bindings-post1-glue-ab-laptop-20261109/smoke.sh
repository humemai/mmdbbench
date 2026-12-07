#!/usr/bin/env bash
# REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished.
# smoke.sh: the untimed wiring test that runs BEFORE the study (a MEASURE 0 line of MEASURE-QUEUE.txt on cores 14,15 through quiet_build; NOT a timing claim, nothing here is timed or scored for speed).
# It needs NO candidate: the B arm runs the released tree (GLUE_B_IS_A), so every unit, every API call and the scorer are exercised on the released wheels, and a call that the released loaders refuse shows up as an ERR line.
# Steps: bash -n of every script, compile() and pyflakes of the Python files, glue_ab.py --selfcheck, score.py --selftest, prep.sh A (pins and tree hashes of the released wheels), then run_ab.sh at smoke scale (2 rounds, all units, 14,15, NIGHT_DRY, a throwaway lock),
# then checks that every run printed CHECK ok, that the WAL lines and digests are there, that score.py read the runs, and writes dry/SMOKE-OK (newer than every script) which release.sh requires.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
cd "$H"
. "$H/env.sh"
for f in env.sh prep.sh run_one.sh run_ab.sh release.sh smoke.sh; do bash -n "$f"; done
uv run --no-project python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' glue_ab.py score.py estimate.py
uv run --no-project --with pyflakes python -m pyflakes glue_ab.py score.py estimate.py
echo "pyflakes ok"
uv run --no-project --offline --python 3.12 --with "numpy==$NP" python -I glue_ab.py --selfcheck
uv run --no-project python -I score.py --selftest
bash prep.sh A
OUTD=smoke-$(date +%Y%m%d%H%M%S)
log=$H/smoke-run.out
NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/glue-smoke.lock GLUE_SMOKE_NOCAND=1 CPUS=14,15 GLUE_SCALE=smoke NROUNDS=1 MAXR=1 INFO_ROUNDS=1 OUT=$OUTD SCORE_NOISE=none \
  bash "$H/run_ab.sh" > "$log" 2>&1 || { rc=$?; [ "$rc" = 0 ] || true; }
cat "$log"
D=$H/$OUTD/ab
want=0
for e in $UNITS_GATING $UNITS_CONTROL $UNITS_CONFOUNDED $UNITS_INFO; do a=${e#*:}; want=$((want + ${#a} * 2)); done   # rounds 0 and 1 for every unit
got=$(ls "$D"/*.txt 2> /dev/null | wc -l)
[ "$got" = "$want" ] || { echo "smoke.sh: $got run files, expected $want (see $log)" >&2; exit 1; }
for f in "$D"/*.txt; do
  u=$(basename "$f" | cut -d. -f1)
  grep -a -q "^CHECK ok $u\$" "$f" || { echo "smoke.sh: no CHECK ok in $f (stderr: ${f%.txt}.err)" >&2; grep -a -E '^(ERR|CHECK)' "$f" >&2 || true; exit 1; }
done
grep -a -q '^WAL n_g1_df route=' "$D/n_vtx_df.A.0.txt" || { echo "smoke.sh: no WAL line for n_g1_df" >&2; exit 1; }
grep -a -q '^INFO digest n_li_date ' "$D/n_li_date.A.0.txt" || { echo "smoke.sh: no digest for n_li_date" >&2; exit 1; }
grep -a -q '^RESULT n_create_batched ' "$D/n_rowops.A.0.txt" || { echo "smoke.sh: no n_create_batched result" >&2; exit 1; }
grep -a -q '^RESULT j_to_arrow_1M ' "$D/j_read.A.0.txt" || { echo "smoke.sh: no j_to_arrow_1M result" >&2; exit 1; }
grep -a -q '^RESULT n_li_par__hwm_mib ' "$D/n_li_par.A.0.txt" || { echo "smoke.sh: no peak RSS reading in n_li_par" >&2; exit 1; }
grep -q '^Kept runs: ' "$H/$OUTD/ab-score.md" || { echo "smoke.sh: score.py did not read the smoke runs" >&2; exit 1; }
mkdir -p "$H/dry"
printf 'smoke ok %s %s units %s\n' "$(date -Is)" "$OUTD" "$want" > "$H/dry/SMOKE-OK"
echo "smoke.sh ok: $H/$OUTD"
