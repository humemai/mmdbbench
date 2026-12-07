#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
# dry.sh: the untimed wiring test that runs BEFORE the study (a MEASURE 0 line on cores 14,15 through quiet_build, queued by the owner; NOT a timing claim). It needs NO candidate: the B arm runs the released post3 tree (GLUE_B_IS_A), so every unit, every API call, every
# probe and the scorer are exercised on the released wheels, and a call that the post3 wheels refuse shows up as an ERR line here, not at night.
# ONE PASS FINDS EVERYTHING (amendment 2026-11-14, the first dry run stopped at the 7th unit): no step stops the script (every static step and the check only record a PROBLEM), run_ab.sh in dry mode never stops after three runs without CHECK ok and runs ALL units, and
# the final check prints ALL problems at once. Steps: bash -n of every script, compile() and pyflakes, post4_ab.py --selfcheck, score.py --selftest, the figure table checks (figures.tsv equals `post4_ab.py --list-figures`; README.md holds the table printed by `--table` verbatim),
# estimate.py, prep.sh A, then run_ab.sh at smoke scale (2 rounds, all units, 14,15, NIGHT_DRY, a throwaway lock) INCLUDING the probe step, then the check, per figure: a RESULT in every arm and round (A, B, Z, rounds 0 and 1) and a PARITY ok; the INFO digest equal in every run of the
# released tree (a digest that differs between runs would be INVALID at night); a PATHCHECK ok with a measured window on the A probe and the B probe; per unit: CHECK ok in every run and probe; every stderr file free of tracebacks, exceptions, errors and warnings (the known benign engine and
# JVM lines are listed in the check); INFO durability = txWalFlush 0; the score.py summary without PARITY-FAIL, PATH-FAIL, INVALID, ERR or MISSING.
# Env: DRY_UNITS="u1 u2" (default all units): run only those units (a targeted re-dry costs seconds; static steps are then skipped unless DRY_STATIC=1; the result is dry/DRY-PARTIAL, never DRY-OK); DRY_ALLOW="fig1 fig2" lists figures the owner accepted as not runnable on the
# released wheels (each is printed). Writes dry/DRY-OK (newer than every script) only for a full pass without a problem.
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
cd "$H"
. "$H/env.sh"
RC=0
note() { echo "dry.sh PROBLEM: $*" >&2; RC=1; }
DRY_UNITS=${DRY_UNITS:-}
DRY_STATIC=${DRY_STATIC:-$([ -n "$DRY_UNITS" ] && echo 0 || echo 1)}
for u in $DRY_UNITS; do cut -f2 figures.tsv | grep -q -x "$u" || { echo "dry.sh: unknown unit $u in DRY_UNITS" >&2; exit 2; }; done
if [ "$DRY_STATIC" = 1 ]; then
  for f in env.sh prep.sh run_one.sh run_ab.sh dry.sh get_candidate.sh get_published.sh; do bash -n "$f" || note "bash -n $f failed"; done
  uv run --no-project --python 3.12 python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' post4_ab.py score.py estimate.py || note "compile failed"
  uv run --no-project --python 3.12 --with pyflakes python -m pyflakes post4_ab.py score.py estimate.py && echo "pyflakes ok" || note "pyflakes failed"
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python -I post4_ab.py --selfcheck || note "post4_ab.py --selfcheck failed"
  uv run --no-project --python 3.12 python -I score.py --selftest || note "score.py --selftest failed"
  uv run --no-project --python 3.12 python -I post4_ab.py --list-figures | diff -q - figures.tsv > /dev/null || note "figures.tsv differs from post4_ab.py --list-figures"
  uv run --no-project --python 3.12 python -I -c 'import subprocess, sys
t = subprocess.run([sys.executable, "-I", "post4_ab.py", "--table"], capture_output=True, text=True, check=True).stdout.strip()
r = open("README.md").read()
assert t in r, "README.md does not hold the figure table of post4_ab.py --table verbatim (regenerate it: README section 2)"
rows = [l for l in t.splitlines()[2:]]
assert len(rows) == len(open("figures.tsv").read().splitlines()) and all(l.split("|")[5].strip() for l in rows), "a figure row without a code path"
print("figure table ok:", len(rows), "rows")' || note "figure table check failed"
  uv run --no-project --python 3.12 python -I estimate.py > /dev/null || note "estimate.py failed"
