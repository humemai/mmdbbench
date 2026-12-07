#!/usr/bin/env bash
# REMOVE WHEN: the arrow-vector-fix-ab study (README.md here) is finished.
# smoke.sh: the untimed wiring test that runs BEFORE the study (run it only through quiet_build: P1=1 HEAVY_CPUS=12-15 NEED_GB=4 JOB_MEM_GB=4 bash ../../tools/quiet_build.sh bash smoke.sh; NOT a timing claim, nothing here is timed or scored for speed).
# Steps: bash -n of every script, compile() and pyflakes of the Python files, glue_dur.py --selfcheck, score.py --selftest, estimate.py, prep.sh (pins and tree hashes of both arms, verify_fix_tree.sh: the count of python files compared), then run_ab.sh at smoke scale
# (rounds 0 and 1, both units, cores 14,15, NIGHT_DRY, a throwaway lock, 1,000 rows per call), then checks that every run printed CHECK ok, the arm identity lines (tree, backend, import path, fix function present on B only), that every figure has its WAL, WALSTAT and ROUTE lines,
# that the regime is in force in both units on ALL arms (WAL bytes written > 0 with the WAL on, 0 with it off), that B takes the matrix route in e2 and l3d (no per-row convert_python_to_java, at least one FloatVectors.Matrix, _float32_matrix taken),
# that no figure has two digests, and that score.py read the runs. The output folder is smoke-<stamp>/ (not committed).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
cd "$H"
. "$H/env.sh"
for f in env.sh prep.sh run_one.sh run_ab.sh smoke.sh verify_fix_tree.sh; do bash -n "$f"; done
echo "bash -n ok"
uv run --no-project python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' glue_dur.py score.py estimate.py
uv run --no-project --with pyflakes python -m pyflakes glue_dur.py score.py estimate.py
echo "pyflakes ok"
uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python -I glue_dur.py --selfcheck
uv run --no-project python -I score.py --selftest
uv run --no-project python -I estimate.py
bash prep.sh
OUTD=smoke-$(date +%Y%m%d%H%M%S)
log=$H/$OUTD.run.out
NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/fix-smoke.lock CPUS=14,15 GLUE_SCALE=smoke NROUNDS=1 MAXR=1 OUT=$OUTD SCORE_NOISE=none \
  bash "$H/run_ab.sh" > "$log" 2>&1 || true
