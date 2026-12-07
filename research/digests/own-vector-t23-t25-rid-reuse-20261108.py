#!/usr/bin/env python3
"""own-vector-t23-t25-rid-reuse-20261108.py: scores rules T23 to T25 (record-id reuse probe) from the probe output; every number of the md comes from here.

Run:  uv run --no-project python -I own-vector-t23-t25-rid-reuse-20261108.py [--out FILE.md]     (prints markdown; writes only --out; starts nothing)
Reads: the probe's per-variant outputs (REAL.out, X0.out, M1.out, M2.out, M3.out under build-scratch .../ridreuse/results), PREREGISTRATION.md (rule text quoted verbatim),
logs/ridreuse-test.out (only to cross-check: its RUN lines and its verdict lines against this recomputation). Own code: it does not import anything from the harness."""
import argparse
import re
import subprocess
import sys

STUDY = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107"
RES = "$BUILD_SCRATCH/own-vector-20261107/ridreuse/results"
EXACT = ("lostDeletes", "staleHits", "wrongScore", "oldRank1", "dups", "unsorted", "phantoms", "sizeMismatch", "badDeleteReturn")  # the nine counters of T23
CASES = ("a_tail", "a2_tail_and_segments", "b_sealed", "c1_reuse_in_merge", "c2_delete_in_merge", "e_floor_chain", "s_seal_window", "f_fuzz_background")
T24_CASES = ("c2_delete_in_merge", "s_seal_window", "f_fuzz_background")
# bars of the rules T23 rates and T24, copied from PREREGISTRATION.md: (floor, multiple of the untouched share)
RATE_BARS = {"exMiss": (0.002, 3), "self1Miss": (0.01, 3), "selfKMiss": (0.005, 3)}
RATE_NAME = {"exMiss": "allow-one search not at rank 1", "self1Miss": "plain self query not at rank 1", "selfKMiss": "plain self query not in the top 10"}
CONC_MAX = 0.01


def now():
    return subprocess.run(["date", "+%Y-%m-%d %H:%M KST"], capture_output=True, text=True, check=True).stdout.strip()


def prereg_line(prefix):
    hits = [ln for ln in open(f"{STUDY}/PREREGISTRATION.md", encoding="utf-8").read().splitlines() if ln.startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0][2:]


