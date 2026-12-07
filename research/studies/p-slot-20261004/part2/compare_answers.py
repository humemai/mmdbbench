"""Compare the ANSWER lines of every run in out/ against the first pin run: same rows, same text values, numbers
equal within a relative 1e-9 (a parallel sum adds in another order, so the last digits of a double can differ).
Usage: python compare_answers.py [outdir]"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else "out")
NUM = re.compile(r"-?\d+(?:\.\d+)?(?:E-?\d+)?")


def answers(path):
    a = {}
    for line in open(path):
        if line.startswith("ANSWER "):
            _, name, rest = line.rstrip("\n").split(" ", 2)
            a[name] = rest
    return a


def same(x, y):
    nx, ny = NUM.findall(x), NUM.findall(y)
    if NUM.sub("#", x) != NUM.sub("#", y) or len(nx) != len(ny):
        return False, "shape"
    worst = 0.0
    for p, q in zip(nx, ny):
        fp, fq = float(p), float(q)
        if fp != fq:
            worst = max(worst, abs(fp - fq) / max(abs(fp), abs(fq)))
    return worst <= 1e-9, worst


runs = sorted(d for d in glob.glob(os.path.join(out, "*")) if os.path.exists(os.path.join(d, "stdout.log")))
refs = [d for d in runs if "-oct-" in os.path.basename(d) and answers(os.path.join(d, "stdout.log"))]
if not refs:
    sys.exit("no pin run with ANSWER lines")
ref = answers(os.path.join(refs[0], "stdout.log"))
print(f"reference {os.path.basename(refs[0])}")
for d in runs:
    a = answers(os.path.join(d, "stdout.log"))
    if not a:
        print(f"{os.path.basename(d):32s} no ANSWER lines")
        continue
    verdict = []
    for name, text in ref.items():
        ok, worst = same(text, a.get(name, ""))
        verdict.append(f"{name} {'same' if ok else 'DIFFERENT'}" + (f" (max rel diff {worst:.1e})" if isinstance(worst, float) and worst else (f" ({worst})" if isinstance(worst, str) else "")))
    print(f"{os.path.basename(d):32s} " + "; ".join(verdict))
