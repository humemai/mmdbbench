"""score.py STAGE_DIR REF TEST NOISE_FILE: score one stage (one pair, test against ref) into STAGE_DIR/result.json; prints the clean pairs of the primary figure.

Rounds where both arms finished. Figures: the p50 of every RESULT line of TraverseCost.java, plus the primary figure PRIMARY = per run the
geometric mean of the three SQL MATCH p50. Each figure goes to ab.py (round 0 dropped; noise, throttle, and temperature drops) with the part of
the noise log that covers the stage. The answer parts of the RESULT lines are compared between the arms.
"""

import glob
import json
import math
import os
import re
import subprocess
import sys

PRIMARY = "MATCH geomean3"
LINE = re.compile(r"^RESULT (.+?)\s+p50\s+([\d.]+) ms\s+(.*)$")
HERE = os.path.dirname(os.path.abspath(__file__))


def read_run(path):
    figs, answers = {}, {}
    with open(path, errors="replace") as fh:
        for ln in fh:
            m = LINE.match(ln.rstrip("\n"))
            if not m:
                continue
            name = m.group(1).strip()
            figs[name] = float(m.group(2))
            if name.startswith("SQL "):
                a = re.match(r"(answers ok|differs .*?\)|WRONG \d+)", m.group(3))
                answers[name] = a.group(1) if a else "?"
    match = [v for n, v in figs.items() if n.startswith("SQL MATCH")]
    if len(match) != 3 or min(match) <= 0:
        raise SystemExit(f"{path}: {len(match)} SQL MATCH figures, 3 expected")
    figs[PRIMARY] = math.exp(sum(map(math.log, match)) / 3)
    return figs, answers


def noise_part(noise, start, out):
    """the lines of the noise log from `start` on, read from the end of the file (the log holds weeks of samples)"""
    size = os.path.getsize(noise)
    back = 4 << 20
    with open(noise, "rb") as fh:
        while True:
            pos = max(0, size - back)
            fh.seek(pos)
            lines = fh.read().split(b"\n")
            if pos:
                lines = lines[1:]
            rows = []
            for ln in lines:
                try:
                    rows.append((json.loads(ln)["ts"], ln))
                except (ValueError, KeyError):
                    continue
            if pos == 0 or (rows and rows[0][0] < start):
                break
            back *= 4
    with open(out, "wb") as fh:
        fh.writelines(ln + b"\n" for ts, ln in rows if ts >= start)


def main(argv):
    d, ref, test, noise = argv
    runs = {}
    for arm in (ref, test):
        for meta in glob.glob(os.path.join(d, f"{arm}.*.meta")):
            txt = meta[:-5] + ".txt"
            if not os.path.exists(txt):
                continue
            k = int(meta.split(".")[-2])
            with open(meta) as fh:
                runs[(arm, k)] = (read_run(txt), json.load(fh))
    rounds = sorted(k for a, k in runs if a == ref and (test, k) in runs)
    if not rounds:
        raise SystemExit(f"{d}: no round with both arms")
    pd = os.path.join(d, "pair")
    os.makedirs(pd, exist_ok=True)
    part = os.path.join(pd, "noise.jsonl")
    noise_part(noise, min(runs[(a, k)][1]["t0"] for a in (ref, test) for k in rounds) - 60, part)
    names = sorted({n for a in (ref, test) for k in rounds for n in runs[(a, k)][0][0]})
    figures, log = {}, []
    for i, name in enumerate(names):
        path = os.path.join(pd, f"{i}.jsonl")
        with open(path, "w") as fh:
            for k in rounds:
                for arm, side in ((ref, "A"), (test, "B")):
                    figs, meta = runs[(arm, k)][0][0], runs[(arm, k)][1]
                    if name in figs:
                        fh.write(json.dumps({"round": k, "arm": side, "value": figs[name], **meta}) + "\n")
        res = subprocess.run([sys.executable, "-I", os.path.join(HERE, "ab.py"), path, "--noise", part], capture_output=True, text=True, check=False)
        if res.returncode:
            raise SystemExit(f"ab.py failed on {name}: {res.stderr[-800:]}")
        log += [f"== {name}", res.stdout.rstrip()]
        f = {"n": 0, "ratio": None, "lo": None, "hi": None, "weak": False}
        for ln in res.stdout.splitlines():
            m = re.match(r"clean pairs (\d+)", ln)
            if m:
                f["n"] = int(m.group(1))
            m = re.match(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", ln)
            if m:
                f["ratio"], f["lo"], f["hi"] = (float(m.group(j)) for j in (1, 2, 3))
            if ln.startswith("COLLISION:") or ln.startswith("VERDICT: WEAK"):
                f["weak"] = True
        figures[name] = f
    seen = {a: {} for a in (ref, test)}
    for a in (ref, test):
        for k in rounds:
            for n, v in runs[(a, k)][0][1].items():
                seen[a].setdefault(n, set()).add(v)
    differ = [f"{n}: {ref} {sorted(seen[ref].get(n, ()))}; {test} {sorted(seen[test].get(n, ()))}" for n in sorted(set(seen[ref]) | set(seen[test]))
              if seen[ref].get(n) != seen[test].get(n) or len(seen[ref].get(n, ())) > 1 or any(x.startswith(("WRONG", "?")) for x in seen[ref].get(n, ()))]
    with open(os.path.join(pd, "ab-verdicts.log"), "w") as fh:
        fh.write("\n".join(log) + "\n")
    result = {"ref": ref, "test": test, "rounds": len(rounds), "primary": figures[PRIMARY], "figures": figures, "answers_differ": differ}
    with open(os.path.join(d, "result.json.new"), "w") as fh:
        json.dump(result, fh, indent=1)
    os.replace(os.path.join(d, "result.json.new"), os.path.join(d, "result.json"))
    print(figures[PRIMARY]["n"])


if __name__ == "__main__":
    main(sys.argv[1:])
