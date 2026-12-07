"""facts.py: the figures of README section 7, generated from the PINNED files of repros/export-import-20261111 (read only, no engine). Stdlib only:
python -I facts.py    prints two markdown tables and the lines of the eix score files that mention R3, R6 and R7."""
import collections
import glob
import json
import os

B = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111"


def st(sc):
    ks = [k for k in sc if k != "__error__"]
    return len(ks), sum(len(sc[k].get("props", [])) for k in ks), sum(len(sc[k].get("indexes", [])) for k in ks)


print("| OUT of the eix study | wheel | R3 comparisons (source vs import) | vacuous (no property and no index on either side) | non-empty | properties / index definitions in the source descriptions |")
print("|---|---|---:|---:|---:|---|")
for out in ("out-native-10000", "out-jvm-10000", "out-native-100000", "out-jvm-100000", "out-native-ctl-50000", "out-jvm-ctl-50000"):
    pairs = vac = 0
    tot = [0, 0, 0]
    for s in sorted(glob.glob("%s/%s/digests/*-r[0-9]-src.json" % (B, out))):
        i = s.replace("-src.json", "-imp.json")
        if not os.path.exists(i):
            continue
        a, b = json.load(open(s))["schema"], json.load(open(i))["schema"]
        sa, sb = st(a), st(b)
        pairs += 1
        tot = [x + y for x, y in zip(tot, sa)]
        vac += 1 if (sa[1] == 0 and sa[2] == 0 and sb[1] == 0 and sb[2] == 0) else 0
    print("| `%s` | %s | %d | %d | %d | %d / %d (types counted: %d) |" % (out, out.split("-")[1], pairs, vac, pairs - vac, tot[1], tot[2], tot[0]))
print()
print("| OUT | digest of | files | digested properties per file (min to max) | smallest non-null count of `p_id` | files with every `p_id` non-null count equal to the size |")
print("|---|---|---:|---|---:|---:|")
for out, size in (("out-native-10000", 10000), ("out-jvm-10000", 10000), ("out-native-100000", 100000), ("out-jvm-100000", 100000)):
    for which in ("src", "imp", "rst", "src_prop", "src_cnt"):
        fs = sorted(glob.glob("%s/%s/digests/*-r[0-9]-%s.json" % (B, out, which)))
        if not fs:
            continue
        npr, nn = [], []
        for f in fs:
            d = json.load(open(f))
            npr.append(len(d["props"]))
            nn.append(min(v[1] for k, v in d["props"].items() if k.endswith(".p_id")))
        print("| `%s` | %s | %d | %d to %d | %d | %d |" % (out, which, len(fs), min(npr), max(npr), min(nn), sum(1 for x in nn if x == size)))
print()
for f in ("score-10000.txt", "score-100000.txt", "score-ctl-50000.txt"):
    L = open(B + "/" + f).read().splitlines()
    n = collections.Counter(l.split(" ")[0] + " " + l.split(" ")[1] for l in L if l.split(" ")[0] in ("PASS", "FAIL", "INVALID"))
    print("%s: PASS R3 %d, PASS R6 %d, PASS R7 %d, FAIL R7 %d; last line: %s" % (f, n["PASS R3"], n["PASS R6"], n["PASS R7"], n["FAIL R7"], L[-1][:150]))

# ---- the estimate of README section 8 (ESTIMATE, not a measurement): eix rep-1 sums of gen + export:sql + import (total_s of the processes, digests left out) at 100,000
# vertices, plus the vector index build scaled from the profile study's 10,000-vertex smoke (mkidx mk1) by a factor of 10 (about linear) to 30 (a superlinear graph
# build), for the 2 vector cells, plus 6 cells x 8 extra processes (4 schema reads, 2 mutations... counted as 8) at 4 s (native) or 6 s (JVM), plus 60 s of directory copies.
P = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-profile-20261112"
print()
for w, start in (("native", 4), ("jvm", 6)):
    rows = [json.loads(l) for l in open("%s/out-%s-100000/rows.jsonl" % (B, w))]
    base = sum((r.get("total_s") or 0) for r in rows if r.get("rep") == 1 and r.get("ok") and (r["phase"] in ("gen", "import") or (r["phase"] == "export" and r.get("api") == "sql")))
    mk = [json.loads(l).get("wall_s") for l in open("%s/out-smoke-%s/rows.jsonl" % (P, w)) if json.loads(l).get("phase") == "mkidx" and json.loads(l).get("tag") == "mk1"][0]
    lo = base + 2 * 10 * mk + 6 * 8 * start + 60
    hi = base + 2 * 30 * mk + 6 * 8 * start + 60
    print("%s at 100,000 vertices: eix rep-1 gen+export+import %.0f s, vector index build at 10,000 vertices %.1f s, estimate %.0f to %.0f s (%.0f to %.0f min)" % (w, base, mk, lo, hi, lo / 60, hi / 60))
