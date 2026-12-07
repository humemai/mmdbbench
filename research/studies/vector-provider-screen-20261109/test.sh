#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into DECISIONS #300.
# test.sh: the wiring check that runs BEFORE the study (queue line vector-provider-screen-test; the run line waits for its .done marker). No heavy run: static checks, profile.py --selfcheck (the data generator and the exact answer
# on pure functions), the score.py selftest on synthetic cells, then run.sh in smoke mode (n 2,000 at 96 and 768 dimensions, 5 arms, 1 repetition: 10 fresh processes plus the exact answers, cores 8-11) and checks that every
# non-panama cell produced a valid result with the provider class its arm stands for, that the recall is sane, and that score.py reads the smoke output without a void, failed or wrong-provider cell. N-panama may be OK, CENSORED
# (its smoke limit is 300 s) or UNAVAILABLE: any of the three is a result, not a wiring fault.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
bash -n run.sh
bash -n test.sh
uv run --no-project python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' profile.py score.py
uv run --no-project --with pyflakes python -m pyflakes profile.py score.py
echo "pyflakes ok"
uv run --no-project --offline --python 3.12 --with numpy==2.5.4 python -I profile.py --selfcheck
uv run --no-project python -I score.py --selftest
log=$HERE/smoke-run.out
VPS_SMOKE=1 bash "$HERE/run.sh" > "$log" 2>&1 || { cat "$log"; echo "test.sh: the smoke run failed" >&2; exit 1; }
cat "$log"
out=$(sed -n 's/^run.sh: done .*, [0-9]* cells; table and verdict in \(.*\)\/score\.txt$/\1/p' "$log" | tail -1)
[ -n "$out" ] && [ -d "$out/cells" ] || { echo "test.sh: cannot find the smoke output directory in $log" >&2; exit 1; }
grep -q ', 10 cells;' "$log" || { echo "test.sh: expected 10 smoke cells" >&2; exit 1; }
line=$(grep -E '^cells ok [0-9]+, void 0, failed 0, censored [0-9]+, unavailable [0-9]+, wrong provider 0$' "$out/score.txt" || true)
[ -n "$line" ] || { echo "test.sh: score.py reports a void, failed or wrong-provider cell:" >&2; head -20 "$out/score.txt" >&2; exit 1; }
nok=$(printf '%s\n' "$line" | sed -n 's/^cells ok \([0-9]*\),.*/\1/p')
[ "$nok" -ge 8 ] || { echo "test.sh: only $nok valid cells, the 8 cells of the four arms other than N-panama must be valid" >&2; exit 1; }
for arm in N-dflt N-scalar J-dflt J-scalar; do
  for dim in 96 768; do
    f=$out/cells/$arm-d$dim-r1.json
    [ -s "$f" ] || { echo "test.sh: $f is missing" >&2; exit 1; }
    grep -q '"status": "OK"' "$f" || { echo "test.sh: $f is not OK" >&2; exit 1; }
    case "$arm" in
      N-dflt) pat=NativeVectorizationProvider;;
      N-scalar|J-scalar) pat=DefaultVectorizationProvider;;
      J-dflt) pat=PanamaVectorizationProvider;;
    esac
    grep -q "\"provider_class\": \"[A-Za-z0-9_.]*$pat\"" "$f" || { echo "test.sh: $f does not report $pat" >&2; exit 1; }
  done
done
grep -q 'jvector.vectorization_provider=default' "$out/cells/J-scalar-d96-r1.json" || { echo "test.sh: the J-scalar record does not carry the property in env_jvm_args" >&2; exit 1; }
uv run --no-project python -I -c 'import glob, json, sys
for p in glob.glob(sys.argv[1] + "/cells/*.json"):
    c = json.load(open(p))
    if c["status"] == "OK":
        assert c["recall"] >= 0.5, (p, c["recall"])
        assert c["cpus"] == 4 and c["runtime_cpus"] == 4, p
print("recall and cpus ok")' "$out"
echo "test.sh ok: $out"