fi
bash prep.sh A || { note "prep.sh A failed: nothing can run"; exit 1; }
[ -n "$DRY_UNITS" ] || rm -f "$H/dry/DRY-OK"
OUTD=dry-$(date +%Y%m%d%H%M%S)
log=$H/dry-run.out
GLUE_UNITS="$DRY_UNITS" NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/post4-glue-dry.lock GLUE_SMOKE_NOCAND=1 CPUS=14,15 GLUE_SCALE=smoke NROUNDS=1 MAXR=1 OUT=$OUTD SCORE_NOISE=none \
  bash "$H/run_ab.sh" > "$log" 2>&1
echo "run_ab.sh exit code $? (0 = every round ran; the check below decides)"
tail -n 25 "$log"
D=$H/$OUTD
uv run --no-project --python 3.12 python -I - "$D" "$DRY_UNITS" "${DRY_ALLOW:-}" <<'PY'
import glob, os, re, sys
D, only, allow = sys.argv[1], set(sys.argv[2].split()), set(sys.argv[3].split())
figs = [l.split("\t")[:2] for l in open("figures.tsv").read().splitlines()]
if only:
    figs = [x for x in figs if x[1] in only]
units = sorted({u for _f, u in figs})
bad = []


def rd(p):
    return open(p, errors="replace").read() if os.path.exists(p) else ""


ROUNDS = (0, 1)
for u in units:   # every run exists and printed CHECK ok; both probes too
    miss = [f"{a}{k}" for a in "ABZ" for k in ROUNDS if not re.search(r"^CHECK ok " + re.escape(u) + r"$", rd(f"{D}/ab/{u}.{a}.{k}.txt"), re.M)]
    if miss:
        bad.append(f"unit {u}: no CHECK ok in run(s) {' '.join(miss)} (first ERR lines: {'; '.join(re.findall(r'^ERR (.*)$', rd(f'{D}/ab/{u}.A.1.txt') + rd(f'{D}/probe/{u}.A.txt'), re.M)[:2])[:200]})")
    for a in "AB":
        if not re.search(r"^CHECK ok " + re.escape(u) + r"$", rd(f"{D}/probe/{u}.{a}.txt"), re.M):
            bad.append(f"unit {u}: no CHECK ok in the {a} probe")
ok_figs = 0
for f, u in figs:
    if f in allow:
        print("ALLOWED (owner):", f)
        continue
    nbad = len(bad)
    runs = {f"{a}{k}": rd(f"{D}/ab/{u}.{a}.{k}.txt") for a in "ABZ" for k in ROUNDS}
    probes = {f"probe{a}": rd(f"{D}/probe/{u}.{a}.txt") for a in "AB"}
    nores = [n for n, t in runs.items() if not re.search(r"^RESULT " + re.escape(f) + r" ", t, re.M)]
    if nores:
        errs = {m for t in list(runs.values()) + list(probes.values()) for m in re.findall(r"^ERR " + re.escape(f) + r" (.*)$", t, re.M)}
        bad.append(f"{f}: no RESULT in {' '.join(nores)} ({'; '.join(sorted(errs))[:200] or 'no ERR line for it'})")
    for n, t in {**runs, **probes}.items():
        if re.search(r"^RESULT " + re.escape(f) + r" ", t, re.M):
            if not re.search(r"^PARITY " + re.escape(f) + r" ok ", t, re.M):
                bad.append(f"{f}: PARITY not ok in {n}: " + ((re.findall(r"^PARITY " + re.escape(f) + r" differ \S+ (.*)$", t, re.M) or ["no PARITY line"])[0][:150]))
    dig = lambda ts: {m for t in ts for m in re.findall(r"^INFO digest " + re.escape(f) + r" (\S+)$", t, re.M)}   # noqa: E731
    dn, dp = dig(runs.values()), dig(probes.values())
    if len(dn) > 1:
        bad.append(f"{f}: the parity digest differs between runs of the released tree in normal mode ({len(dn)} values): INVALID at night")
    elif len(dp) > 1:
        bad.append(f"{f}: the parity digest differs between the two probes ({len(dp)} values)")
    elif dn and dp and dn != dp:
        bad.append(f"{f}: the parity digest differs between normal mode and probe mode: the probe changes the data (its scratch type shifts bucket ids), so a digest must not hold RID text")
    for n, t in probes.items():
        m = re.search(r"^PATHCHECK " + re.escape(f) + r" (ok|FAIL) (\S+)", t, re.M)
        if not m:
            bad.append(f"{f}: no PATHCHECK in {n}")
        elif m.group(1) != "ok":
            bad.append(f"{f}: PATHCHECK FAIL in {n}: {m.group(2)[:200]}")
        elif not re.search(r"^PATH " + re.escape(f) + r' \{.*"ops": [1-9]', t, re.M):
            bad.append(f"{f}: the {n} measured no window")
    ok_figs += len(bad) == nbad
