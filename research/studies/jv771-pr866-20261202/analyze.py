#!/usr/bin/env python3
"""analyze.py PHASE OUTDIR: the figures of the jv771-pr866 study from its finished units, by the rules of README.md. Pair rules, ratio and
interval are ab.py's (a copy of the lab's tools/ab.py, covered by SHA256SUMS); this file builds its rows, applies the rule table and
writes OUTDIR/analysis.txt. Exit 0 every figure read, 3 a figure not read (smoke and dry: 0 when every run passed its checks)."""
import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WLS = ("b128", "jmh", "b768")
JMH_FIGURES = [f"{b}-{d}" for b in ("dotProduct", "squareL2") for d in (128, 768, 1536)]
# figure: (workload, key in the run's values, higher is better, search figure)
FIGURES = {
    "build 128-d (s)": ("b128", "build_s", False, False),
    "search p50 128-d (us)": ("b128", "p50_us", False, True),
    "search QPS 128-d, 2 threads": ("b128", "qps", True, True),
    "build 768-d (s)": ("b768", "build_s", False, False),
    "search p50 768-d (us)": ("b768", "p50_us", False, True),
    "search QPS 768-d, 2 threads": ("b768", "qps", True, True),
    **{f"JMH {f} (ns/call)": ("jmh", f, False, False) for f in JMH_FIGURES},
}
PRIMARY = [f for f, v in FIGURES.items() if v[0] != "jmh"]
# comparison: (numerator arm, denominator arm); every ratio is time-like (above 1 = the numerator arm is slower)
COMPARISONS = {
    "claim: PR 866 native / main Panama": ("B", "A"),
    "change: PR 866 native / main native": ("B", "C"),
    "reference: main native / main Panama": ("C", "A"),
    "control: main Panama again / main Panama": ("Z", "A"),
}
CLAIM, CHANGE, REFERENCE, CONTROL = COMPARISONS
FASTER_BELOW, SLOWER_ABOVE = 0.95, 1.05
AA_WITHIN = (0.97, 1.03)
RECALL_DIFF_MAX = 0.005
NOISE = Path.home() / "build-scratch" / "laptop_noise.jsonl"
OWNER_GROUP, FOREIGN_MAX = "P0-3", 0.5


def load(out: Path) -> dict:
    """{workload: {(round, arm): meta}} of the finished units."""
    got: dict = {w: {} for w in WLS}
    for marker in sorted((out / "units").glob("*.done")):
        u = json.loads(marker.read_text())
        for name in u["runs"]:
            meta = json.loads((out / "runs" / f"{name}.meta.json").read_text())
            got[u["wl"]][(u["round"], meta["arm"])] = meta
    return got


def noisy_here(s: dict) -> bool:
    """The sampler's own noisy rule without the owner's cores 0-3, where the editor and browser are confined during timed runs: camera or
    microphone open, a sleep, or more than half a core of foreign CPU on any other core group."""
    other = any(v > FOREIGN_MAX for g, v in (s.get("foreign") or {}).items() if g != OWNER_GROUP)
    return bool(s.get("camera")) or (s.get("slept_s") or 0) > 1.0 or other


def noise_window(out: Path, runs: dict) -> Path | None:
    """The samples of the laptop's noise log around this study (the log holds weeks), kept beside the results, with `noisy` set by
    noisy_here and the sampler's flag kept as `noisy_sampler`."""
    metas = [m for w in runs.values() for m in w.values()]
    if not metas or not NOISE.is_file():
        return None
    lo, hi = min(m["t0"] for m in metas) - 60, max(m["t1"] for m in metas) + 60
    target = out / "noise-window.jsonl"
    stamp = re.compile(r'^\{"ts": ([0-9.]+)')
    with open(NOISE, errors="replace") as src, open(target, "w") as dst:
        for line in src:
            m = stamp.match(line)
            if m and lo <= float(m.group(1)) <= hi and line.rstrip().endswith("}"):
                sample = json.loads(line)
                sample["noisy_sampler"], sample["noisy"] = sample.get("noisy"), noisy_here(sample)
                dst.write(json.dumps(sample) + "\n")
    return target