cat "$log"
D=$H/$OUTD/ab
want=0
for e in $UNITS_GATING $UNITS_CONTROL $UNITS_CONFOUNDED $UNITS_INFO; do a=${e#*:}; want=$((want + ${#a} * 2)); done   # rounds 0 and 1 for every unit
got=$(ls "$D"/*.txt 2> /dev/null | wc -l)
[ "$got" = "$want" ] || { echo "smoke.sh: $got run files, expected $want (see $log)" >&2; exit 1; }
for f in "$D"/*.txt; do
  u=$(basename "$f" | cut -d. -f1)
  grep -a -q "^CHECK ok $u\$" "$f" || { echo "smoke.sh: no CHECK ok in $f (stderr: ${f%.txt}.err)" >&2; grep -a -E '^(ERR|CHECK)' "$f" >&2 || true; exit 1; }
  for s in g1_df e2_ar l3d_ar sc_ar; do
    r=${u#j_dur_}
    grep -a -q "^WAL j_${s}_$r regime=$r " "$f" || { echo "smoke.sh: no WAL line for j_${s}_$r in $f" >&2; exit 1; }
    grep -a -q "^WALSTAT j_${s}_$r measured bytes=[-0-9]* pages=[-0-9]* files=[0-9]* logfiles=[-0-9]* files0=[0-9]* b0=[0-9]* b1=[0-9]*\$" "$f" || { echo "smoke.sh: no WALSTAT measured line for j_${s}_$r in $f" >&2; exit 1; }
    grep -a -q "^ROUTE j_${s}_$r " "$f" || { echo "smoke.sh: no ROUTE line for j_${s}_$r in $f" >&2; exit 1; }
  done
done
echo "--- arm identity lines of round 0 (every arm of every unit): tree_ok, backend, df_ok (the dataframe module is imported from the arm's tree), f32 (the fix function exists in that tree)"
grep -a -H '^INFO arm ' "$D"/*.0.txt | sed "s|$D/||" | sed -E 's/ (python|numpy|scale|cgroup)=[^ ]*//g'
bad=0
for f in "$D"/*.txt; do
  arm=$(basename "$f" | cut -d. -f2); want_f32=absent; [ "$arm" = B ] && want_f32=present
  grep -a -q "^INFO arm .* backend=jvm tree_ok=True df_ok=True f32=$want_f32 " "$f" || { echo "smoke.sh: arm identity line of $f is not (jvm, tree_ok, df_ok, f32=$want_f32)" >&2; bad=1; }
done
[ "$bad" = 0 ] || { echo "smoke.sh: an arm identity check failed" >&2; exit 1; }
echo "--- WAL records of round 0 (every arm of every unit, e2 shape)"
grep -a -H -E '^(WAL|WALSTAT) j_e2_ar_' "$D"/*.0.txt | sed "s|$D/||"
echo "--- ROUTE records of round 0 (the untimed 500-row probe of each shape; B must take the matrix route in e2 and l3d)"
grep -a -H '^ROUTE ' "$D"/j_dur_on.*.0.txt | sed "s|$D/||"
echo "--- regime check (on: wal_obs=on and measured bytes > 0; off: wal_obs=off and measured bytes = 0), every run and shape, all arms"
bad=0
for f in "$D"/j_dur_on.*.txt "$D"/j_dur_off.*.txt; do
  r=$(basename "$f" | cut -d. -f1); r=${r#j_dur_}
  [ "$r" = on ] && wo=on || wo=off
  n=$(grep -a -c "^WAL .* wal_obs=$wo\$" "$f" || true)
  [ "$n" = 4 ] || { echo "smoke.sh: $f has $n of 4 WAL lines with wal_obs=$wo" >&2; bad=1; }
  while read -r b; do
    if [ "$r" = on ]; then [ "$b" -gt 0 ] || { echo "smoke.sh: $f measured WAL bytes $b with the WAL on" >&2; bad=1; }
    else [ "$b" = 0 ] || { echo "smoke.sh: $f measured WAL bytes $b with the WAL off" >&2; bad=1; }; fi
  done < <(grep -a '^WALSTAT .* measured ' "$f" | sed 's/.* bytes=\([-0-9]*\) .*/\1/')
done
[ "$bad" = 0 ] || { echo "smoke.sh: the regime is not in force in at least one run" >&2; exit 1; }
echo "--- route check (B: e2 and l3d convert=0, matrix>=1, f32_taken>=1; A and Z: f32_calls=na), every run"
bad=0
for f in "$D"/*.txt; do
  arm=$(basename "$f" | cut -d. -f2); r=$(basename "$f" | cut -d. -f1); r=${r#j_dur_}
  for s in e2_ar l3d_ar; do
    line=$(grep -a "^ROUTE j_${s}_$r " "$f")
    if [ "$arm" = B ]; then
      c=$(printf '%s' "$line" | sed -E 's/.* convert=([0-9]+) .*/\1/'); m=$(printf '%s' "$line" | sed -E 's/.* matrix=([0-9]+) .*/\1/'); t=$(printf '%s' "$line" | sed -E 's/.* f32_taken=([0-9]+).*/\1/')
      { [ "$c" = 0 ] && [ "$m" -ge 1 ] && [ "$t" -ge 1 ]; } 2> /dev/null || { echo "smoke.sh: B does not take the matrix route in $f ($line)" >&2; bad=1; }
    else
      printf '%s' "$line" | grep -q ' f32_calls=na f32_taken=na' || { echo "smoke.sh: arm $arm shows a fix function in $f ($line)" >&2; bad=1; }
    fi
  done
done
[ "$bad" = 0 ] || { echo "smoke.sh: the route of an arm is not what it must be" >&2; exit 1; }
echo "--- digests: one digest per figure over A, B and Z of a unit"
for u in j_dur_on j_dur_off; do
  dups=$(grep -a -h '^INFO digest ' "$D"/$u.*.txt | sort -u | awk '{print $3}' | sort | uniq -d)
  [ -z "$dups" ] || { echo "smoke.sh: $u has figures with more than one digest: $dups" >&2; exit 1; }
  echo "$u: $(grep -a -h '^INFO digest ' "$D"/$u.*.txt | sort -u | wc -l) distinct (figure, digest) pairs over 6 runs, no figure with two digests"
done
grep -q '^Kept runs: ' "$H/$OUTD/ab-score.md" || { echo "smoke.sh: score.py did not read the smoke runs" >&2; exit 1; }
grep -q '^WIN [0-9]*, NO-CHANGE [0-9]*, REGRESSION [0-9]*, GRAY [0-9]*, WEAK [0-9]*, INVALID 0, ' "$H/$OUTD/ab-score.md" || { echo "smoke.sh: the summary of ab-score.md counts an INVALID cell" >&2; grep '^WIN ' "$H/$OUTD/ab-score.md" >&2; exit 1; }
grep -a -q '^RESULT j_e2_ar_on__hwm_mib ' "$D/j_dur_on.A.0.txt" || { echo "smoke.sh: no peak RSS reading in j_dur_on" >&2; exit 1; }
printf 'smoke ok %s %s units %s\n' "$(date -Is)" "$OUTD" "$want" > "$H/SMOKE-OK.tmp"
echo "smoke.sh ok: $H/$OUTD (SMOKE-OK.tmp written: rename it to SMOKE-OK after reading this output)"
