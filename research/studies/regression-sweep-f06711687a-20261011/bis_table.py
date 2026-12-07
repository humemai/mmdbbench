#!/usr/bin/env python3
"""bis_table.py: per bisect step (A = O 89100cb279, B = the named build) the median ratio B/A and 95% interval of selected figures, copied from ab/bis-*/ab-verdicts.log."""
import re, glob, os
S = os.path.dirname(os.path.abspath(__file__))
sel = [("sql count a = <N>", "SQL point count, steady state (CypherIndexedCount)", "bis-sql-cic"), ("cypher count a = <N> median", "Cypher point count, steady state", "bis-sql-cic"),
       ("sql count a = <N> calls", "SQL point count, cold: calls 6-20 p50 (ColdIndexedCypher, position 0)", "bis-cold"), ("cypher count a = <N> calls", "Cypher point count, cold: calls 6-20 p50", "bis-cold")]
print("| step | figure | clean pairs | median ratio B/A | 95% interval | verdict |"); print("|---|---|---|---|---|---|")
order = {"77588b8dc6":"40","3f2b05217d":"65","11f2d4e5d1":"71","2384a46e52":"77","2b0a7a636f":"27","dcc1e83f42":"28"}
for d in sorted(glob.glob(S + "/ab/bis-*"), key=lambda p: (os.path.basename(p).split("-")[1], int(order.get(os.path.basename(p).split("-")[-2], "0")))):
    name = os.path.basename(d)
    for f in re.split(r"^== ", open(d + "/ab-verdicts.log").read(), flags=re.M)[1:]:
        k = f.splitlines()[0]
        for pat, label, pre in sel:
            if name.startswith(pre) and pat in k and ("calls" in pat) == ("calls" in k) and "#0', 0," in k.replace(") #0", "') #0") or (name.startswith(pre) and pat in k and ("calls" in pat) == ("calls" in k) and k.rstrip().endswith("0, 'us')")):
                m = re.search(r"clean pairs (\d+)", f); r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", f); v = re.search(r"VERDICT: (.*)", f)
                if r: print(f"| O vs {name.split('-')[-2]} (log line {order.get(name.split('-')[-2],'?')}) | {label} | {m.group(1)} | {r.group(1)} | [{r.group(2)}, {r.group(3)}] | {v.group(1)} |")
                break
