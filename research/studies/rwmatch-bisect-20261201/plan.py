"""plan.py STUDY_DIR OUT_DIR [--final REASON]: the decision rules of the bisect, fixed before any timed run (README.md).

Reads STUDY_DIR/{arms.tsv,arms.lock,stages.tsv} and the finished stages OUT_DIR/<stage>/{done,result.json} (score.py). Replays the rules
from the start every time. Prints one line: "RUN <stage> <ref label> <test label>" for the first stage a rule needs and that is not finished,
or "DONE". Always rewrites OUT_DIR/SUMMARY.md (verdict and tables). --final REASON: the driver stops here (budget), print DONE and the verdict so far.
"""

import json
import os
import sys

STEP = 1.025          # a step: ratio at least this, 95% interval above 1, at least MIN_PAIRS clean pairs
MIN_PAIRS = 10
AA_LO, AA_HI = 0.98, 1.02
N_ALL = 1056


class Need(Exception):
    pass


class Stop(Exception):
    pass


def classify(r):
    p = r["primary"]
    if p["n"] < MIN_PAIRS or p["weak"] or p["ratio"] is None:
        return "WEAK"
    if p["lo"] > 1.0 and p["ratio"] >= STEP:
        return "STEP"
    if p["lo"] > 1.0:
        return "SMALL"
    if p["ratio"] >= STEP:
        return "UNCLEAR"
    if p["hi"] < 1.0 and p["ratio"] <= 1 / STEP:
        return "FASTER"
    return "FLAT"


def fmt(p):
    if p["ratio"] is None:
        return f"no ratio, n={p['n']}"
    return f"{p['ratio']:.3f} [{p['lo']:.3f}, {p['hi']:.3f}] n={p['n']}"


def tsv(path):
    with open(path) as fh:
        return [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]