def score(out: Path, runs: dict, figure: str, comparison: str, noise: Path | None) -> dict:
    wl, key, higher, _ = FIGURES[figure]
    num, den = COMPARISONS[comparison]
    rows = []
    for (rnd, arm), m in sorted(runs[wl].items()):
        if arm in (num, den):
            rows.append({"round": rnd, "arm": "B" if arm == num else "A", "value": m["values"][key], "t0": m["t0"], "t1": m["t1"],
                         "pkg_c": m["pkg_c"], "throttle_ms": m["throttle_ms"] or 0, "ncores": 2})
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f"{figure} {num}{den}").strip("-")
    path = out / "ab" / f"{slug}.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    argv = [sys.executable, "-I", str(HERE / "ab.py"), str(path)] + (["--higher-is-better"] if higher else []) + (["--noise", str(noise)] if noise else [])
    r = subprocess.run(argv, capture_output=True, text=True)
    path.with_suffix(".txt").write_text(r.stdout + r.stderr)
    n = re.search(r"^clean pairs (\d+)", r.stdout, re.M)
    ci = re.search(r"^median ratio B vs A ([0-9.]+)\s+95% CI \[([0-9.]+), ([0-9.]+)\]", r.stdout, re.M)
    return {"n": int(n.group(1)) if n else 0, "ratio": tuple(float(x) for x in ci.groups()) if ci else None,
            "collision": bool(re.search(r"^COLLISION:", r.stdout, re.M)), "error": r.returncode != 0}


def label(lo: float, hi: float) -> str:
    if lo >= FASTER_BELOW and hi <= SLOWER_ABOVE:
        return "ON PAR"
    if hi < FASTER_BELOW:
        return "FASTER"
    if lo > SLOWER_ABOVE:
        return "SLOWER"
    return "INCONCLUSIVE"


def recall_gap(runs: dict, wl: str, num: str, den: str) -> float:
    def med(arm: str) -> float:
        return statistics.median(m["values"]["recall"] for (_, a), m in runs[wl].items() if a == arm)
    return abs(med(num) - med(den))


def evaluate(out: Path) -> tuple[dict, dict]:
    runs = load(out)
    noise = noise_window(out, runs)
    want = int(os.environ.get("JV_WANT", "7"))
    result = {}
    for figure, (wl, _, _, is_search) in FIGURES.items():
        s = {c: score(out, runs, figure, c, noise) for c in COMPARISONS}
        control = s[CONTROL]
        why_control = None
        if control["error"] or control["ratio"] is None or control["n"] < want:
            why_control = f"A/A has {control['n']} clean pairs, {want} wanted"
        else:
            _, lo, hi = control["ratio"]
            if not (lo <= 1.0 <= hi or (AA_WITHIN[0] <= lo and hi <= AA_WITHIN[1])):
                why_control = f"A/A interval [{lo:.3f}, {hi:.3f}] holds neither 1 nor lies within [{AA_WITHIN[0]}, {AA_WITHIN[1]}]"
        for c, v in s.items():
            num, den = COMPARISONS[c]
            why = why_control
            if why is None and (v["error"] or v["ratio"] is None or v["n"] < want):
                why = f"{v['n']} clean pairs, {want} wanted"
            if why is None and v["collision"]:
                why = "a round overlapped another timed job"
            if why is None and noise is None:
                why = "no noise log"
            if why is None and is_search and recall_gap(runs, wl, num, den) > RECALL_DIFF_MAX:
                why = f"median recall differs by {recall_gap(runs, wl, num, den):.4f}, more than {RECALL_DIFF_MAX}"
            v["why"] = why
            v["label"] = "NOT READ" if why else ("CONTROL OK" if c == CONTROL else label(v["ratio"][1], v["ratio"][2]))
        result[figure] = s
    return runs, result


def short_workloads(out: Path, phase: str) -> list[str]:
    """The workloads with a figure that has fewer than JV_WANT clean pairs in some comparison (only the main phase extends)."""
    if phase != "main":
        return []
    want = int(os.environ.get("JV_WANT", "7"))
    _, result = evaluate(out)
    return [w for w in WLS if any(v["n"] < want for f, s in result.items() if FIGURES[f][0] == w for v in s.values())]


