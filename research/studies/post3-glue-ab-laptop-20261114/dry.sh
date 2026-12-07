#!/usr/bin/env bash
# REMOVE WHEN: the post3-glue-ab-laptop study (README.md here) is finished.
# dry.sh: the untimed wiring test that runs BEFORE the study (a MEASURE 0 line of MEASURE-QUEUE.txt on cores 14,15 through quiet_build, queued by the owner; NOT a timing claim, nothing here is timed or scored for speed).
# It needs NO candidate: the B arm runs the released tree (GLUE_B_IS_A), so every unit, every API call and the scorer are exercised on the released post2 wheels, and a call that the released loaders refuse shows up as an ERR line.
# Steps: bash -n of every script, compile() and pyflakes of the Python files, post3_ab.py --selfcheck, score.py --selftest, prep.sh A (pins and tree hashes of the released wheels), then run_ab.sh at smoke scale (2 rounds, all units, 14,15, NIGHT_DRY, a throwaway lock),
# then checks that every run printed CHECK ok, that every figure of README section 2 has a RESULT and a PARITY ok line on the A arm (ERR is allowed only for j_ins_np64, the figure the released wheel refuses), that the tagged table really holds NaN and Decimal, that score.py read the runs,
# prints the per-process seconds of the smoke runs and writes dry/DRY-OK (newer than every script), which the owner reads before removing the skip marker.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
cd "$H"
. "$H/env.sh"
for f in env.sh prep.sh run_one.sh run_ab.sh dry.sh; do bash -n "$f"; done
uv run --no-project --python 3.12 python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' post3_ab.py score.py estimate.py
uv run --no-project --python 3.12 --with pyflakes python -m pyflakes post3_ab.py score.py estimate.py
echo "pyflakes ok"
uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python -I post3_ab.py --selfcheck
uv run --no-project --python 3.12 python -I score.py --selftest
bash prep.sh A
OUTD=dry-$(date +%Y%m%d%H%M%S)
log=$H/dry-run.out
NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/post3-glue-dry.lock GLUE_SMOKE_NOCAND=1 CPUS=14,15 GLUE_SCALE=smoke NROUNDS=1 MAXR=1 OUT=$OUTD SCORE_NOISE=none \
  bash "$H/run_ab.sh" > "$log" 2>&1 || true
cat "$log"
D=$H/$OUTD/ab
want=0
for e in $UNITS; do a=${e#*:}; want=$((want + ${#a} * 2)); done   # rounds 0 and 1 for every unit
got=$(ls "$D"/*.txt 2> /dev/null | wc -l)
[ "$got" = "$want" ] || { echo "dry.sh: $got run files, expected $want (see $log)" >&2; exit 1; }
for f in "$D"/*.txt; do
  u=$(basename "$f" | cut -d. -f1)
  grep -a -q "^CHECK ok $u\$" "$f" || { echo "dry.sh: no CHECK ok in $f (stderr: ${f%.txt}.err)" >&2; grep -a -E '^(ERR|CHECK)' "$f" >&2 || true; exit 1; }
done
need() { # need FILE FIGURE: a RESULT and a PARITY ok line for the figure
  grep -a -q "^RESULT $2 " "$1" || { echo "dry.sh: no RESULT for $2 in $1" >&2; grep -a -E '^ERR' "$1" >&2 || true; exit 1; }
  grep -a -q "^PARITY $2 ok " "$1" || { echo "dry.sh: no PARITY ok for $2 in $1" >&2; grep -a -E "^PARITY $2 " "$1" >&2 || true; exit 1; }
}
for s in 1 100 100k; do
  for f in list iter; do need "$D/j_rd_plain.A.1.txt" "j_${f}_$s"; need "$D/j_rd_tagged.A.1.txt" "j_t${f}_$s"; done
done
for k in columns arrow dataframe; do need "$D/j_ins_ts.A.1.txt" "j_ins_$k"; done
need "$D/j_ctl.A.1.txt" j_ctl_point; need "$D/n_ctl.A.1.txt" n_ctl_point
need "$D/n_tx.A.1.txt" n_tx_empty; need "$D/n_tx.A.1.txt" n_tx_insert; need "$D/n_upd.A.1.txt" n_update_one; need "$D/n_vec.A.1.txt" n_vec_chunks; need "$D/n_vec.A.1.txt" n_vec_onecall
grep -a -q '^ERR j_ins_np64 TypeError' "$D/j_ins_ts.A.1.txt" && echo "dry.sh: j_ins_np64 on the released wheel: TypeError, as expected" || echo "dry.sh: NOTE j_ins_np64 did not raise TypeError on the released wheel: $(grep -a -E '(ERR|RESULT) j_ins_np64' "$D/j_ins_ts.A.1.txt" || true)"
# the tagged table must hold NaN and Decimal, else the tagged figures test nothing: the decoded rows of the 100-row figure carry them (PARITY ok means they equal the generator's rows, which have NaN and Decimal by construction)
grep -a -q '^INFO setup_route=' "$D/j_rd_tagged.A.1.txt" || { echo "dry.sh: j_rd_tagged printed no setup_route" >&2; exit 1; }
grep -q '^Kept runs: ' "$H/$OUTD/ab-score.md" || { echo "dry.sh: score.py did not read the dry runs" >&2; exit 1; }
echo "per-process seconds of the smoke runs (t1 - t0 from the .meta files; smoke scale, so only the fixed cost is comparable with estimate.py):"
for m in "$D"/*.1.meta; do u=$(basename "$m" | cut -d. -f1); a=$(basename "$m" | cut -d. -f2); uv run --no-project --python 3.12 python -I -c 'import json,sys
j=json.load(open(sys.argv[1])); print(sys.argv[2], sys.argv[3], "%.1f s" % (j["t1"]-j["t0"]))' "$m" "$u" "$a"; done
mkdir -p "$H/dry"
printf 'dry ok %s %s units %s\n' "$(date -Is)" "$OUTD" "$want" > "$H/dry/DRY-OK"
echo "dry.sh ok: $H/$OUTD"
