"""adb13766-fix: analysis.txt of one run_ab.sh output folder.

Usage: summarize.py OUT_DIR WANT
Reads OUT_DIR/traversecost-jdk*/{ba,za}/ab-verdicts.log (tools/ab.py output, parsed with the sweep's score.py), prints one
table per JDK (figure, B/A, Z/A: median of per-round ratios, 95% bootstrap interval, clean pairs) and an outcome line.
Above 1 = slower than A. The three SQL MATCH figures are the claim of ArcadeData/arcadedb#13766; the rest are controls.
"""

import glob
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("score", os.path.join(HERE, "score.py"))
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def short(name):
    m = re.match(r"\('RESULT (.*?) p<N>", name)
    return m.group(1) if m else name[:60]


def cell(f):
    if f is None or f["ratio"] is None:
        return f"no data ({f['n'] if f else 0} pairs)"
    flag = " WEAK-LINE" if f["weak"] else ""
    return f"{f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] n={f['n']}{flag}"


def main(out, want):
    env = {}
    path = os.path.join(HERE, "config.env")
    for line in open(path) if os.path.exists(path) else []:
        m = re.match(r"(K_[A-Z0-9_]+)=(.*)$", line.strip())
        if m:
            env[m.group(1)] = m.group(2).strip('"')
    print(f"adb13766-fix analysis of {out}")
    print(f"A {env.get('K_A_FULL', '?')[:10]} (upstream main), B {env.get('K_B_FULL', '?')[:10]} (fix branch head), Z = A (the A/A arm).")
    print("Ratio = median of per-round ratios with a bootstrap 95% interval and the clean pairs (tools/ab.py); above 1 = slower than A.")
    claim, aa, short_pairs, weak_lines = [], [], 0, 0
    for d in sorted(glob.glob(os.path.join(out, "traversecost-jdk*"))):
        jdk = d.rsplit("jdk", 1)[1]
        ba = {f["name"]: f for f in score.parse(os.path.join(d, "ba", "ab-verdicts.log"))}
        za = {f["name"]: f for f in score.parse(os.path.join(d, "za", "ab-verdicts.log"))}
        print(f"\nJDK {jdk}")
        print(f"{'figure':<34} | {'B/A':<34} | Z/A")
        for name in sorted(set(ba) | set(za), key=lambda n: (not short(n).startswith("SQL MATCH"), short(n))):
            b, z = ba.get(name), za.get(name)
            print(f"{short(name):<34} | {cell(b):<34} | {cell(z)}")
            for f in (b, z):
                if f is None or f["n"] < want:
                    short_pairs += 1
                elif f["weak"]:
                    weak_lines += 1
            if z is not None and z["ratio"] is not None:
                aa.append(z["lo"] <= 1.0 <= z["hi"])
            if short(name).startswith("SQL MATCH") and b is not None and b["ratio"] is not None:
                claim.append((jdk, short(name), b))
    faster = sum(1 for _, _, b in claim if b["hi"] < 1.0)
    slower = sum(1 for _, _, b in claim if b["lo"] > 1.0)
    status = "WEAK (rerun before quoting)" if short_pairs or weak_lines or not claim else "reportable"
    ratios = "; ".join(f"jdk{j} {n} {b['ratio']:.3f} [{b['lo']:.3f}, {b['hi']:.3f}]" for j, n, b in claim)
    print(f"\noutcome: {status}; SQL MATCH B/A: {ratios or 'none'}; B faster (interval below 1) on {faster} of {len(claim)}, "
          f"slower on {slower}; A/A intervals containing 1: {sum(aa)} of {len(aa)}; figures short of {want} clean pairs: {short_pairs}, "
          f"with a COLLISION/WEAK line: {weak_lines}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
