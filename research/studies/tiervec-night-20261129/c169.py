import re, pathlib
t = pathlib.Path("vk169-analysis.txt").read_text()
m = re.search(r"runs (\d+), failed (\d+), unclean by the throttle rule (\d+)", t)
runs, failed, unclean = map(int, m.groups())
rows = {}
for line in t.splitlines():
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    if len(c) == 10 and c[0] in ("j21", "j25"):
        rows[(c[0], c[1])] = {"A": c[3], "B": c[4], "ratio": c[5], "aa": c[7], "verdict": c[8]}
assert len(rows) == 14, len(rows)
counts = {v: sum(r["verdict"] == v for r in rows.values()) for v in ("COST", "AT THE MARGIN", "WITHIN", "WEAK", "INVALID")}
assert counts["WEAK"] == counts["INVALID"] == 0 and "STUDY VALID" in t
names = {"search": "search p50, 20,000 rows", "dot128": "`dot`, 128", "l2128": "`l2`, 128", "dotq8128": "`dotQ8`, 128", "dot768": "`dot`, 768", "l2768": "`l2`, 768", "dotq8768": "`dotQ8`, 768"}
def tab(figs):
    out = ["| Figure | JDK | Before #105 | With #105 | With / before [95% interval] | Verdict |", "| --- | --- | ---: | ---: | --- | --- |"]
    for f in figs:
        for j in ("j21", "j25"):
            r = rows[(j, f)]
            out.append(f"| {names[f]} | {j[1:]} | {r['A'].replace('us', 'µs')} | {r['B'].replace('us', 'µs')} | {r['ratio']} | {r['verdict']} |")
    return "\n".join(out)
s21, s25 = (float(rows[(j, "search")]["ratio"].split()[0]) for j in ("j21", "j25"))
body = f"""The fixed lane-sum order of #105 costs search speed: the median search takes {round((s21 - 1) * 100, 1)}% longer on JDK 21 and {round((s25 - 1) * 100, 1)}% longer on JDK 25. The study under the rules above is valid: all 14 figures were read ({counts['COST']} COST, {counts['AT THE MARGIN']} AT THE MARGIN, {counts['WITHIN']} WITHIN), with {runs} runs, {failed} failed, and {unclean} unclean.

{tab(['search', 'dot128', 'l2128', 'dotq8128', 'dot768', 'l2768', 'dotq8768'])}

Above 1 means the fixed order is slower. The number after a kernel is the vector dimension. Search used 128 dimensions. Recall was the same.

What I will do next: try a cheaper order that is still fixed (adding the lanes in halves, step by step), check that results stay bitwise equal across JIT tiers, and time it against the code before #105 under rules posted first. I will decide about the next release from that result.
"""
assert ", " not in body
pathlib.Path("c169.md").write_text(body)
print(body)