def write(out: Path, phase: str) -> int:
    runs, result = evaluate(out)
    metas = [m for w in runs.values() for m in w.values()]
    if phase != "main":
        done = {w: len(runs[w]) for w in WLS}
        ok = all(done[w] == 4 for w in WLS) and not any(m["why"] or m["rc"] for m in metas)
        lines = [f"jv771 {phase}: a set-up check, no figure is a result", f"runs passed their checks: {done}",
                 f"largest max RSS {max((m['max_rss_kb'] for m in metas), default=0) // 1024} MB",
                 *sorted({f"arm {m['arm']} {m['prov'][0]}" for m in metas if m["wl"] == "b128"}),
                 *[f"unit {json.loads(p.read_text())['wl']} {json.loads(p.read_text())['seconds']:.0f}s" for p in sorted((out / "units").glob("*.done"))],
                 f"{phase.upper()} {'PASSED' if ok else 'FAILED'}"]
        (out / "analysis.txt").write_text("\n".join(lines) + "\n")
        return 0 if ok else 3
    rounds = {w: len({r for r, _ in runs[w]}) for w in WLS}
    throttled = sum(1 for m in metas if (m["throttle_ms"] or 0) > 0 or (m["package_throttle_ms"] or 0) > 0)
    lines = ["jv771-pr866: jvector PR 866 native vs main native vs main Panama (rules in README.md; ratios are time-like, above 1 = first arm slower)",
             f"rounds finished (round 0 dropped by ab.py): {rounds}; runs {len(metas)}, with any throttle time {throttled}; "
             f"largest max RSS {max((m['max_rss_kb'] for m in metas), default=0) // 1024} MB", ""]
    lines += ["| figure | A main Panama | B PR 866 native | C main native | Z Panama again | recall A / B / C |", "|---|---|---|---|---|---|"]
    for figure, (wl, key, _, is_search) in FIGURES.items():
        med = {}
        for arm in "ABCZ":
            vals = [m["values"][key] for (r, a), m in runs[wl].items() if a == arm and r > 0]
            med[arm] = f"{statistics.median(vals):.4g}" if vals else "-"
        rec = "-"
        if is_search and runs[wl]:
            rec = " / ".join(f"{statistics.median(m['values']['recall'] for (_, a), m in runs[wl].items() if a == arm):.4f}" for arm in "ABC")
        lines.append(f"| {figure} | {med['A']} | {med['B']} | {med['C']} | {med['Z']} | {rec} |")
    for c in COMPARISONS:
        lines += ["", f"### {c}", "", "| figure | clean pairs | median ratio [95% CI] | label | why not read |", "|---|---|---|---|---|"]
        for figure, s in result.items():
            v = s[c]
            ratio = "-" if v["ratio"] is None else f"{v['ratio'][0]:.3f} [{v['ratio'][1]:.3f}, {v['ratio'][2]:.3f}]"
            lines.append(f"| {figure} | {v['n']} | {ratio} | {v['label']} | {v['why'] or ''} |")
    claim = {f: result[f][CLAIM]["label"] for f in FIGURES}
    slower = [f for f in PRIMARY if claim[f] == "SLOWER"]
    unread = [f for f in PRIMARY if claim[f] == "NOT READ"]
    open_ = [f for f in PRIMARY if claim[f] == "INCONCLUSIVE"]
    if slower:
        outcome = "NOT ON PAR: PR 866 native slower than main Panama in " + ", ".join(slower) + (f"; not read: {', '.join(unread)}" if unread else "")
    elif unread:
        outcome = "INCOMPLETE: not read: " + ", ".join(unread)
    elif open_:
        outcome = "OPEN: inconclusive against 5 percent: " + ", ".join(open_)
    else:
        outcome = "ON PAR: PR 866 native on par with or faster than main Panama in all six build and search figures"
    jmh = [claim[f] for f in FIGURES if f not in PRIMARY]
    ref = []
    for f in ("search p50 128-d (us)", "search QPS 128-d, 2 threads"):
        v = result[f][REFERENCE]
        shown = "not read" if v["why"] else ("reproduced" if v["ratio"][1] > SLOWER_ABOVE else "NOT reproduced")
        ref.append(f"{f}: {shown}")
    if outcome.startswith("ON PAR") and not ref[0].endswith(": reproduced"):
        outcome += " (weak: the search gap of main native did not reproduce in this run, see the reference line)"
    window = out / "noise-window.jsonl"
    samples = [json.loads(x) for x in window.read_text().splitlines()] if window.is_file() else []
    lines += ["", f"noise samples in the window {len(samples)}: noisy by the study's rule {sum(bool(s['noisy']) for s in samples)}, "
              f"by the sampler's own rule (owner cores included) {sum(bool(s.get('noisy_sampler')) for s in samples)}"]
    lines += ["", "per call (claim comparison): " + ", ".join(f"{k} {jmh.count(k)}" for k in ("ON PAR", "FASTER", "SLOWER", "INCONCLUSIVE", "NOT READ")),
              "reference gap (main native over main Panama in search, lower end above 1.05): " + "; ".join(ref), f"outcome: {outcome}"]
    (out / "analysis.txt.part").write_text("\n".join(lines) + "\n")
    (out / "analysis.txt.part").rename(out / "analysis.txt")
    return 0 if all(v["label"] != "NOT READ" for s in result.values() for v in s.values()) else 3


if __name__ == "__main__":
    sys.exit(write(Path(sys.argv[2]).resolve(), sys.argv[1]))
