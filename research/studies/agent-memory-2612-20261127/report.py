#!/usr/bin/env python3
"""report.py OUTDIR [--smoke]: the judge of humemai/mmdbbench#105 (rules: PREREG.md). Reads OUTDIR/runs/*.meta.json and *.txt, writes
OUTDIR/analysis.txt. Every figure is generated from the result files. Exit 0 read (smoke: SMOKE OK), 2 INVALID (the A/A control), 3 WEAK,
4 SMOKE FAILED. Standard library only. Sizes and arms come from the AM_* environment (config.env)."""
import json
import os
import random
import re
import statistics as st
import sys
from pathlib import Path

GATING = ["q_p50_ms", "q_p99_ms"]
REPORTED = ["q_p95_ms", "out_q_p99_ms", "rb_q_p99_ms", "turn_p99_ms", "ins_p99_ms", "loop_wall_s", "cpu_s"]
AA = {"q_p50_ms": (0.95, 1.05), "q_p99_ms": (0.90, 1.10)}  # band of the A/A median ratio (open point of PREREG.md, recommended values)
MIN_PAIRS = 10
BOOT = 10000


def load(out):
    runs = {}
    for meta_path in sorted(Path(out, "runs").glob("*.meta.json")):
        meta = json.loads(meta_path.read_text())
        txt = meta_path.with_name(meta_path.name[: -len(".meta.json")] + ".txt")
        text = txt.read_text(errors="replace") if txt.is_file() else ""
        unit = meta_path.name.split(".")[0]
        ok = meta["rc"] == 0 and re.search(r"^CHECK ok " + re.escape(f"{unit}.{meta['arm']}") + r"\s*$", text, re.M) is not None
        fail = re.search(r"^CHECK FAIL .*$", text, re.M)
        res = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", text, re.M)}
        runs[(meta["arm"], meta["round"])] = dict(meta, ok=ok, why=fail.group(0) if fail else ("" if ok else "no CHECK line"), res=res)
    return runs


def interval(ratios):
    """Bootstrap 95 percent interval of the median ratio (fixed seed)."""
    rng = random.Random(20261127)
    meds = sorted(st.median(rng.choices(ratios, k=len(ratios))) for _ in range(BOOT))
    return meds[int(0.025 * BOOT)], meds[int(0.975 * BOOT) - 1]


def report(out, smoke=False):
    out = Path(out)
    arms = os.environ["AM_ARMS"].split()
    runs = load(out)
    lines = [f"agent-memory study (humemai/mmdbbench#105), unit {os.environ['AM_UNIT']}, T {os.environ['AM_T']}, runs {len(runs)}"]
    failed = [r for r in runs.values() if not r["ok"]]
    unclean = [r for r in runs.values() if r["ok"] and not r["clean"]]
    lines.append(f"runs without CHECK ok: {len(failed)}; unclean (throttle rule): {len(unclean)}")
    lines += [f"  failed {r['arm']} round {r['round']}: rc {r['rc']} {r['why']}" for r in failed[:10]]
    if smoke:
        for a in arms:
            r = runs.get((a, 0))
            if r:
                lines.append(f"  {a:10s} wall {r['wall_s']:.0f} s clean {r['clean']} q_p50 {r['res'].get('q_p50_ms', float('nan')):.3f} ms rebuilds {r['res'].get('rebuilds', float('nan')):g}")
        good = all((a, 0) in runs and runs[(a, 0)]["ok"] for a in arms)
        lines.append("SMOKE OK (never a result)" if good else "SMOKE FAILED")
        text, rc = "\n".join(lines) + "\n", 0 if good else 4
    else:
        a_arm, aa_arm = arms[0], "defaa"
        weak, invalid = [f"{len(failed)} run(s) without CHECK ok"] if failed else [], []
        lines += ["", "| arm B | figure | clean pairs | median B/A | 95% CI | reading |", "| --- | --- | ---: | ---: | --- | --- |"]
        for b in arms[1:]:
            for fig in GATING + REPORTED:
                ratios = []
                for k in sorted({k for (_, k) in runs if k >= 1}):
                    ra, rb = runs.get((a_arm, k)), runs.get((b, k))
                    if ra and rb and ra["ok"] and rb["ok"] and ra["clean"] and rb["clean"] and ra["res"].get(fig, 0) > 0 and rb["res"].get(fig, 0) > 0:
                        ratios.append(rb["res"][fig] / ra["res"][fig])
                n = len(ratios)
                med = st.median(ratios) if ratios else float("nan")
                lo, hi = interval(ratios) if ratios else (float("nan"), float("nan"))
                if n < MIN_PAIRS:
                    read = "not evaluable (n < 10)"
                else:
                    read = "B lower" if hi < 1 else "B higher" if lo > 1 else "no detectable difference"
                if ratios:
                    lines.append(f"| {b} | {fig} | {n} | {med:.3f} | [{lo:.3f}, {hi:.3f}] | {read} |")
                if fig not in GATING:
                    continue
                if n < MIN_PAIRS:
                    weak.append(f"{b} {fig}: n = {n}")
                elif b == aa_arm:
                    low, high = AA[fig]
                    if not low <= med <= high:
                        invalid.append(f"A/A median {fig} {med:.3f} outside [{low}, {high}]")
                elif lo <= 1 <= hi and hi - lo > 0.10 * med:
                    weak.append(f"{b} {fig}: interval contains 1.00 and is wider than 0.10 of its median")
        lines += ["", "| arm | clean runs | ryw misses | short reads | recall@10 median | rebuilds median | reads complete | recall within 0.01 of default |", "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |"]
        recall = {}
        for a in arms:
            rr = [r["res"] for (arm, k), r in runs.items() if arm == a and k >= 1 and r["ok"] and r["clean"]]
            if not rr:
                continue
            miss, short = sum(int(v.get("ryw_miss", 0)) for v in rr), sum(int(v.get("short_reads", 0)) for v in rr)
            recall[a] = st.median(v["recall10"] for v in rr)
            near = "yes" if recall[a] >= recall.get(a_arm, recall[a]) - 0.01 else "NO"
            lines.append(f"| {a} | {len(rr)} | {miss} | {short} | {recall[a]:.4f} | {st.median(v.get('rebuilds', 0) for v in rr):g} | {'yes' if miss + short == 0 else 'NO'} | {near} |")
        lines.append("")
        lines.append("A win on a gating figure supports a recommendation only when reads are complete and recall is within 0.01 of the default's.")
        if invalid:
            lines.append("VALIDITY: INVALID (" + "; ".join(invalid) + ")")
            rc = 2
        elif weak:
            lines.append("VALIDITY: WEAK (" + "; ".join(weak[:8]) + (f"; and {len(weak) - 8} more" if len(weak) > 8 else "") + ")")
            rc = 3
        else:
            lines.append("VALIDITY: OK (the A/A control is inside its band, every gating figure has n >= 10)")
            rc = 0
        text = "\n".join(lines) + "\n"
    (out / "analysis.txt").write_text(text)
    print(text, end="", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(report(sys.argv[1], smoke="--smoke" in sys.argv[2:]))
