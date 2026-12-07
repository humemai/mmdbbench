"""Digest of the official-driver-protocol-20261107 rerun v2 (decisions #267): the two valid legs ab-native-r2 and ab-jvm-r2.

Generated, never typed: every number below is parsed from the legs' ab-score.md (the study's own scorer output). Run:
    uv run --no-project python -I research/official-driver-protocol-digest-20261108.py > research/official-driver-protocol-digest-20261108.md
Rule of the study: repros/official-driver-protocol-20261107/README.md (verdict rule 3, validity rule 4). The first run (ab-native, INVALID) is not used.
"""
import re
import sys

STUDY = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/official-driver-protocol-20261107"
LEGS = [("native", "ab-native-r2"), ("jvm", "ab-jvm-r2")]
ROW = re.compile(r"^\| (\w) -> (\w) \| ([\w.\-]+) \| (\w+) \| ([\w.]+) \| (\d+) \| ([\d.]+) \| \[([\d.]+), ([\d.]+)\] \|$")


def load(leg):
    text = open("%s/%s/ab-score.md" % (STUDY, leg)).read()
    head = {"runs": re.search(r"^RUNS: (.*)$", text, re.M).group(1), "verdict": re.search(r"^VERDICT \(X vs L\): (.*)$", text, re.M).group(1)}
    rows = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            a, b, role, metric, op, n, med, lo, hi = m.groups()
            rows[(a, b, metric, op)] = (role, int(n), float(med), float(lo), float(hi))
    return head, rows


def cell(r):
    return "-" if r is None else "%.2f [%.2f, %.2f]" % (r[2], r[3], r[4])


data = {u: load(leg) for u, leg in LEGS}
print("# Official driver protocol study, rerun v2: digest (generated)\n")
print("Generated from the two ab-score.md files by `research/official-driver-protocol-digest-20261108.py`; do not edit by hand. Ratio B/A, above 1 means B is slower. X is `arcadedb-driver` 0.4.0 (sync, httpx), L the lean `http.client` client on the same HTTP protocol, O driver 0.2.0, G `arcadedb-driver-grpc` 0.4.0. 95% confidence interval of the median of the paired ratios.\n")
print("## Validity (rule 4) and verdict (rule 3)\n")
print("| unit | runs line | verdict line |\n|---|---|---|")
for u, _ in LEGS:
    h, _r = data[u]
    print("| %s | %s | %s |" % (u, h["runs"], h["verdict"]))
ctrl = {u: [v for k, v in data[u][1].items() if k[0] == "X" and k[1] == "Z" and k[2] == "p50_us"] for u, _ in LEGS}
print("\nA/A control (X against a second copy of X, called Z), p50, all ops: %s." % "; ".join(
    "%s: lowest median %.3f, highest %.3f, lowest clean pairs %d" % (u, min(r[2] for r in ctrl[u]), max(r[2] for r in ctrl[u]), min(r[1] for r in ctrl[u])) for u, _ in LEGS))
ops = sorted({k[3] for u, _ in LEGS for k in data[u][1] if k[0] == "L" and k[1] == "X" and k[2] == "p50_us"})
for title, pair, metric in (("Ratio X/L (the gating pair), p50 latency", ("L", "X"), "p50_us"), ("Ratio X/L, CPU time per call", ("L", "X"), "cpu_us"),
                            ("Ratio X/L, p99 latency", ("L", "X"), "p99_us"), ("Ratio X/O, p50 (O is driver 0.2.0, the old pin; below 1 means 0.4.0 is FASTER than 0.2.0)", ("O", "X"), "p50_us"),
                            ("Ratio G/L, p50 (G is the gRPC driver; above 1 means gRPC is SLOWER than the lean HTTP client: does gRPC pay for any call kind)", ("L", "G"), "p50_us")):
    print("\n## %s\n" % title)
    print("| op | native | jvm |\n|---|---|---|")
    for op in sorted({k[3] for u, _ in LEGS for k in data[u][1] if k[0] == pair[0] and k[1] == pair[1] and k[2] == metric}):
        print("| %s | %s | %s |" % (op, cell(data["native"][1].get(pair + (metric, op))), cell(data["jvm"][1].get(pair + (metric, op)))))
sys.stdout.flush()