def parse(variant):
    runs, cases, tier_class = [], [], ""
    for ln in open(f"{RES}/{variant}.out", encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        if ln.startswith("tier-class="):
            tier_class = ln[len("tier-class="):]
        elif ln.startswith("RUN "):
            kv = dict(re.findall(r"(\w+)=(\S+)", ln))
            runs.append(kv)
        elif ln.startswith("CASE "):
            kv = dict(re.findall(r"(\w+)=(\S+)", ln))
            cases.append(kv)
    return runs, cases, tier_class, [ln.rstrip("\n") for ln in open(f"{RES}/{variant}.out", encoding="utf-8", errors="replace") if ln.startswith("RUN ")]


def frac(s):
    a, b = s.split("/")
    return int(a), int(b)


def share(a, b):
    return a / b if b else 0.0


def rate_ok(kind, miss_reused, miss_untouched):
    floor, mult = RATE_BARS[kind]
    ar, br = frac(miss_reused)
    au, bu = frac(miss_untouched)
    sr, su = share(ar, br), share(au, bu)
    bar = max(floor, mult * su)
    return sr <= bar, sr, su, bar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    real, real_cases, real_class, real_lines = parse("REAL")
    o = []
    p = o.append
    p("# Own-vector record-id reuse probe: rules T23 to T25 scored mechanically (counts and rates, no timing)")
    p("")
    p(f"Generated {now()} by own-vector-t23-t25-rid-reuse-20261108.py from the probe outputs `REAL.out`, `X0.out`, `M1.out`, `M2.out`, `M3.out` (`$BUILD_SCRATCH/own-vector-20261107/ridreuse/results`), with the rule text "
      "quoted from `PREREGISTRATION.md` and `logs/ridreuse-test.out` used only as a cross-check. Read only, nothing typed. Run: queue line `ownvec-tier-ridreuse-test` (finished; the marker is `.fail`, not `.done`, "
      "because the line writes `.done` only when T23, T24 and T25 all pass). The rules are counts and rates, not timing claims: no DECISIONS #240 repetition rule applies, and the probe's runs are the rule's n (seeds x configs).")
    p("")
    p("The pre-registration has no 'reading in advance' sentence for T23 to T25. The nearest statement of how a failing result is read is part of the T23 rates rule and is quoted with it below.")
    p("")
    plan = len(real)
    p(f"Real tier runs read: {plan} (rule: 5 configs, 13 runs); tier class loaded from `{real_class}`.")
    p("")
    # --------------------------------------------------------------- T23 exact counters
    p("## T23: exact counters, every run, every case")
    p("")
    p("Rule: " + prereg_line("- T23 (reuse):"))
    p("")
    p("| cfg | seed | " + " | ".join(EXACT) + " | pass flag of the probe |")
    p("|---|---|" + "---|" * len(EXACT) + "---|")
    tot = {k: 0 for k in EXACT}
    runs_nonzero = {k: 0 for k in EXACT}
    for r in real:
        for k in EXACT:
            tot[k] += int(r[k])
            runs_nonzero[k] += int(r[k]) > 0
        p(f"| {r['cfg']} | {r['seed']} | " + " | ".join(r[k] for k in EXACT) + f" | {r['pass']} |")
    p("")
    p("| counter | sum over the real runs | runs with the counter above 0 | bar |")
    p("|---|---|---|---|")
    for k in EXACT:
        p(f"| {k} | {tot[k]} | {runs_nonzero[k]} of {plan} | exactly 0 in every run |")
    p("")
    zero_all = all(v == 0 for v in tot.values())
    bad_counters = [k for k in EXACT if tot[k] > 0]
    p("Per case (the `CASE` lines: `violations` is the case's increase of the probe's hard counter, which adds the nine counters above and `tierFailures`, `coverageFail`, `timeouts`, `readerErrors`):")
    p("")
    p("| case | runs with violations above 0 | sum of violations over the real runs | runs |")
    p("|---|---|---|---|")
    case_sum, case_runs = {}, {}
    for c in CASES:
        v = [int(x["violations"]) for x in real_cases if x["case"] == c]
        case_sum[c], case_runs[c] = sum(v), sum(1 for y in v if y > 0)
        p(f"| {c} | {case_runs[c]} | {case_sum[c]} | {len(v)} |")
    p("")
    # rates
    p("T23 rates (per run: the share for reused (touched live) ids against the bar max(floor, 3 x the share for untouched ids)):")
    p("")
    p("Rule: " + prereg_line("- T23 rates (the ANN allowance"))
    p("")
    p("| rate | runs meeting the bar | worst reused share | worst bar | pooled reused share (all runs) | pooled untouched share (all runs) |")
    p("|---|---|---|---|---|---|")
    rate_all_ok = True
    for kind in RATE_BARS:
        oks, worst_s, worst_bar, pa, pb, ua, ub = [], 0.0, 0.0, 0, 0, 0, 0
        for r in real:
            ok, sr, su, bar = rate_ok(kind, r[f"{kind}Reused"], r[f"{kind}Untouched"])
            oks.append(ok)
            worst_s, worst_bar = max(worst_s, sr), max(worst_bar, bar)
            x, y = frac(r[f"{kind}Reused"])
            pa, pb = pa + x, pb + y
            x, y = frac(r[f"{kind}Untouched"])
            ua, ub = ua + x, ub + y
        rate_all_ok = rate_all_ok and all(oks)
        p(f"| {RATE_NAME[kind]} | {sum(oks)} of {len(oks)} | {worst_s:.5f} | {worst_bar:.5f} | {pa} of {pb} ({share(pa, pb):.5f}) | {ua} of {ub} ({share(ua, ub):.5f}) |")
    p("")
    rate_flags = sum(int(r["rateFail"]) for r in real)
    p(f"The probe's own `rateFail` counter summed over the real runs: {rate_flags}.")
    p("")
    t23 = zero_all and rate_all_ok
    p(f"**T23 {'HOLDS' if t23 else 'FAILS'}**: exact counters not 0: " + (", ".join(f"{k} (sum {tot[k]}, {runs_nonzero[k]} of {plan} runs)" for k in bad_counters) if bad_counters else "none")
      + f"; the three rates meet their bars in every run: {'yes' if rate_all_ok else 'no'}. Counters at exactly 0 in every run: "
      + ", ".join(k for k in EXACT if tot[k] == 0) + ".")
    p("")
    # --------------------------------------------------------------- T24
    p("## T24: survival (cases c2_delete_in_merge, s_seal_window, f_fuzz_background)")
    p("")
    p("Rule: " + prereg_line("- T24 (survival):"))
    p("")
    p("| cfg | seed | " + " | ".join(f"{c} violations" for c in T24_CASES) + " | run lostDeletes | run staleHits | concSelfMiss | tierFailures | timeouts |")
    p("|" + "---|" * (len(T24_CASES) + 7))
    t24_flags = []
    conc_ok = True
    for r in real:
        cv = {c: int(next(x["violations"] for x in real_cases if x["cfg"] == r["cfg"] and x["seed"] == r["seed"] and x["case"] == c)) for c in T24_CASES}
        # lostDeletes and staleHits of a T24 case are 0 when the case has no violation, or when the run's own lostDeletes and staleHits are both 0 (the case count cannot then be either)
        ok_case = all(cv[c] == 0 or (int(r["lostDeletes"]) == 0 and int(r["staleHits"]) == 0) for c in T24_CASES)
        cm, cn = frac(r["concSelfMiss"])
        conc_ok = conc_ok and share(cm, cn) <= CONC_MAX
        t24_flags.append(ok_case and int(r["tierFailures"]) == 0 and int(r["timeouts"]) == 0 and share(cm, cn) <= CONC_MAX)
        p(f"| {r['cfg']} | {r['seed']} | " + " | ".join(str(cv[c]) for c in T24_CASES) + f" | {r['lostDeletes']} | {r['staleHits']} | {cm} of {cn} | {r['tierFailures']} | {r['timeouts']} |")
    p("")
    t24 = all(t24_flags) and rate_all_ok
    p("How lostDeletes and staleHits are attributed to a case: the `CASE` line gives only the total violations of a case. A case with violations above 0 in a run whose own `lostDeletes` and `staleHits` are both 0 "
      "cannot have its violations in those two counters, so the T24 reading below counts a T24 case as clean for them in that run. Its violations are then in another counter of the hard sum "
      f"(in these runs: {', '.join(k for k in EXACT if k not in ('lostDeletes', 'staleHits') and tot[k] > 0) or 'none'}), which T24 does not list.")
    p("")
    p(f"**T24 {'HOLDS' if t24 else 'FAILS'}**: runs meeting every T24 clause (lostDeletes 0 and staleHits 0 in the three cases, concurrent reader self-query miss rate at most {CONC_MAX}, no tierFailures, no timeouts): "
      f"{sum(t24_flags)} of {plan}; the allow-one and self-query rates of T23 meet their bars in every run: {'yes' if rate_all_ok else 'no'}. Violations of any counter in the T24 cases (information, not the T24 clause): "
      + ", ".join(f"{c} {case_sum[c]} in {case_runs[c]} runs" for c in T24_CASES) + ".")
    p("")
    # --------------------------------------------------------------- coverage
    p("## Coverage")
    p("")
    p("Rule: " + prereg_line("- Coverage (a case that did not reach"))
    p("")
    cov = sum(int(r["coverageFail"]) for r in real)
    voids = sum(1 for ln in open(f"{RES}/REAL.out", encoding="utf-8", errors="replace") if "VOID" in ln)
    wins = [frac(r["windowGroups"]) for r in real]
    p(f"- `coverageFail` summed over the real runs: {cov}; output lines of REAL.out that say VOID: {voids}; windowGroups confirmed inside the running merge: "
      f"{sum(x for x, _ in wins)} of {sum(y for _, y in wins)} groups over {plan} runs.")
    p("")
    cov_ok = cov == 0 and voids == 0 and all(x == y for x, y in wins)
    p(f"**Coverage {'HOLDS' if cov_ok else 'FAILS'}**: no case went without its window.")
    p("")
    # --------------------------------------------------------------- T25
    p("## T25: the probe must fail on a broken tier")
    p("")
    p("Rule: " + prereg_line("- T25 (the probe must fail on a broken tier):"))
    p("")
    p("| variant | runs | runs with pass=true | tier class from the variant's own directory | clause | per-run values | clause result |")
    p("|---|---|---|---|---|---|---|")
    t25 = {}
    var_runs = {}
    for v in ("X0", "M1", "M2", "M3"):
        runs, cases, tc, _ = parse(v)
        var_runs[v] = runs
        from_dir = f"/mutants/{v}/classes" in tc
        passes = sum(1 for r in runs if r["pass"] == "true")
        if v == "X0":
            clause, vals, ok = "must pass (no change)", "pass flags " + ", ".join(r["pass"] for r in runs), passes == len(runs) and len(runs) > 0
        elif v == "M1":
            vals = "; ".join(f"seed {r['seed']}: staleHits {r['staleHits']}, case_b_sealed {r['case_b_sealed']}" for r in runs)
            clause, ok = "staleHits above 0 in every run and case_b_sealed above 0", all(int(r["staleHits"]) > 0 and int(r["case_b_sealed"]) > 0 for r in runs)
        elif v == "M2":
            vals = "; ".join(f"seed {r['seed']}: lostDeletes {r['lostDeletes']}, case_b_sealed {r['case_b_sealed']}" for r in runs)
            clause, ok = "lostDeletes above 0 in every run and case_b_sealed above 0", all(int(r["lostDeletes"]) > 0 and int(r["case_b_sealed"]) > 0 for r in runs)
        else:
            vals = "; ".join(f"seed {r['seed']}: case_c2_delete_in_merge {r['case_c2_delete_in_merge']}" for r in runs)
            clause, ok = "a violation in case_c2_delete_in_merge in every run", all(int(r["case_c2_delete_in_merge"]) > 0 for r in runs)
        ok = ok and from_dir and len(runs) > 0
        t25[v] = ok
        p(f"| {v} | {len(runs)} | {passes} | {'yes' if from_dir else 'no'} | {clause} | {vals} | {'HOLDS' if ok else 'FAILS'} |")
    p("")
    p("X0 is a copy of `TieredIndex.java` with no change (an empty diff, printed in `logs/ridreuse-test.out`). The same configuration and seeds on the real tier and on X0, side by side (counters of the nine that are not 0 in either):")
    p("")
    p("| seed | variant | lostDeletes | staleHits | oldRank1 | pass |")
    p("|---|---|---|---|---|---|")
    for r in real:
        if r["cfg"] == "n3000d32c":
            p(f"| {r['seed']} | real | {r['lostDeletes']} | {r['staleHits']} | {r['oldRank1']} | {r['pass']} |")
            x = next(y for y in var_runs["X0"] if y["seed"] == r["seed"])
            p(f"| {x['seed']} | X0 | {x['lostDeletes']} | {x['staleHits']} | {x['oldRank1']} | {x['pass']} |")
    p("")
    t25_all = all(t25.values())
    p(f"**T25 {'HOLDS' if t25_all else 'FAILS'}**: X0 {'passes' if t25['X0'] else 'does not pass'}; M1 {'caught' if t25['M1'] else 'not caught'}; M2 {'caught' if t25['M2'] else 'not caught'}; M3 {'caught' if t25['M3'] else 'not caught'} (as the rule defines each clause).")
    p("")
    # --------------------------------------------------------------- cross-check
    p("## Cross-check against `logs/ridreuse-test.out`")
    p("")
    log = open(f"{STUDY}/logs/ridreuse-test.out", encoding="utf-8", errors="replace").read()
    log_runs = [ln for ln in log.splitlines() if ln.startswith("RUN ")]
    mine_runs = real_lines + sum((parse(v)[3] for v in ("X0", "M1", "M2", "M3")), [])
    same = sorted(log_runs) == sorted(mine_runs)
    vline = re.search(r"T25 \(X0 must pass, M1 M2 M3 must be caught\): (.*)", log).group(1)
    rv = re.search(r"T23\+T24 real tier: (\w+)", log).group(1)
    p(f"- RUN lines: log {len(log_runs)}, here {len(mine_runs)}, identical sets: {'yes' if same else 'NO'}")
    p(f"- the runner's verdict lines: real tier `{rv}`, T25 `{vline}`; this script: T23 {'HOLDS' if t23 else 'FAILS'}, T24 {'HOLDS' if t24 else 'FAILS'}, T25 X0 {'ok' if t25['X0'] else 'WRONG'}, M1 {'ok' if t25['M1'] else 'WRONG'}, M2 {'ok' if t25['M2'] else 'WRONG'}, M3 {'ok' if t25['M3'] else 'WRONG'}")
    runner_real_fail = rv == "FAIL"
    runner_t25 = vline == f"X0={'ok' if t25['X0'] else 'WRONG'} M1={'ok' if t25['M1'] else 'WRONG'} M2={'ok' if t25['M2'] else 'WRONG'} M3={'ok' if t25['M3'] else 'WRONG'}"
    p(f"- cross-check result: {'agrees on every item above (the runner folds T23 and T24 into one verdict, FAIL, here T23 fails and T24 holds)' if same and runner_real_fail and runner_t25 and not t23 else 'DISAGREES, read the rows'}")
    p("")
    p("## Verdicts")
    p("")
    p("| rule | verdict | bar | measured |")
    p("|---|---|---|---|")
    p(f"| T23 exact counters | {'HOLDS' if zero_all else 'FAILS'} | nine counters exactly 0 in every run and case | " + (", ".join(f"{k} {tot[k]} (in {runs_nonzero[k]} of {plan} runs)" for k in bad_counters) if bad_counters else "all 0") + " |")
    p(f"| T23 rates | {'HOLDS' if rate_all_ok else 'FAILS'} | max(floor, 3 x untouched share), per run | see the rate table above |")
    p(f"| T24 | {'HOLDS' if t24 else 'FAILS'} | lostDeletes 0, staleHits 0, reader miss rate at most {CONC_MAX}, no tierFailures or timeouts | {sum(t24_flags)} of {plan} runs |")
    p(f"| Coverage | {'HOLDS' if cov_ok else 'FAILS'} | coverageFail 0 | {cov} |")
    p(f"| T25 | {'HOLDS' if t25_all else 'FAILS'} | X0 passes; M1, M2, M3 caught | X0 {'passes' if t25['X0'] else 'does not pass'}; M1 {'caught' if t25['M1'] else 'not caught'}; M2 {'caught' if t25['M2'] else 'not caught'}; M3 {'caught' if t25['M3'] else 'not caught'} |")
    p("")
    text = "\n".join(o) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