class Plan:
    def __init__(self, study, out):
        self.out = out
        have = {r[0] for r in tsv(os.path.join(study, "arms.lock"))}
        self.arm, self.sha, self.subject = {}, {}, {}
        for label, pos, full, _lib, _src, subject in tsv(os.path.join(study, "arms.tsv")):
            if label.endswith("z"):
                continue
            self.sha[int(pos)] = full
            self.subject[int(pos)] = subject
            if label in have:
                self.arm[int(pos)] = label
        self.stages = [(s[0], int(s[1]), int(s[2])) for s in tsv(os.path.join(study, "stages.tsv"))]
        self.seen = []      # (stage, result, class) in the order the rules asked
        self.found = []     # verdict lines
        self.confirmed = []  # ratios of confirmed commits
        self.total = None

    def result(self, stage, ref, test):
        d = os.path.join(self.out, stage)
        if not (os.path.exists(os.path.join(d, "done")) and os.path.exists(os.path.join(d, "result.json"))):
            raise Need(f"RUN {stage} {ref} {test}")
        with open(os.path.join(d, "result.json")) as fh:
            r = json.load(fh)
        if (r["ref"], r["test"]) != (ref, test):
            raise SystemExit(f"stage {stage} holds {r['ref']}->{r['test']}, the rules ask {ref}->{test}")
        c = classify(r)
        if stage not in [s for s, _, _ in self.seen]:
            self.seen.append((stage, r, c))
        return r, c

    def pair(self, stage, lo, hi):
        for p in (lo, hi):
            if p not in self.arm:
                raise SystemExit(f"stage {stage}: no library for position {p} (arms.lock); fix the arms before the run")
        return self.result(stage, self.arm[lo], self.arm[hi])

    def span(self, lo, hi, stage, r):
        """A span whose pair is STEP or UNCLEAR: split it at the pre-built position nearest its middle until it is one commit."""
        if hi - lo == 1:
            cr, cc = self.pair(f"confirm-{lo}-{hi}", lo, hi)
            s = f"`{self.sha[hi]}` (position {hi}): {self.subject[hi]}"
            if cc == "STEP":
                self.found.append(f"COMMIT confirmed: {s}; first run {fmt(r['primary'])}, confirmation {fmt(cr['primary'])}")
                self.confirmed.append(cr["primary"]["ratio"])
                prod = 1.0
                for x in self.confirmed:
                    prod *= x
                if self.total / prod < STEP:
                    raise Stop(f"confirmed commits give {prod:.3f} of the total {self.total:.3f}; the rest is under one step")
            else:
                self.found.append(f"NOT CONFIRMED ({cc}): {s}; first run {fmt(r['primary'])}, confirmation {fmt(cr['primary'])}. Name no commit.")
            return
        inside = [p for p in self.arm if lo < p < hi]
        if not inside:
            self.found.append(f"NARROWED to ({lo}, {hi}] = `{self.sha[lo][:10]}`..`{self.sha[hi][:10]}`, {hi - lo} commits, {fmt(r['primary'])} "
                              f"({classify(r)}); no pre-built position inside: round 2")
            return
        m = min(inside, key=lambda p: (abs(2 * p - lo - hi), p))
        lr, lc = self.pair(f"s-{lo}-{m}", lo, m)
        if lc == "STEP":
            self.span(lo, m, f"s-{lo}-{m}", lr)
            if r["primary"]["ratio"] / lr["primary"]["ratio"] < STEP:
                return
        rr, rc = self.pair(f"s-{m}-{hi}", m, hi)
        if rc == "STEP":
            self.span(m, hi, f"s-{m}-{hi}", rr)
        elif lc != "STEP":
            self.found.append(f"SPREAD over ({lo}, {hi}]: the pair gave {fmt(r['primary'])}, neither half is a step: ({lo}, {m}] {fmt(lr['primary'])} {lc}, "
                              f"({m}, {hi}] {fmt(rr['primary'])} {rc}")

    def rules(self):
        aa, _ = self.result("aa", self.arm[0], "p0000z")
        p = aa["primary"]
        if p["n"] < MIN_PAIRS or p["weak"] or p["ratio"] is None or not AA_LO <= p["ratio"] <= AA_HI:
            raise Stop(f"INVALID: the A/A control is {fmt(p)}; it needs {MIN_PAIRS} clean pairs and a ratio in {AA_LO} to {AA_HI}")
        tot, tc = self.pair("total", 0, N_ALL)
        if tc != "STEP":
            raise Stop(f"NOT REPRODUCED ({tc}): 8964e4f3ce -> 1527488fb5 is {fmt(tot['primary'])}; no bisect")
        self.total = tot["primary"]["ratio"]
        todo, product, steps = [], 1.0, 0
        for name, lo, hi in self.stages:
            r, c = self.pair(name, lo, hi)
            if c == "STEP":
                product *= r["primary"]["ratio"]
                steps += 1
            if c in ("STEP", "UNCLEAR"):
                todo.append((0 if c == "STEP" else 1, -r["primary"]["ratio"], lo, hi, name, r))
            if steps and self.total / product < STEP:
                self.found.append(f"Phase 1 ended early after {name}: STEP stages give {product:.3f} of the total {self.total:.3f}")
                break
        if not todo:
            raise Stop(f"SPREAD: no phase 1 pair is a step of {STEP} or more, although the total is {self.total:.3f}; name no commit")
        for _, _, lo, hi, name, r in sorted(todo, key=lambda t: t[:2]):
            self.span(lo, hi, name, r)

    def summary(self, state):
        md = [f"# rwmatch-bisect: {os.path.basename(self.out)}", "", f"State: {state}", "", "## Verdict lines", ""]
        md += [f"- {x}" for x in self.found] or ["- none yet"]
        md += ["", "## Stages (primary figure: per-run geometric mean of the three SQL MATCH p50; ratio test / ref, above 1 = test slower)", "",
               "| stage | ref | test | ratio [95% CI] n | class | answers |", "|---|---|---|---|---|---|"]
        for s, r, c in self.seen:
            md.append(f"| {s} | {r['ref']} | {r['test']} | {fmt(r['primary'])} | {c} | {'DIFFER' if r['answers_differ'] else 'same'} |")
        names = sorted({n for _, r, _ in self.seen for n in r["figures"]})
        md += ["", "## Every figure", "", "| figure | " + " | ".join(s for s, _, _ in self.seen) + " |", "|---" * (len(self.seen) + 1) + "|"]
        for n in names:
            md.append(f"| {n} | " + " | ".join("-" if n not in r["figures"] or r["figures"][n]["ratio"] is None else f"{r['figures'][n]['ratio']:.3f}"
                                               for _, r, _ in self.seen) + " |")
        tmp = os.path.join(self.out, "SUMMARY.md.new")
        with open(tmp, "w") as fh:
            fh.write("\n".join(md) + "\n")
        os.replace(tmp, os.path.join(self.out, "SUMMARY.md"))


def main(argv):
    plan = Plan(os.path.abspath(argv[0]), os.path.abspath(argv[1]))
    final = argv[argv.index("--final") + 1] if "--final" in argv else None
    try:
        plan.rules()
        line, state = "DONE", "finished: every rule is answered"
    except Need as need:
        line, state = str(need), f"running, next: {need}"
    except Stop as stop:
        line, state = "DONE", f"finished: {stop}"
        plan.found.append(str(stop))
    if final and line != "DONE":
        line, state = "DONE", f"stopped before the rules ended: {final}; not run: {state.split('next: RUN ')[-1]}"
    plan.summary(state)
    print(line)


if __name__ == "__main__":
    main(sys.argv[1:])
