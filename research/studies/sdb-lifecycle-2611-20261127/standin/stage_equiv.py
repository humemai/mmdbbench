#!/usr/bin/env python3
"""stage_equiv.py STAGES_DIR CELLS_LOG TIMEOUTS: did the claims run exactly what the generator's stage runs?

STAGES_DIR holds the three scripts `make_2611_stages.py --profile final-small --engines surrealdb --lanes lifecycle --sizes small` wrote from the kit's
tree (one per pass). CELLS_LOG is the stand-in's list of the cells the three round claims ran (STANDIN_CELLS). TIMEOUTS are the cells the stand-in
ended at their cap. For each pass the script's run_cell calls, less the cells its CENSORED_AT seeds skip and, from pass 2, less the cells that ended at
their cap in pass 1 (its rep gate), must be the cells that ran, with the same cap, iterations, and warm-up, in the same order. Exit 0 equal, 1 not."""
import re
import sys
from pathlib import Path

stages, log, timeouts = Path(sys.argv[1]), Path(sys.argv[2]), set(filter(None, sys.argv[3].split(",")))
RUN = re.compile(r'^\s*run_cell "lifecycle/(\w+)/\$BE/(\w+)" (\w+) (\d+) "\$BE" (\w+) "([^"]*)"\s*$')
SEED = re.compile(r'^CENSORED_AT\["surrealdb_lifecycle\|(\w+)\|"\]="(\w+)"')
ran = {}
for line in log.read_text(encoding="utf-8").splitlines():
    rep, cell, cap, iters, warmup, cls, cpuset = line.split("\t")
    ran.setdefault(int(rep), []).append((cell, int(cap), int(iters), int(warmup), cls, cpuset))
scripts = sorted(stages.glob("*.sh"))
assert len(scripts) == 3, scripts
bad = []
for script in scripts:
    text = script.read_text(encoding="utf-8")
    rep = int(re.search(r"^PASS=(\d+) ", text, re.M).group(1))
    assert re.search(r'^BACKENDS="surrealdb_lifecycle"$', text, re.M), script
    env = dict(x.split("=", 1) for x in re.search(r"^export (BENCH_LC_.*)$", text, re.M).group(1).split())
    seeds, want, calls, skipped = {}, [], 0, []
    for line in text.splitlines():
        s = SEED.match(line)
        if s:
            seeds[s.group(1)] = s.group(2)
        m = RUN.match(line)
        if not m:
            continue
        calls += 1
        scale, wl, scale2, cap, wl2, extra = m.groups()
        assert (scale, wl) == (scale2, wl2) and extra == "", line
        cell = f"lifecycle/{scale}/surrealdb_lifecycle/{wl}"
        if wl in seeds:
            skipped.append(f"{scale}/{wl} (censored at {seeds[wl]})")
        elif rep > 1 and f"{scale}/{wl}" in timeouts:
            skipped.append(f"{scale}/{wl} (no clean rep 1)")
        else:
            want.append((cell, int(cap), int(env["BENCH_LC_ITERS"]), int(env["BENCH_LC_WARMUP"]), "relaxed", "0-11"))
    got = ran.get(rep, [])
    print(f"{script.name} pass {rep}: {calls} run_cell calls, {len(skipped)} skipped by the stage's rules {skipped}, {len(want)} expected, {len(got)} ran, "
          f"caps {sorted({w[1] for w in want})}, iterations {env['BENCH_LC_ITERS']} warm-up {env['BENCH_LC_WARMUP']}")
    if got != want:
        bad.append(f"pass {rep}: only in the stage {sorted(set(want) - set(got))}; only in the claim {sorted(set(got) - set(want))}; order equal {sorted(got) != sorted(want) or got == want}")
for b in bad:
    print("BAD", b)
print("STAGE EQUIVALENT" if not bad else f"{len(bad)} pass(es) differ")
sys.exit(1 if bad else 0)
