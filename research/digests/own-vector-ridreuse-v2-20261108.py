#!/usr/bin/env python3
"""own-vector-ridreuse-v2-20261108.py: scores the record-id reuse probe v2 (research/ridreuse-v2-AMENDMENT-20261108.md) from the probe outputs of run-ridreuse-v2.sh; every number of the report comes from here.

Run:   uv run --no-project python -I own-vector-ridreuse-v2-20261108.py --results DIR --pinned SHA12 [--base DIR] [--smoke 0|1] [--out FILE.md]
       uv run --no-project python -I own-vector-ridreuse-v2-20261108.py --selftest
Reads: DIR/{R0,X0a,X0b,M1,M2,M3,REAL}.out (and the .foreign.txt files beside them). Starts nothing, writes only --out. Exit code 0 = every VALIDITY check passed (the study ran as registered);
the verdicts (the pass condition, the second question, T25) are in the report, not in the exit code. The old logs (REAL.out of ridreuse/results) cannot be rescored under the amended oldRank1 rule."""
import argparse
import os
import subprocess
import sys
import tempfile

EXACT = ["lostDeletes", "staleHits", "wrongScore", "oldRank1", "dups", "unsorted", "phantoms", "sizeMismatch", "badDeleteReturn"]
SEEDS = (11, 12, 13)
OFF = ("R0", "X0a", "X0b", "M1", "M2", "M3")
CFG = "n3000d32c"
CFG_ALL = {"n3000d32": [11, 12, 13], "n3000d128": [11, 12, 13], "n3000d32c": [11, 12, 13], "n20000d32": [21, 22], "n20000d128": [21, 22]}


def now():
    return subprocess.run(["date", "+%Y-%m-%d %H:%M KST"], capture_output=True, text=True, check=True).stdout.strip()


def kv(line):
    d = {}
    for tok in line.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = v
    return d


def load(path):
    out = {"header": {}, "planned": None, "tier": "", "runs": [], "cases": {}, "void": 0, "exc": 0, "summary": False, "exists": os.path.exists(path)}
    if not out["exists"]:
        return out
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        if line.startswith("RidReuseProbe "):
            out["header"] = kv(line)
        elif line.startswith("PLAN runs="):
            out["planned"] = int(line.split("=")[1])
        elif line.startswith("tier-class="):
            out["tier"] = line.split("=", 1)[1]
        elif line.startswith("RUN "):
            out["runs"].append(kv(line))
        elif line.startswith("CASE "):
            d = kv(line)
            out["cases"][(d["cfg"], int(d["seed"]), d["case"])] = (int(d["violations"]), int(d["hard_total"]))
        elif line.startswith("SUMMARY "):
            out["summary"] = True
        if "VOID" in line:
            out["void"] += 1
        if "EXCEPTION" in line:
            out["exc"] += 1
    return out


def run_of(v, cfg, seed):
    for r in v["runs"]:
        if r.get("cfg") == cfg and int(r.get("seed", -1)) == seed:
            return r
    return None


def counters(r):
    return tuple(int(r[k]) for k in EXACT)


def validity(name, v, reader, class_part, full, mutant=False):
    """problems that make a variant VOID. For every variant: missing output, wrong reader mode or oldRank1 rule in the header, java, a class from the wrong place, a plan not completed.
    Amendment 2: VOID or EXCEPTION lines and timeouts, coverageFail, tierFailures, readerErrors above 0 make only a NON-mutant variant VOID; a mutant breaks the tier on purpose and the probe's own
    self-checks catch it (that is the expected outcome, judged by the T25 clauses, not here)."""
    p = []
    if not v["exists"]:
        return [f"{name}: no output file"]
    h = v["header"]
    if h.get("reader") != reader:
        p.append(f"{name}: header reader={h.get('reader')}, expected {reader}")
    if h.get("oldrank1") != "own-score":
        p.append(f"{name}: header has no oldrank1=own-score (the probe is not v2)")
    if not h.get("java", "").startswith("25"):
        p.append(f"{name}: java={h.get('java')}, expected 25")
    if class_part not in v["tier"]:
        p.append(f"{name}: tier-class={v['tier']} does not contain {class_part}")
    want = sum(len(s) for s in CFG_ALL.values()) if full else len(SEEDS)
    if v["planned"] != len(v["runs"]) or not v["summary"]:
        p.append(f"{name}: planned {v['planned']}, RUN lines {len(v['runs'])}, SUMMARY {v['summary']}")
    if full and len(v["runs"]) != want:
        p.append(f"{name}: {len(v['runs'])} RUN lines, expected {want}")
    if mutant:
        return p
    if v["void"]:
        p.append(f"{name}: {v['void']} lines with VOID")
    if v["exc"]:
        p.append(f"{name}: {v['exc']} lines with EXCEPTION")
    for r in v["runs"]:
        for k in ("timeouts", "coverageFail", "tierFailures", "readerErrors"):
            if int(r.get(k, "0")) != 0:
                p.append(f"{name} {r.get('cfg')} seed {r.get('seed')}: {k}={r.get(k)}")
    return p


