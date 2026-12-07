#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# dry.sh: the untimed wiring test that runs BEFORE the study (a MEASURE 0 line of MEASURE-QUEUE.txt on cores 14,15 through quiet_build; NOT a timing claim, nothing here is timed or scored for speed).
# Steps: bash -n of every script, compile() and pyflakes of the Python files, bisect_ab.py --selfcheck, score.py --selftest, prep.sh all (sha256 of the four wheels, tree pins, the engine identity guard of A against B, C and D),
# then run_ab.sh at smoke scale (2 rounds, both units, all five arms, cores 14,15, NIGHT_DRY, a throwaway lock, SCORE_NOISE=none), then checks that every run printed CHECK ok, that every figure of README section 2 has a RESULT and a PARITY ok line on the A arm
# (a PARITY differ on A is a harness error and stops the script; on B, C or D it is a finding and is only printed), that every run printed the engine's own txWalFlush text, prints the per-process seconds, and writes dry/DRY-OK.
# Amendment 2026-11-14: DRY_UNITS (default n_crudcell; 'n_crud n_crud1k n_crudcell' = all three) selects the units of the smoke runs; for n_crudcell the script also runs ONE full-scale untimed process on arm A (DRY_FULL_CELL=0 skips it) and prints its seconds, and a default run writes dry/DRY-OK-ab2 instead of dry/DRY-OK.
# On success the MEASURE line that runs this script removes skip/native-update-bisect-20261114@ab, which releases the timed line of queue.txt.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
cd "$H"
. "$H/env.sh"
DRY_UNITS=${DRY_UNITS:-n_crudcell}
DRYU=; for u in $DRY_UNITS; do case $u in n_crud|n_crud1k|n_crudcell) DRYU="$DRYU $u:ABCDZ";; *) echo "dry.sh: unknown unit $u in DRY_UNITS" >&2; exit 2;; esac; done; DRYU=${DRYU# }
has() { case " $DRY_UNITS " in *" $1 "*) return 0;; *) return 1;; esac; }
for f in env.sh fetch.sh prep.sh run_one.sh run_ab.sh dry.sh prs_between.sh; do bash -n "$f"; done
uv run --no-project --python 3.12 python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' bisect_ab.py score.py estimate.py
uv run --no-project --python 3.12 --with pyflakes python -m pyflakes bisect_ab.py score.py estimate.py
echo "pyflakes ok"
uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python -I bisect_ab.py --selfcheck
uv run --no-project --python 3.12 python -I score.py --selftest
bash prep.sh all
OUTD=dry-$(date +%Y%m%d%H%M%S)
log=$H/dry-run.out
NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/native-update-bisect-dry.lock CPUS=14,15 NUB_SCALE=smoke NROUNDS=1 MAXR=1 OUT=$OUTD STUDY_UNITS="$DRYU" SCORE_NOISE=none \
  bash "$H/run_ab.sh" > "$log" 2>&1 || true