BENIGN = re.compile(r"incubator modules|JVector cannot correctly calculate|RamUsageEstimator")   # engine and JVM lines that are not problems
BADERR = re.compile(r"Traceback|Exception|Error|SEVERE|FATAL|hs_err|core dumped|Segmentation|WARN|^warning|^error", re.I)
for p in sorted(glob.glob(f"{D}/ab/*.err") + glob.glob(f"{D}/probe/*.err")):
    if only and os.path.basename(p).split(".")[0] not in only:
        continue
    hits = []
    for line in rd(p).splitlines():
        if not line.strip() or BENIGN.search(line):
            continue
        if " INFO " in line and not re.search(r"Traceback|Exception|Error", line):
            continue
        if BADERR.search(line):
            hits.append(line.strip()[:200])
    if hits:
        bad.append(f"stderr of {os.path.relpath(p, D)}: {len(hits)} line(s) such as: {hits[0]}")
dur = 0
for u in units:
    m = re.search(r"^INFO durability (.*)$", rd(f"{D}/ab/{u}.A.1.txt"), re.M)
    if not m or not m.group(1).startswith("txWalFlush=0 "):
        bad.append(f"unit {u}: INFO durability is not txWalFlush=0: {m.group(1)[:120] if m else 'no line'}")
    elif "overridden=False" in m.group(1):
        dur += 1
if dur:
    print(f"NOTE: the engine reports txWalFlush=0 as not overridden in {dur} unit(s): the value is the default, the explicit flag is not proven in force by this read-back")
sc = rd(f"{D}/ab-score.md")
m = re.search(r"^IMPROVED \d+, .*\.$", sc, re.M)
if not m:
    bad.append("score.py did not read the dry runs (no summary in ab-score.md)")
else:
    for k, v in re.findall(r"([A-Z][A-Z-]+) (\d+)", m.group(0)):
        if k in ("PARITY-FAIL", "PATH-FAIL", "INVALID", "ERR", "MISSING") and int(v):
            bad.append(f"score.py summary: {k} {v}")
print(f"{len(units)} unit(s), {len(figs)} figure(s), {ok_figs} figure(s) without a problem")
print("\n".join([f"PROBLEMS ({len(bad)}):"] + ["  " + b for b in bad]) if bad else "no problem")
sys.exit(1 if bad else 0)
PY
[ $? = 0 ] || RC=1
echo "per-process seconds of the smoke runs (t1 - t0 from the .meta files; smoke scale, so only the fixed cost is comparable with estimate.py):"
for m in "$D"/ab/*.1.meta; do [ -e "$m" ] || continue; u=$(basename "$m" | cut -d. -f1); a=$(basename "$m" | cut -d. -f2); uv run --no-project --python 3.12 python -I -c 'import json,sys
j=json.load(open(sys.argv[1])); print(sys.argv[2], sys.argv[3], "%.1f s" % (j["t1"]-j["t0"]))' "$m" "$u" "$a"; done
grep -a -h '^INFO durability' "$D"/ab/n_g_l1.A.1.txt "$D"/ab/j_g_l1.A.1.txt 2> /dev/null || true
mkdir -p "$H/dry"
if [ "$RC" = 0 ]; then
  if [ -z "$DRY_UNITS" ]; then printf 'dry ok %s %s units %s\n' "$(date -Is)" "$OUTD" "$(cut -f2 figures.tsv | sort -u | wc -l)" > "$H/dry/DRY-OK"; echo "dry.sh ok: $H/$OUTD (dry/DRY-OK written)"
  else printf 'dry partial ok %s %s units %s\n' "$(date -Is)" "$OUTD" "$DRY_UNITS" > "$H/dry/DRY-PARTIAL"; echo "dry.sh partial ok ($DRY_UNITS): $H/$OUTD (dry/DRY-PARTIAL written, not DRY-OK)"; fi
else
  echo "dry.sh FAILED: see the PROBLEM lines above and in $log; outputs in $H/$OUTD"
fi
exit "$RC"
