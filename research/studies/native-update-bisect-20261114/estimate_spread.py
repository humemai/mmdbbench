#!/usr/bin/env python3
"""REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
estimate_spread.py [--p-seconds S] (README amendment 6): the timed-hour ESTIMATE of the variant "spread" on the mini (unit n_crudcell, eight arms, rounds 0..NROUNDS planned, 0..MAXR at the cap), by arithmetic on the two finished mini runs of this study.
Inputs, all read from files: the arms of env-spread.sh (ARMS_ALL), NROUNDS and MAXR of run_spread.sh, and for the two earlier mini runs (mini-ab1 with 65 runs, mini-ab2 with 105 runs) the line "started" of arms.txt (mini clock, UTC, mini/README.md section 12),
the line "Kept runs" of ab-score.md and the file time of the laptop's copy of ab-score.md (the earliest copy: an UPPER BOUND of the end of the run, because it includes the wait until the copy was taken). Span / runs = an upper bound of the seconds per run (process + gates + cool-down, G included).
The per-run cost of the spread run is taken as that upper bound (the larger of the two), and shown again at two and four times that (longer cool-downs when eight arms follow each other, an ASSUMPTION). With --p-seconds S (the real seconds of one full-scale process, printed by mini_dry.sh) it prints S as well; S is a part of the per-run cost, not a replacement.
Run: uv run --no-project --python 3.12 python -I estimate_spread.py [--p-seconds S]"""
import datetime
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
COPIES = {"mini-ab1": os.path.expanduser("~/build-scratch/bisect-mini-ab1-20261114"), "mini-ab2": os.path.expanduser("~/build-scratch/bisect-mini-ab2-20261114")}


def main():
    env = open(os.path.join(H, "env-spread.sh")).read()
    run = open(os.path.join(H, "run_spread.sh")).read()
    arms = re.search(r'^ARMS_ALL="([^"]+)"', env, re.M).group(1).split()
    nplan = int(re.search(r"N=\$\{NROUNDS:-(\d+)\}", run).group(1))
    cap = int(re.search(r"MAX=\$\{MAXR:-(\d+)\}", run).group(1))
    per = []
    lines = []
    for name, d0 in COPIES.items():
        d = os.path.join(H, name) if os.path.exists(os.path.join(H, name, "ab-score.md")) else d0   # on the mini the OUT folder itself (the file time of its ab-score.md is the end of the run); on the laptop the earliest copy
        if not os.path.exists(os.path.join(d, "ab-score.md")):
            lines.append(f"- {name}: not found (neither {os.path.join(H, name)} nor {d0}): left out")
            continue
        arms_txt = open(os.path.join(d, "arms.txt"), errors="replace").read()
        score = os.path.join(d, "ab-score.md")
        runs = int(re.search(r"Kept runs: (\d+)", open(score, errors="replace").read()).group(1))
        st = re.search(r"started (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", arms_txt).group(1)
        t0 = datetime.datetime.strptime(st, "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()
        t1 = os.stat(score).st_mtime
        span = t1 - t0
        per.append(span / runs)
        lines.append(f"- {name}: {runs} runs, started {st} UTC (mini clock), copy of ab-score.md at {datetime.datetime.fromtimestamp(t1, datetime.timezone.utc):%Y-%m-%d %H:%M:%S} UTC: at most {span / 60:.1f} min, at most {span / runs:.1f} s per run")
    if not per:
        per = [20.0]
        lines.append("- no earlier run found: the per-run cost is ASSUMED 20 s")
    c = max(per)
    runs_plan, runs_cap = (nplan + 1) * len(arms), (cap + 1) * len(arms)
    out = [f"SPREAD ESTIMATE, unit n_crudcell, {len(arms)} arms ({' '.join(arms)}), one process per arm and round, solo on the mini; rounds 0..{nplan} planned ({runs_plan} runs), 0..{cap} at the cap ({runs_cap} runs)",
           "measured upper bounds of the seconds per run (process, gates and cool-down together) on the mini, from the two earlier runs of this study:", *lines,
           f"per-run cost used: {c:.1f} s (the larger bound); one round = {len(arms)} runs = {len(arms) * c / 60:.1f} min at that cost"]
    if "--p-seconds" in sys.argv:
        out.append(f"real seconds of one full-scale process on the mini (mini_dry.sh): {float(sys.argv[sys.argv.index('--p-seconds') + 1]):.1f} s (inside the per-run cost above)")
    out += ["", "| per-run cost | seconds | hours per round | hours planned | hours at the cap |", "|---|---|---|---|---|"]
    for label, f in (("measured upper bound", 1.0), ("2 x (assumed: longer cool-downs)", 2.0), ("4 x (assumed)", 4.0)):
        s = c * f
        out.append(f"| {label} | {s:.1f} | {len(arms) * s / 3600:.3f} | {runs_plan * s / 3600:.2f} | {runs_cap * s / 3600:.2f} |")
    out += ["", "Not in these hours: the score runs (after round " + str(nplan) + " and after every top-up pair; the scorer makes about 150 ab.py calls, minutes, run under the lock when it is free), the one-time prep (unzip of seven wheels and six engine identity checks), the dry run (mini_dry.sh: static checks, prep, " + str(3 * len(arms)) + " smoke runs in three rounds, one full-scale process, about 10 to 15 minutes)."]
    print("\n".join(out))


if __name__ == "__main__":
    main()