cat "$log"
D=$H/$OUTD/ab
want=0
for e in $DRYU; do a=${e#*:}; want=$((want + ${#a} * 2)); done   # rounds 0 and 1 for every unit
got=$(ls "$D"/*.txt 2> /dev/null | wc -l)
[ "$got" = "$want" ] || { echo "dry.sh: $got run files, expected $want (see $log)" >&2; exit 1; }
for f in "$D"/*.txt; do
  u=$(basename "$f" | cut -d. -f1)
  grep -a -q "^CHECK ok $u\$" "$f" || { echo "dry.sh: no CHECK ok in $f (stderr: ${f%.txt}.err)" >&2; grep -a -E '^(ERR|CHECK)' "$f" >&2 || true; exit 1; }
  grep -a -q '^INFO engine_settings ' "$f" || { echo "dry.sh: no engine_settings line in $f" >&2; exit 1; }
done
need() { # need FILE FIGURE: a RESULT and a PARITY ok line for the figure
  grep -a -q "^RESULT $2 " "$1" || { echo "dry.sh: no RESULT for $2 in $1" >&2; grep -a -E '^ERR' "$1" >&2 || true; exit 1; }
  grep -a -q "^PARITY $2 ok " "$1" || { echo "dry.sh: no PARITY ok for $2 in $1" >&2; grep -a -E "^PARITY $2 " "$1" >&2 || true; exit 1; }
}
has n_crud && for op in insert read update delete update_notx; do need "$D/n_crud.A.1.txt" "n_cmd_$op"; done
! has n_crud || grep -a -q "^PARITY n_cmd_state ok " "$D/n_crud.A.1.txt" || { echo "dry.sh: no PARITY ok for n_cmd_state in $D/n_crud.A.1.txt (a parity-only figure: it has no RESULT line)" >&2; grep -a -E "^PARITY n_cmd_state " "$D/n_crud.A.1.txt" >&2 || true; exit 1; }
has n_crud1k && for op in insert read update delete; do need "$D/n_crud1k.A.1.txt" "n_cmd_${op}_1k"; done
DIGEST_FIGS=
has n_crud && DIGEST_FIGS="$DIGEST_FIGS n_cmd_insert n_cmd_read n_cmd_update n_cmd_delete n_cmd_update_notx"
has n_crud1k && DIGEST_FIGS="$DIGEST_FIGS n_cmd_insert_1k n_cmd_update_1k"
if has n_crudcell; then
  F=$D/n_crudcell.A.1.txt
  for fig in n_cmd_insert_cell n_cmd_read_cell n_cmd_update_cell n_cmd_delete_cell; do need "$F" "$fig"; done
  for fig in n_cmd_neworder_cell n_cmd_payment_cell n_cell_build_s; do grep -a -q "^RESULT $fig " "$F" || { echo "dry.sh: no RESULT for $fig in $F" >&2; grep -a -E '^ERR' "$F" >&2 || true; exit 1; }; done
  for fig in n_cell_load warmup_state n_cell_orders_new n_cell_stock n_cell_orders_paid n_cell_payments; do grep -a -q "^PARITY $fig ok " "$F" || { echo "dry.sh: no PARITY ok for $fig in $F" >&2; grep -a -E "^PARITY $fig " "$F" >&2 || true; exit 1; }; done
  DIGEST_FIGS="$DIGEST_FIGS n_cmd_insert_cell n_cmd_update_cell n_cell_load n_cell_orders_new n_cell_stock n_cell_orders_paid n_cell_payments"
  echo "the cell unit's load as each arm's executor reported it (arm: INFO cell_load):"
  for f in "$D"/n_crudcell.*.1.txt; do echo "  $(basename "$f" .txt | cut -d. -f2): $(grep -a -h '^INFO cell_load ' "$f" | cut -c1-200)"; done
fi
echo "table digests per arm and figure after round 1 (must be one value per figure; a second value is a finding about that wheel):"
for fig in $DIGEST_FIGS; do
  vals=$(for f in "$D"/*.1.txt; do { grep -a -h "^INFO digest $fig " "$f" || true; } | cut -d' ' -f4 | sed "s|^|$(basename "$f" .txt | cut -d. -f2) |"; done | sort | tr '\n' ' ')
  echo "  $fig: $vals"
done
echo "engine settings as the engine reported them (arm: text):"
for f in "$D"/${DRY_UNITS%% *}.*.1.txt; do echo "  $(basename "$f" .txt | cut -d. -f2): $(grep -a -h '^INFO engine_settings ' "$f" | cut -c1-160)"; done
grep -q '^Kept runs: ' "$H/$OUTD/ab-score.md" || { echo "dry.sh: score.py did not read the dry runs" >&2; exit 1; }
echo "per-process seconds of the smoke runs (t1 - t0 from the .meta files; smoke scale, so only the fixed cost is comparable with estimate.py):"
for m in "$D"/*.1.meta; do u=$(basename "$m" | cut -d. -f1); a=$(basename "$m" | cut -d. -f2); uv run --no-project --python 3.12 python -I -c 'import json,sys
j=json.load(open(sys.argv[1])); print(sys.argv[2], sys.argv[3], "%.1f s" % (j["t1"]-j["t0"]))' "$m" "$u" "$a"; done
if has n_crudcell && [ "${DRY_FULL_CELL:-1}" = 1 ]; then
  echo "one FULL-scale untimed process of n_crudcell on arm A (cores 14,15, the cell's 8g isolate heap; the README wants it near 15 s):"
  FW=$H/$OUTD/cell-full-A.txt
  t0=$(date +%s.%N)
  CPUS=14,15 NUB_SCALE=full bash "$H/run_one.sh" n_crudcell A > "$FW" 2> "${FW%.txt}.err" || true
  t1=$(date +%s.%N)
  grep -a -q '^CHECK ok n_crudcell$' "$FW" || { echo "dry.sh: the full-scale n_crudcell process printed no CHECK ok (see $FW and ${FW%.txt}.err)" >&2; grep -a -E '^(ERR|CHECK)' "$FW" >&2 || true; exit 1; }
  awk -v a="$t0" -v b="$t1" 'BEGIN { printf "  process seconds (incl. uv start): %.1f s\n", b - a }'
  grep -a -E '^(RESULT n_cell_build_s|RESULT n_cmd_[a-z]+_cell |INFO cell_load|INFO engine_settings|PARITY)' "$FW" | cut -c1-200 | sed 's/^/  /'
fi
mkdir -p "$H/dry"
OKF=DRY-OK; [ "$DRY_UNITS" = n_crudcell ] && OKF=DRY-OK-ab2
printf 'dry ok %s %s runs %s units %s\n' "$(date -Is)" "$OUTD" "$want" "$DRY_UNITS" > "$H/dry/$OKF"
echo "dry.sh ok: $H/$OUTD"
