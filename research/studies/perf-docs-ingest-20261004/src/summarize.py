"""Medians and spreads of every balanced-profile output in out/ (the power-saver set is in out/power-saver/)."""
import collections
import glob
import re
import statistics as st


def parse(f):
    d = collections.defaultdict(list)
    for line in open(f):
        m = re.match(r"RESULT rep \d+ (\S+)\s+([\d.]+) s", line)
        if m:
            d[m.group(1)].append(float(m.group(2)))
        m = re.match(r"INDEX\s+rep \d+ (\S+)\s+([\d.]+) s", line)
        if m:
            d["INDEX:" + m.group(1)].append(float(m.group(2)))
    return d


for f in sorted(glob.glob("out/cost-*.txt") + glob.glob("out/bisect-*.txt") + glob.glob("out/sqlite-*.txt")
                + glob.glob("out/jsonfill-*.txt") + glob.glob("out/index-*.txt")):
    print("==", f, "|", open(f).readline().strip())
    for k, v in parse(f).items():
        print(f"   {k:18s} med {st.median(v):6.2f}  [{min(v):.2f}-{max(v):.2f}] n={len(v)}")
for f in ["out/py_lane_pin_vs_fixed.txt", "out/py_split-b22b5e9954.txt", "out/py_feed-b22b5e9954.txt"]:
    d = collections.defaultdict(list)
    extra = collections.defaultdict(list)
    eng = None
    for line in open(f):
        m = re.match(r"engine build ([0-9a-f]{10})", line)
        if m:
            eng = m.group(1)
        m = re.match(r"RESULT rep \d+ (\S+)\s+([\d.]+) s.*?(insert_many_s\s+([\d.]+))?$", line.strip())
        if m:
            key = (m.group(1) + "@" + eng) if "py_lane" in f else m.group(1)
            d[key].append(float(m.group(2)))
            if m.group(4):
                extra[key].append(float(m.group(4)))
    print("==", f, "|", open(f).readline().strip())
    for k, v in d.items():
        e = f"  insert_many med {st.median(extra[k]):.2f} [{min(extra[k]):.2f}-{max(extra[k]):.2f}]" if extra[k] else ""
        print(f"   {k:28s} med {st.median(v):6.2f}  [{min(v):.2f}-{max(v):.2f}] n={len(v)}{e}")
