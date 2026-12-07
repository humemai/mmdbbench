"""Every figure of the prose of body.md must appear in a table row of body.md (or in s28.txt of the worktree for the S28 figures)."""
import sys
from pathlib import Path
body = Path(sys.argv[1]).read_text()
rows = "\n".join(l for l in body.splitlines() if l.startswith("|"))
s28 = "\n".join(l for l in (Path(sys.argv[2]) / "results/297/s28.txt").read_text().splitlines() if l.startswith("| a10k, generated"))
want = ["| 901 | 145 |", "1.00", "1.09", "1.56", "1.32", "1.86", "2.83", "1.10", "0.95", "1.33", "1.54", "1.52", "1.64", "1.78", "20.76", "20.87", "17.15", "143.8", "17.74", "203.6", "84.6", "80.2", "0.980", "0.992", "153.2", "135.0", "140.4", "| 329 | -10 |"]
bad = [w for w in want if w not in rows]
for w in ("0.0005", "0.0015", "0.2055", "0.2097", "| 21 |", "| 49 |"):
    if w not in s28:
        bad.append("s28:" + w)
lo, hi = body.split(" times as often under `INSERT` in every band")[0].rsplit("lost ", 1)[1].split(" to ")
assert 1.0 < float(lo) < float(hi), (lo, hi)
d = [float(l.split("|")[3].split(",")[2]) for l in rows.splitlines() if l.startswith("| step 1 | ") or l.startswith("| S29 | ") or l.startswith("| S30 | ") if l.count(",") >= 6 and "+" in l or "-0." in l and l.count("|") == 6]
d = [x for x in d]
print("ef10 differences", d, "beyond -0.005:", sum(1 for x in d if x < -0.005), "min", min(d), "max", max(d))
for ch in ("\u2014", "\u2013", "{{"):
    if ch in body:
        bad.append("char " + repr(ch))
import re
for w in re.findall(r"\b(?:we|We|our|Our|us)\b", body):
    bad.append("word " + w)
print("BAD", bad) if bad else print("CHECK OK", len(body), "chars")
sys.exit(1 if bad else 0)