def same(a, b, seeds):
    """equal nine counters and equal CASE (violations, hard_total) lines for every seed; returns (ok, per-seed text)"""
    ok, rows = True, []
    for s in seeds:
        ra, rb = run_of(a, CFG, s), run_of(b, CFG, s)
        if ra is None or rb is None:
            ok = False
            rows.append(f"| {s} | missing | missing | missing |")
            continue
        ca, cb = counters(ra), counters(rb)
        ka = {k: x for k, x in a["cases"].items() if k[0] == CFG and k[1] == s}
        kb = {k: x for k, x in b["cases"].items() if k[0] == CFG and k[1] == s}
        e1, e2 = ca == cb, ka == kb and len(ka) == 8
        ok = ok and e1 and e2
        rows.append(f"| {s} | {'equal' if e1 else 'DIFFERENT'} ({', '.join(f'{k} {x}' for k, x in zip(EXACT, ca) if x) or 'all 0'} | {', '.join(f'{k} {x}' for k, x in zip(EXACT, cb) if x) or 'all 0'}) | "
                    f"{'equal' if e2 else 'DIFFERENT'} ({len(ka)} and {len(kb)} CASE lines) | {'yes' if e1 and e2 else 'NO'} |")
    return ok, rows


def score(res, pinned, smoke):  # returns (report text, validity problems, (Q1, Q2, T25))
    V = {n: load(os.path.join(res, n + ".out")) for n in OFF + ("REAL",)}
    pdir = f"/harness-pinned-{pinned}/classes/"
    prob = []
    for n in OFF:
        part = pdir if n == "R0" else f"/mutants/{n}/classes/"
        prob += validity(n, V[n], "off", part, False, mutant=n.startswith("M"))
    prob += validity("REAL", V["REAL"], "on", pdir, smoke == 0)
    L = []
    p = L.append
    seeds = SEEDS[:1] if smoke else SEEDS
    p("# Own-vector record-id reuse probe v2 on the pinned build (amended oldRank1 rule, reader off for the T25 variants)")
    p("")
    p(f"Generated {now()} by own-vector-ridreuse-v2-20261108.py from `{res}` (pinned build `{pinned}`{', SMOKE: matrix one, seed 11 only, not a result' if smoke else ''}). Read only, nothing typed. "
      "Rules are in `research/ridreuse-v2-AMENDMENT-20261108.md`; the counts are not timing claims (no DECISIONS #240 repetition rule).")
    p("")
    p("## Validity (VOID rules of the amendment)")
    p("")
    if prob:
        for x in prob:
            p(f"- VOID: {x}")
    else:
        p("- every variant: header reader mode and `oldrank1=own-score` as expected, java 25, `tier-class` from the intended directory, every planned RUN line and a SUMMARY line, no VOID or EXCEPTION line in R0, X0a, X0b and REAL (Amendment 2: not judged for the mutants), "
          "timeouts, coverageFail, tierFailures and readerErrors 0 in every run: all hold")
    for n in OFF + ("REAL",):
        f = os.path.join(res, n + ".foreign.txt")
        if os.path.exists(f) and os.path.getsize(f) > 0:
            p(f"- note: foreign load before {n}: {open(f).read().strip()} (the counts are not timing; reader-on REAL is the only timing-sensitive variant)")
    p("")
    p("## Question 1 (the investigation's pass condition): two X0 runs are equal")
    p("")
    ok1, rows = same(V["X0a"], V["X0b"], seeds)
    p("| seed | nine exact counters X0a vs X0b | CASE lines (violations and hard_total, 8 cases) | equal |")
    p("|---|---|---|---|")
    L.extend(rows)
    both = all((run_of(V[n], CFG, s) or {}).get("pass") == "true" for n in ("X0a", "X0b") for s in seeds)
    p("")
    p(f"**Q1 {'HOLDS' if ok1 else 'FAILS'}**: X0a and X0b have equal counters and equal CASE lines for seeds {', '.join(map(str, seeds))}: {'yes' if ok1 else 'no'}. "
      f"Both pass under the amended rule in every seed (pass=true): {'yes' if both else 'no'}.")
    ok_r, rows_r = same(V["R0"], V["X0a"], seeds)
    p("")
    p(f"Descriptive (the real tier without the reader against the unchanged copy, the investigation's change 2): R0 equals X0a in counters and CASE lines for every seed: {'yes' if ok_r else 'no'}.")
    p("")
    p("| seed | counters R0 vs X0a | CASE lines | equal |")
    p("|---|---|---|---|")
    L.extend(rows_r)
    p("")
    p("## Question 2 (the pinned build, the race fixed in main): T23 exact counters all zero in every run")
    p("")
    rows2, bad = [], []
    tot = {k: 0 for k in EXACT}
    for tag in ("REAL", "R0", "X0a", "X0b"):
        for r in V[tag]["runs"]:
            c = counters(r)
            for k, x in zip(EXACT, c):
                tot[k] += x
            if any(c):
                bad.append((tag, r.get("cfg"), r.get("seed")))
            rows2.append(f"| {tag} | {r.get('cfg')} | {r.get('seed')} | " + " | ".join(str(x) for x in c) + f" | {r.get('oldRank1Any', '?')} | {r.get('pass')} |")
    p("| variant | cfg | seed | " + " | ".join(EXACT) + " | oldRank1Any (informational) | pass |")
    p("|" + "---|" * (len(EXACT) + 5))
    L.extend(rows2)
    p("")
    real = V["REAL"]["runs"]
    z_real = all(not any(counters(r)) for r in real) and bool(real)
    z_off = all(not any(counters(r)) for t in ("R0", "X0a", "X0b") for r in V[t]["runs"])
    p(f"**Q2 {'HOLDS' if z_real else 'FAILS'}**: in the reader-on real runs ({len(real)} RUN lines) all nine exact counters are 0 in every run: {'yes' if z_real else 'no'}"
      + ("" if z_real else f"; nonzero in {', '.join(f'{a} {b} seed {c}' for a, b, c in bad if a == 'REAL')}") + f". In the reader-off runs (R0, X0a, X0b) all nine are 0 in every run: {'yes' if z_off else 'no'}.")
    p("")
    p("Sum of each exact counter over every run listed: " + ", ".join(f"{k} {x}" for k, x in tot.items()) + ". "
      "`staleHits` and `lostDeletes` above 0 would be the #26 race again (a post-#26 build must not show it); `oldRank1` above 0 under the amended rule would be a resurrected ghost.")
    p("")
    rf = [int(r.get("rateFail", "0")) for r in real]
    wg = [r.get("windowGroups", "?") for r in real]
    p(f"Carried from T23 to T25 (descriptive for this question): rateFail in REAL: {sum(rf)} over {len(rf)} runs; windowGroups confirmed/total per REAL run: {', '.join(wg)}; "
      f"concurrent self-miss per REAL run: {', '.join(r.get('concSelfMiss', '?') for r in real)}.")
    p("")
    p("## T25 (the probe must still fail on a broken tier), reader off, pinned copy")
    p("")
    p("| variant | clause | per-seed values | result |")
    p("|---|---|---|---|")
    sig = {"M1": ("staleHits", "case_b_sealed"), "M2": ("lostDeletes", "case_b_sealed"), "M3": (None, "case_c2_delete_in_merge")}
    t25 = {}
    for n in ("M1", "M2", "M3"):
        a, b = sig[n]
        vals, ok = [], True
        for s in seeds:
            r = run_of(V[n], CFG, s)
            if r is None:
                ok = False
                vals.append(f"{s}: missing")
                continue
            xa = int(r[a]) if a else None
            xb = int(r[b])
            ok = ok and (xa is None or xa > 0) and xb > 0
            vals.append(f"{s}: " + (f"{a} {xa}, " if a else "") + f"{b} {xb}")
        t25[n] = ok
        p(f"| {n} | {(a + ' above 0 and ') if a else ''}{b} above 0 in every seed | {'; '.join(vals)} | {'HOLDS' if ok else 'FAILS'} |")
    p("")
    p(f"**T25**: X0 passes in both runs: {'yes' if both else 'no'}; M1 caught: {t25['M1']}; M2 caught: {t25['M2']}; M3 caught: {t25['M3']}.")
    p("")
    p("## Verdicts")
    p("")
    p("| question | verdict |")
    p("|---|---|")
    p(f"| Q1 two X0 runs equal (counters and CASE lines, seeds 11 12 13) | {'HOLDS' if ok1 else 'FAILS'} |")
    p(f"| Q2 T23 exact counters all zero in every REAL run on the pinned build | {'HOLDS' if z_real else 'FAILS'} |")
    p(f"| T25 X0 passes, M1 M2 M3 caught | {'HOLDS' if both and all(t25.values()) else 'FAILS'} |")
    p(f"| validity | {'VALID' if not prob else 'VOID (see above)'} |")
    return "\n".join(L) + "\n", prob, (ok1, z_real, both and all(t25.values()))


