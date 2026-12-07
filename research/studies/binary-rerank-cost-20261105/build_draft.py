"""build_draft.py: fill ISSUE-DRAFT.tmpl.md from the study's generated files, so no figure is typed.
Reads jvgap-official.md (dbpedia section) and java-layer/jfr-jvgap-20261105/summary.md, and BinaryRerankCost.java; writes ISSUE-DRAFT.md.
Run: uv run --no-project python -I build_draft.py   (from this folder)"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "vector-quant-screen-20261025"
official = (STUDY / "jvgap-official.md").read_text().split("## dbpedia-openai3-1536-100000")[1].split("## Verdicts")[0]
summary = (STUDY / "java-layer/jfr-jvgap-20261105/summary.md").read_text()


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def row(text, *starts):
    hits = [cells(l) for l in text.splitlines() if l.startswith("|") and all(s in l for s in starts)]
    assert len(hits) == 1, (starts, len(hits))
    return hits[0]


# calibrated settings: | arm | ef | rerank | recall@10 | effective walk width |
settings = [row(official, f"| {a} |", "0.9") for a in ("jv-BQ", "ad-BINARY")]
settings = [r for r in settings if len(r) == 5]
assert len(settings) == 2
t_settings = "| arm | efSearch | rerank | recall@10 | walk beam |\n|---|---:|---:|---:|---:|\n" + "\n".join(
    "| " + " | ".join(r) + " |" for r in settings)

# ratio rows: | fig | pair | role | A median | B median | clean pairs | ratio [CI] |
rr = {f: row(official, f"| {f} | ad-BINARY / jv-BQ") for f in ("lat50", "lat95", "lat99")}
t_ratio = "| figure | jvector BQ | ArcadeDB `BINARY` | clean pairs | ArcadeDB / jvector, 95% interval |\n|---|---:|---:|---:|---:|\n" + "\n".join(
    f"| p{f[3:]} latency | {r[3]} | {r[4]} | {r[5]} | {r[6]} |" for f, r in rr.items())
m = re.match(r"([\d.]+) \[([\d.]+), ([\d.]+)\]", rr["lat50"][6])
ratio, lo, hi = m.groups()
ad_p50, jv_p50 = rr["lat50"][4], rr["lat50"][3]
ad_us, jv_us = float(ad_p50.split()[0]), float(jv_p50.split()[0])
aa = re.match(r"[\d.]+ \[[\d.]+, [\d.]+\]", row(official, "| lat50 | ad-NONE-AA / ad-NONE")[6]).group(0)
none_ratio = re.match(r"[\d.]+", row(official, "| lat50 | ad-NONE / jv-FP32")[6]).group(0)

# JFR rows: | part | arm | samples | share | est us |
jfr = [cells(l) for l in summary.splitlines() if l.startswith("|") and ("ad-BINARY" in l or "jv-BQ" in l) and "estimate" not in l]
assert len(jfr) == 8, len(jfr)
t_jfr = "| part of the search call | arm | JFR samples | share of the search call | estimate, us per query |\n|---|---|---:|---:|---:|\n" + "\n".join(
    "| " + " | ".join(r) + " |" for r in jfr)


def est(part, arm):
    return int(row(summary, part, f"| {arm} |")[4])


read_us = est("read the record's vector", "ad-BINARY")
cos_us = est("cosine on full vectors", "jv-BQ")
rerank_diff = est("rerank on full vectors", "ad-BINARY") - est("rerank on full vectors", "jv-BQ")
walk_diff = est("graph walk without rerank", "ad-BINARY") - est("graph walk without rerank", "jv-BQ")
gap = round(ad_us - jv_us)
src = (HERE / "BinaryRerankCost.java").read_text().rstrip("\n")
k, ef, rerank = 10, 20, 10
assert (int(settings[1][1]), int(settings[1][2])) == (ef, rerank)
pool = max(k * rerank, ef)



def repro(jdk):
    """A, B, C p50 and C / A from out-jdk<N>.txt (the timed run of run.sh); the A line shares its line with a log line, so search, not match."""
    t = (HERE / f"out-jdk{jdk}.txt").read_text()
    got = {}
    for case in "ABC":
        m = re.search(r"(?:^|\))" + case + r" ([^\n]*?): p50 ([\d.]+) us, mean ([\d.]+) us, p99 ([\d.]+) us \((\d+) timings\)", t, flags=re.M)
        assert m, (jdk, case)
        got[case] = m.groups()
    ca = re.search(r"^C / A at p50 = ([\d.]+)$", t, flags=re.M).group(1)
    return got, ca


r21, r25 = repro(21), repro(25)
assert [g[0] for g in r21[0].values()] == [g[0] for g in r25[0].values()]
t_repro = ("Timed run of the repro: 100,000 seeded random unit vectors of 1536 dimensions (a timing fixture, so recall is not the point), "
           "CI jars of `614090f38f`, `-Xmx5g`, cores 6 and 7 of a laptop, nothing else timed on them. Same settings as above.\n\n"
           "| case | p50 JDK 21 | p50 JDK 25 | p99 JDK 21 | p99 JDK 25 | timings |\n|---|---|---|---|---|---|\n")
for case in "ABC":
    a, b = r21[0][case], r25[0][case]
    t_repro += f"| {case}: {a[0]} | {a[1]} us | {b[1]} us | {a[3]} us | {b[3]} us | {a[4]} |\n"
t_repro += (f"\nReading the {pool} candidate records alone (C) is {r21[1]} (JDK 21) and {r25[1]} (JDK 25) of the whole query (A) at p50. "
            "In the profile above the read path inside the search, with deserialization and the conversion to a float array, took a larger share; "
            "C measures only `lookupByRID` and `get` in a tight loop. B is not a no-rerank baseline: with rerank 0 the engine still fetches `max(k, ef)` candidates, and the walk is narrower too.")

vals = {"POOL": pool, "READ_US": read_us, "AD_P50": round(ad_us), "RATIO": ratio, "LO": lo, "HI": hi, "RERANK_DIFF": rerank_diff,
        "GAP": gap, "WALK_DIFF": walk_diff, "COS_US": cos_us, "AA": aa, "NONE_RATIO": none_ratio, "TABLE_SETTINGS": t_settings,
        "TABLE_RATIO": t_ratio, "TABLE_JFR": t_jfr, "SOURCE": src, "REPRO_RESULTS": t_repro}
text = (HERE / "ISSUE-DRAFT.tmpl.md").read_text()
for key, v in vals.items():
    text = text.replace("{{" + key + "}}", str(v))
assert "{{" not in text, re.findall(r"\{\{\w+\}\}", text)
assert ", " not in text.replace(src, "")
(HERE / "ISSUE-DRAFT.md").write_text(text)
print("wrote ISSUE-DRAFT.md", {k_: v for k_, v in vals.items() if not k_.startswith(("TABLE", "SOURCE"))})
