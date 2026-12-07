"""REMOVE WHEN: the jvm-aot-cache PR is merged and its matrix is in the PR body. matrix.py JOB_LOG: the robustness matrix (markdown) generated from the PROBE lines of driver.py's job.log; nothing typed by hand."""
import re, sys, collections
rows = collections.OrderedDict()
for l in open(sys.argv[1]):
    m = re.match(r"PROBE (\S+) (\S+) (.*) (PASS|FAIL)$", l.rstrip())
    if not m: continue
    probe, variant, checks, res = m.groups(); var = re.sub(r"\.?rep\d+|round\d+", "", variant).strip(".") or "-"
    r = rows.setdefault((probe, var), dict(n=0, ok=0, checks=set()))
    r["n"] += 1; r["ok"] += res == "PASS"; r["checks"].update(c.split("=")[0] for c in checks.split())
print("| probe | variant | repetitions | passed | checks per repetition |\n|---|---|---|---|---|")
for (probe, var), r in rows.items(): print(f"| {probe} | {var} | {r['n']} | {r['ok']} | {', '.join(sorted(r['checks']))} |")
tot = sum(r["n"] for r in rows.values()); ok = sum(r["ok"] for r in rows.values())
summ = [l.strip() for l in open(sys.argv[1]) if l.startswith("SUMMARY")]
print(f"\nTotal: {ok} of {tot} repetitions passed; {summ[0] if summ else ''}")
