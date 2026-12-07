"""Median over reps per JDK, shape, and cell of the rough screen, and the ratio to 'par'. Used only to choose a shape."""
import re
import statistics
import sys

v = {}
for line in open(sys.argv[1]):
    m = re.match(r"jdk(\d+) rep\d+ (\S+)\s+(.*)", line)
    if not m:
        continue
    for k, x in re.findall(r"(\w+_\d+)=([0-9.]+)\(", m[3]):
        v.setdefault((m[1], m[2], k), []).append(float(x))
shapes = list(dict.fromkeys(s for _, s, _ in v))
cells = ["dot_128", "l2_128", "dotq8_128", "dot_768", "l2_768", "dotq8_768"]
for jv in ("21", "25"):
    print(f"jdk{jv}: median ratio to par (n reps {len(v[(jv, 'par', 'dot_128')])})")
    for s in shapes:
        r = [statistics.median(v[(jv, s, c)]) / statistics.median(v[(jv, "par", c)]) for c in cells]
        print(f"  {s:11s} " + " ".join(f"{c}={x:.3f}" for c, x in zip(cells, r)))
