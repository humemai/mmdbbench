#!/usr/bin/env python3
"""check_ci.py [--base] (2026-11-02): ArcadeData/arcadedb#11110 verification from upstream's own main CI.

#11110: Issue10782SearchClauseSelectiveWhereTest.aProductQuantizedFilteredWalkStopsAtTheDeadline failed in 4 of 6 main
`unit-tests (engine, engine)` jobs (the runs in BASE_RUNS, from the issue's table). Fixed by #11125, merged as FIX_SHA.
Default: every completed main "Java CI - test" run whose head contains FIX_SHA (GitHub compare: ahead or identical).
--base: the six runs of the issue table instead (the parser must find their 4 failures, or it proves nothing).
Per run: PASS (the class ran, Failures 0 and Errors 0), FAIL (the method's FAILURE line, or the class with failures),
ABSENT (the class never ran in that job: renamed, skipped or the job died first; never counted as a pass).
Job logs are read through `gh api`, nothing is written except the summary on stdout. Exit 0 always (a report, not a gate).
Verdict rule (rare-race rule): verified when at least as many head runs as base runs (6) PASS and none FAIL."""
import json
import re
import subprocess
import sys

REPO = "ArcadeData/arcadedb"
FIX_SHA = "9399cbc5e3"
BASE_RUNS = [41189452139, 41193587270, 41255012980, 41329231964, 41329387411, 41332833200]
CLS = "com.arcadedb.query.opencypher.Issue10782SearchClauseSelectiveWhereTest"
METHOD = "Issue10782SearchClauseSelectiveWhereTest.aProductQuantizedFilteredWalkStopsAtTheDeadline"
RUN_LINE = re.compile(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+).*? -- in " + re.escape(CLS) + r"\b")
FAIL_LINE = re.compile(re.escape(METHOD) + r" -- Time elapsed: ([\d.]+) s <<< (FAILURE|ERROR)!")


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def head_runs():
    runs = json.loads(gh("run", "list", "--repo", REPO, "--branch", "main", "--workflow", "Java CI - test", "--limit", "60",
                         "--json", "databaseId,headSha,status,conclusion,createdAt"))
    out = []
    for r in runs:
        if r["status"] != "completed":
            continue
        cmp = json.loads(gh("api", f"repos/{REPO}/compare/{FIX_SHA}...{r['headSha']}"))
        if cmp["status"] in ("ahead", "identical"):
            out.append(r["databaseId"])
    return out


def verdict(run_id):
    jobs = json.loads(gh("run", "view", str(run_id), "--repo", REPO, "--json", "jobs,headSha"))
    sha = jobs["headSha"][:10]
    eng = [j for j in jobs["jobs"] if j["name"].startswith("unit-tests (engine")]
    if not eng:
        return sha, "ABSENT", "no unit-tests (engine) job"
    log = gh("api", f"repos/{REPO}/actions/jobs/{eng[0]['databaseId']}/logs")
    fails = FAIL_LINE.findall(log)
    counts = RUN_LINE.findall(log)
    if fails:
        return sha, "FAIL", f"{len(fails)} failure line(s), {fails[0][0]} s"
    if not counts:
        return sha, "ABSENT", f"{CLS} did not run (job {eng[0]['conclusion']})"
    t, f, e, s = map(int, counts[-1])
    return sha, ("PASS" if f == 0 and e == 0 else "FAIL"), f"tests {t}, failures {f}, errors {e}, skipped {s}"


def main(argv):
    base = "--base" in argv
    ids = BASE_RUNS if base else head_runs()
    tally = {}
    for run_id in ids:
        sha, v, why = verdict(run_id)
        tally[v] = tally.get(v, 0) + 1
        print(f"{run_id} {sha} {v} ({why})")
    n_pass, n_fail = tally.get("PASS", 0), tally.get("FAIL", 0)
    print(f"{'base' if base else 'head'}: {len(ids)} run(s): " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    if not base:
        need = len(BASE_RUNS)
        state = "VERIFIED" if n_fail == 0 and n_pass >= need else ("NOT FIXED" if n_fail else f"WAITING ({n_pass} of {need} passes)")
        print(f"verdict: {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
