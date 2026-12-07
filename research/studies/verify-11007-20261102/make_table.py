"""Builds the #11007 confirmation table from verify-11007's ab-verdicts.log files (both JDKs), numbers read, never typed."""
import re, sys
base = sys.argv[1]
def parse(path):
    out, cur = {}, None
    for line in open(path, errors="replace"):
        m = re.match(r"== \('(.*)', (\d+), '(\w+)'\)", line.strip())
        if m:
            cur = (m.group(1), int(m.group(2))); out[cur] = {}; continue
        if cur is None: continue
        m = re.match(r"clean pairs (\d+)", line.strip())
        if m: out[cur]["n"] = int(m.group(1))
        m = re.match(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", line.strip())
        if m: out[cur]["r"] = m.groups()
        m = re.match(r"VERDICT: (.*)", line.strip())
        if m: out[cur]["v"] = m.group(1)
    return out
rows = {}
for jdk in ("21", "25"):
    for wl in ("gavlsqbshape", "traversecost"):
        for k, v in parse(f"{base}/ab-jdk{jdk}/{wl}-jdk{jdk}/ab-verdicts.log").items():
            rows.setdefault((wl, k), {})[jdk] = v
def name(wl, k):
    lab, i = k
    if wl == "gavlsqbshape":
        shape = re.match(r"TIME (gav\+msg|gav) (\w+)", lab)
        sh = shape.group(2).replace("<N>", "")
        return f"{sh}, plain Cypher (no view)" if i == 0 else f"{sh}, through the view ({shape.group(1)})"   # the nogav figure is one measurement printed on both lines
    return re.sub(r"<N>", "N", lab.split(" p<N>")[0].replace("RESULT ", ""))
print("| figure (B/A, lower is better) | JDK 21 | JDK 25 |\n|---|---|---|")
seen = {}
for (wl, k), per in sorted(rows.items(), key=lambda x: (x[0][0], x[0][1])):
    nm = name(wl, k)
    if nm in seen:
        assert seen[nm] == per, ("duplicate figure name with different values", nm)
        continue
    seen[nm] = per
    cells = []
    for jdk in ("21", "25"):
        v = per.get(jdk, {})
        cells.append(f"{v['r'][0]} [{v['r'][1]}, {v['r'][2]}], {v['n']} pairs" if "r" in v else "n/a")
    print(f"| {nm} | {cells[0]} | {cells[1]} |")