def synth_run(variant, cfg, seed, counters_=None, cv=None, rate=0, tf=0):
    c = dict.fromkeys(EXACT, 0)
    c.update(counters_ or {})
    hard = sum(c.values())
    line = f"RUN variant={variant} cfg={cfg} seed={seed} pass={'true' if hard == 0 else 'false'} hard={hard} " + " ".join(f"{k}={c[k]}" for k in EXACT)
    line += f" oldRank1Any=3 tierFailures={tf} coverageFail={tf} timeouts={tf} readerErrors=0 rateFail={rate} concSelfMiss=0/0 windowGroups=9/9" + "".join(f" case_{k}={x}" for k, x in (cv or {}).items()) + " end=1"
    return line


def synth(res, variant, cfgs, cmods=None, reader="off", tier="x", extra=None, summary=True, bad=False):
    cmods = cmods or {}
    lines = [f"RidReuseProbe variant={variant} matrix=mut reader={reader} oldrank1=own-score java=25.0.5", f"tier-class=file:{tier}", f"PLAN runs={sum(len(s) for _, s in cfgs)}"]
    if bad:  # a broken tier: the probe's self-checks print VOID and EXCEPTION lines and count tierFailures, timeouts and coverageFail
        lines.append("[c] VOID: precondition not met: x")
        lines.append("EXCEPTION java.lang.IllegalStateException: merged rows 3150 != 3600")
    for cfg, seeds in cfgs:
        for s in seeds:
            names = ("a_tail", "a2_tail_and_segments", "b_sealed", "c1_reuse_in_merge", "c2_delete_in_merge", "e_floor_chain", "s_seal_window", "f_fuzz_background")
            lines.append(synth_run(variant, cfg, s, cmods.get(s), {c: (extra or {}).get((s, c), 0) for c in names}, tf=1 if bad else 0))
            for c in names:
                v = (extra or {}).get((s, c), 0)
                lines.append(f"CASE cfg={cfg} seed={s} case={c} violations={v} hard_total={v}")
    if summary:
        lines.append("SUMMARY variant=x end=1")
    open(os.path.join(res, variant + ".out"), "w").write("\n".join(lines) + "\n")


