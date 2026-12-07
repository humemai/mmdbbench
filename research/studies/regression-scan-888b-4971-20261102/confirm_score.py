#!/usr/bin/env python3
"""confirm_score.py (REMOVE WHEN: the scan's README says so), the scoring of run_confirm.sh. Uses parse() and classify() of the sweep's score.py unchanged (>= 10 clean pairs, no collision, CI beyond 1, median ratio >= 1.05).
  confirm_score.py minclean ab-verdicts.log                        smallest "clean pairs" over the figures in the log (0 when none)
  confirm_score.py report STUDY_DIR OUT_DIR A_SHA10 B_SHA10        STUDY_DIR/CONFIRM-<A>-<B>.md; no inbox event, no queue line, no swept-SHA change
Ratio is B/A (above 1: B, the step SHA, is slower than A, the SHA before it). Focus figures (sets.tsv column 9) are listed first and marked *."""
import importlib.util, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SWEEP_SCORE = os.path.join(os.path.dirname(HERE), "regression-sweep-4971f09ce2-laptop-20261101-full", "score.py")
spec = importlib.util.spec_from_file_location("sweep_score", SWEEP_SCORE); sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)


def bare(name):
    """ab-verdicts name is the repr of the figure key tuple; return the key text ("RESULT ... #0") and the figure index."""
    m = re.match(r"^\('(.*)', (\d+), '[^']*'\)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def main(argv):
    if argv[0] == "minclean":
        print(min((f["n"] for f in sc.parse(argv[1])), default=0)); return 0
    study, out, a10, b10 = os.path.abspath(argv[1]), os.path.abspath(argv[2]), argv[3], argv[4]
    only = [s for s in os.environ.get("SETS", "").split(",") if s]; jonly = [s for s in os.environ.get("JDKS_ONLY", "").split(",") if s]
    s = [f"# Confirm {a10} (A) against {b10} (B), {os.path.basename(out)}", "",
         f"Scored {time.strftime('%F %T')}. Ratio is B/A (above 1 = B slower), sweep rule: REGRESSION needs >= {sc.MIN_PAIRS} clean pairs, CI above 1 and median ratio >= {sc.MIN_RATIO}; IMPROVED is the mirror; WEAK is never a finding.", "",
         "| set | figure | class | ratio B/A | 95% CI | clean pairs |", "|---|---|---|---|---|---|"]
    n = {}
    for l in open(os.path.join(study, "sets.tsv")):
        if not l.strip() or l.startswith("#"):
            continue
        c = l.rstrip("\n").split("\t"); focus = c[8] if len(c) > 8 else ""
        if (only and c[0] not in only) or (jonly and c[1] not in jonly):
            continue
        figs = sc.parse(os.path.join(out, f"{c[0]}-jdk{c[1]}", "ab-verdicts.log"))
        if not figs:
            s.append(f"| {c[0]} jdk{c[1]} | (no data) | WEAK | | | 0 |"); n["WEAK"] = n.get("WEAK", 0) + 1
        for f in sorted(figs, key=lambda f: (not (focus and re.search(focus, bare(f["name"])[0])), f["name"])):
            cls = sc.classify(f); n[cls] = n.get(cls, 0) + 1
            star = " *" if focus and re.search(focus, bare(f["name"])[0]) else ""
            t, ix = bare(f["name"]); nm = re.sub(r"\s+", " ", t.replace("RESULT ", "", 1).replace("<N>", "N"))[:80].replace("|", "/") + (f" [fig {ix}]" if ix else "")
            if f["ratio"] is None:
                s.append(f"| {c[0]} jdk{c[1]} | {nm}{star} | {cls} | | | {f['n']} |")
            else:
                s.append(f"| {c[0]} jdk{c[1]} | {nm}{star} | {cls} | {f['ratio']:.3f} | [{f['lo']:.3f}, {f['hi']:.3f}] | {f['n']} |")
    s += ["", "Totals: " + ", ".join(f"{v} {k}" for k, v in sorted(n.items())), ""]
    p = os.path.join(study, f"CONFIRM-{a10}-{b10}.md"); open(p, "w").write("\n".join(s)); print("\n".join(s))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
