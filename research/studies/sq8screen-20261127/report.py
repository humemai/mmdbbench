#!/usr/bin/env python3
"""report.py OUTDIR: the judge of tiervec#72 (PREREG.md, "Decision rule"). Reads OUTDIR/runs/*.txt and *.meta.json and writes OUTDIR/analysis.txt.
Standard library only. Exit 0 read, 3 WEAK (a cell with fewer than 5 clean pairs), 4 a run failed or is missing its result."""
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

DATASETS = {"sift128": {"dim": 128, "100k": ("sift128cos-100k", 100000), "1m": ("sift128cos-1m", 1000000)},
            "dbpedia768": {"dim": 768, "100k": ("real100k", 100000), "1m": ("real1m", 999000)}}
RUNTIMES = ("jvm", "native")
ARMS = {"fp32": "none", "sq8": "sq8"}
TARGETS = ("0.95", "0.99")
PAIRS = 5
BAR = 0.90
KV = re.compile(r"([\w-]+)=(\S+)")


def cells_of(phase: str) -> list[tuple[str, str, str]]:
    sizes = {"smoke": ("100k",), "main100k": ("100k",), "main1m": ("1m",)}[phase]
    cells = [(d, s, r) for d in DATASETS for s in sizes for r in RUNTIMES]
    return cells + [("dbpedia768", "1m", "native")] if phase == "smoke" else cells


def parse(path: Path) -> dict:
    d: dict = {"matched": {}, "search": {}, "mem": {}, "last": ""}
    for line in path.read_text(errors="replace").splitlines():
        if not line.strip():
            continue
        tag, _, rest = line.partition(" ")
        d["last"] = tag
        kv = dict(KV.findall(rest))
        if tag in ("CPU", "VECTORAPI", "JVM", "BENCH-SUMMARY"):
            d[tag] = line
        elif tag in ("PARAMS", "DATA", "BUILD"):
            d[tag] = kv
        elif tag == "MEMORY":
            d["mem"][rest.split(" ", 1)[0]] = kv
        elif tag == "MEMORY-INDEX":
            d["bytes"] = int(kv["searchBytes"])
        elif tag == "SEARCH" and kv.get("kind") == "unfiltered" and kv.get("ef") == "100":
            d["search"] = kv
        elif tag == "MATCHED":
            d["matched"][kv["target"]] = kv
    return d


def interval(values: list[float]) -> tuple[float, float, float]:
    """Median and its 95% percentile bootstrap interval (10,000 resamples, seed 1)."""
    rng = random.Random(1)
    meds = sorted(st.median(rng.choices(values, k=len(values))) for _ in range(10000))
    return st.median(values), meds[249], meds[9749]


def verdict(med: float, lo: float, hi: float) -> str:
    if med <= BAR + 1e-12 and hi < 1.0:
        return "SQ8 FASTER"
    if 1.0 / med <= BAR + 1e-12 and lo > 1.0:
        return "SQ8 SLOWER"
    return "NO SPEED CLAIM"


def main(out: Path) -> int:
    phase = (out / "phase.txt").read_text().strip()
    runs: dict = {}
    failed = []
    for meta_path in sorted((out / "runs").glob("*.meta.json")):
        meta = json.loads(meta_path.read_text())
        if meta["rc"] != 0 or meta["why"]:
            failed.append(f"{meta['name']}: rc {meta['rc']} {meta['why']}")
            continue
        meta["d"] = parse(out / "runs" / f"{meta['name']}.txt")
        runs[(meta["dataset"], meta["size"], meta["runtime"], meta["round"], meta["arm"])] = meta
    lines = [f"sq8screen analysis, label phase {phase}", f"failed runs: {'none' if not failed else len(failed)}"] + [f"  {x}" for x in failed]
    weak = False
    for ds, size, rt in cells_of(phase):
        rounds = sorted({k[3] for k in runs if k[:3] == (ds, size, rt)})
        pairs = [(runs[(ds, size, rt, n, "fp32")], runs[(ds, size, rt, n, "sq8")]) for n in rounds
                 if (ds, size, rt, n, "fp32") in runs and (ds, size, rt, n, "sq8") in runs]
        clean = [p for p in pairs if p[0]["clean"] and p[1]["clean"]]
        lines.append(f"== {ds} {size} {rt}: pairs {len(pairs)}, clean {len(clean)}")
        if phase == "smoke":
            for a, b in pairs:
                lines.append(f"   smoke wall_s fp32 {a['wall_s']:.0f} sq8 {b['wall_s']:.0f} clean {a['clean'] and b['clean']} (never a result)")
            if not pairs:
                lines.append("   smoke pair missing")
                weak = True
            continue
        if len(clean) < PAIRS:
            lines.append(f"   WEAK: fewer than {PAIRS} clean pairs, no verdict")
            weak = True
            continue
        for t in TARGETS:
            ok = [p for p in clean if all(x["d"]["matched"].get(t, {}).get("status") == "ok" for x in p)][:PAIRS]
            if len(ok) < PAIRS:
                seen = {arm: [p[i]["d"]["matched"].get(t, {}).get("status", "missing") for p in clean] for i, arm in enumerate(ARMS)}
                lines.append(f"   recall {t}: NOT JUDGED ({len(ok)} pairs with both arms ok; statuses {seen})")
                continue
            ratios = [float(b["d"]["matched"][t]["p50us"]) / float(a["d"]["matched"][t]["p50us"]) for a, b in ok]
            med, lo, hi = interval(ratios)
            p50 = [st.median(float(p[i]["d"]["matched"][t]["p50us"]) for p in ok) for i in (0, 1)]
            p99 = [st.median(float(p[i]["d"]["matched"][t]["p99us"]) for p in ok) for i in (0, 1)]
            lines.append(f"   recall {t}: {verdict(med, lo, hi)}  p50 sq8/fp32 {med:.3f} [{lo:.3f}, {hi:.3f}]  p50_us fp32 {p50[0]:.1f} sq8 {p50[1]:.1f}  p99_us fp32 {p99[0]:.1f} sq8 {p99[1]:.1f}")
        for i, arm in enumerate(ARMS):
            ds_ = [p[i]["d"] for p in clean[:PAIRS]]
            lines.append(f"   {arm} (no verdict): recall@ef100 {st.median(float(d['search']['recall']) for d in ds_):.4f}"
                         f" bytes_held {st.median(d['bytes'] for d in ds_):.0f}"
                         f" rss_after_build_mib {st.median(float(d['mem']['afterBuild']['rssMB']) for d in ds_):.0f}"
                         f" rss_peak_mib {st.median(float(d['mem']['end']['rssPeakMB']) for d in ds_):.0f}"
                         f" build_s {st.median(float(d['BUILD']['settledSeconds']) for d in ds_):.1f}")
    code = 4 if failed else (3 if weak else 0)
    lines.append(f"exit {code} ({ {0: 'read', 3: 'WEAK', 4: 'a run failed'}[code] })")
    text = "\n".join(lines) + "\n"
    (out / "analysis.txt").write_text(text)
    print(text, end="")
    return code


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: report.py OUTDIR")
    sys.exit(main(Path(sys.argv[1])))