def selftest():
    pin = "abcdef012345"
    mutc = [(CFG, [11, 12, 13])]
    full = [(c, s) for c, s in CFG_ALL.items()]
    for case in ("good", "x0diff", "realrace"):
        with tempfile.TemporaryDirectory() as d:
            pd = f"/b/harness-pinned-{pin}/classes/"
            synth(d, "R0", mutc, tier=pd)
            for n in ("X0a", "X0b"):
                synth(d, n, mutc, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/")
            if case == "x0diff":
                synth(d, "X0b", mutc, cmods={12: {"lostDeletes": 1}}, extra={(12, "c1_reuse_in_merge"): 1}, tier=f"/b/ridreuse-v2-{pin}/mutants/X0b/classes/")
            for n, (a, b) in (("M1", ("staleHits", "b_sealed")), ("M2", ("lostDeletes", "b_sealed")), ("M3", (None, "c2_delete_in_merge"))):
                cm = {s: ({a: 5} if a else {"dups": 1}) for s in SEEDS}
                synth(d, n, mutc, cmods=cm, extra={(s, b): 7 for s in SEEDS}, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/")
            synth(d, "REAL", full, reader="on", tier=pd, cmods={12: {"staleHits": 1}} if case == "realrace" else None)
            text, prob, v = score(d, pin, 0)
            if case == "good":
                assert prob == [], prob
            assert v[0] == (case != "x0diff"), (case, v)
            assert v[1] == (case != "realrace"), (case, v)
            assert "Q1" in text and "Verdicts" in text
    with tempfile.TemporaryDirectory() as d:  # a wrong class directory and a wrong reader mode are VOID
        synth(d, "R0", mutc, tier="/old/harness/classes/", reader="on")
        for n in ("X0a", "X0b", "M1", "M2", "M3"):
            synth(d, n, mutc, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/")
        synth(d, "REAL", [(c, s) for c, s in CFG_ALL.items()][:2], reader="on", tier=f"/b/harness-pinned-{pin}/classes/")
        _, prob, _ = score(d, pin, 0)
        assert any("R0: header reader" in x for x in prob) and any("R0: tier-class" in x for x in prob) and any("REAL: " in x and "RUN lines" in x for x in prob), prob
    for badv in ("M1", "REAL"):  # Amendment 2: EXCEPTION lines and tierFailures on a MUTANT do not make the study INVALID, the same lines on REAL do
        with tempfile.TemporaryDirectory() as d:
            pd = f"/b/harness-pinned-{pin}/classes/"
            synth(d, "R0", mutc, tier=pd)
            for n in ("X0a", "X0b"):
                synth(d, n, mutc, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/")
            for n, (a, b) in (("M1", ("staleHits", "b_sealed")), ("M2", ("lostDeletes", "b_sealed")), ("M3", (None, "c2_delete_in_merge"))):
                synth(d, n, mutc, cmods={s: ({a: 5} if a else {"dups": 1}) for s in SEEDS}, extra={(s, b): 7 for s in SEEDS}, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/", bad=(n == badv))
            synth(d, "REAL", [(c, s) for c, s in CFG_ALL.items()], reader="on", tier=pd, bad=(badv == "REAL"))
            _, prob, v = score(d, pin, 0)
            if badv == "M1":
                assert prob == [] and v[2], (prob, v)
            else:
                assert any(x.startswith("REAL") for x in prob), prob
    with tempfile.TemporaryDirectory() as d:  # a mutant that is NOT caught is a T25 FAIL (a finding), not a VOID
        pd = f"/b/harness-pinned-{pin}/classes/"
        synth(d, "R0", mutc, tier=pd)
        for n in ("X0a", "X0b", "M1", "M2", "M3"):
            synth(d, n, mutc, tier=f"/b/ridreuse-v2-{pin}/mutants/{n}/classes/")
        synth(d, "REAL", [(c, s) for c, s in CFG_ALL.items()], reader="on", tier=pd)
        _, prob, v = score(d, pin, 0)
        assert prob == [] and not v[2], (prob, v)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--pinned")
    ap.add_argument("--base")
    ap.add_argument("--smoke", type=int, default=0)
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not a.results or not a.pinned:
        ap.error("--results and --pinned are required")
    text, prob, _ = score(a.results, a.pinned, a.smoke)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    for x in prob:
        print("VOID:", x, file=sys.stderr)
    return 1 if prob else 0


if __name__ == "__main__":
    sys.exit(main())
