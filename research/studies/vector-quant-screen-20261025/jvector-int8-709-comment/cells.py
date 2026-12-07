"""Shared loader for make_verdict.py and make_followup.py: reads the four timed jv-INT8 cells and applies the README rule.

Source files per cell (<ROOT>/<cell>/): ab/ab.txt, ab/arms.txt, ab/fig-*.jsonl, results.jsonl; the 4.0.1 jv-FP32 rows for the
harness check come from <ROOT4>/<cell>/results.jsonl. Nothing is typed: every figure is read, every rule input is computed.
Problems (missing file, too few clean pairs, a COLLISION, a missing row) are collected in PROBLEMS; callers exit 1 when it is not empty.
"""
import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCREEN = HERE.parent
ROOT = Path.home() / "build-scratch/vector-quant-screen/layer1-out-int8"
ROOT4 = Path.home() / "build-scratch/vector-quant-screen/layer1-out"
README = SCREEN / "README.md"
JARS = SCREEN / "java-layer/JVECTOR-INT8-JARS.txt"
CELLS = ["sift128-100000", "dbpedia-openai3-256-100000", "dbpedia-openai3-768-100000", "dbpedia-openai3-1536-100000"]
FIGS = [("lat50", "p50"), ("lat95", "p95"), ("lat99", "p99"), ("qps1", "qps, 1 thread"), ("qpsN", "qps, 2 threads")]
A, B = "jv-FP32", "jv-INT8"
PROBLEMS = []


def bad(msg):
    PROBLEMS.append(msg)


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def parse_ab(path):
    txt = Path(path).read_text()
    mc = re.search(r"^MINCLEAN (\d+)", txt, re.M)
    out = {"minclean": int(mc.group(1)) if mc else None, "figs": {}}
    for blk in txt.split("== ")[1:]:
        name = blk.split("-jv-")[0].strip()
        m = re.search(r"clean pairs (\d+), dropped (\d+)", blk)
        r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
        v = re.search(r"VERDICT: (.+)", blk)
        reasons = re.search(r"dropped by reason: (.+)", blk)
        if m and r:
            out["figs"][name] = dict(n=int(m.group(1)), dropped=int(m.group(2)), med=r.group(1), lo=r.group(2), hi=r.group(3),
                                     coll="COLLISION" in blk, verdict=v.group(1).strip() if v else None,
                                     reasons=reasons.group(1).strip() if reasons else "")
    return out


def check_qps(cell, fig, med):
    byround = {}
    for r in rows(ROOT / cell / "ab" / f"fig-{fig}-{A}-vs-{B}.jsonl"):
        byround.setdefault(r["round"], {})[r["arm"]] = r["value"]
    rat = [v["A"] / v["B"] for k, v in byround.items() if k != 0 and "A" in v and "B" in v]
    if not rat or abs(statistics.median(rat) - float(med)) > 0.02:
        bad(f"{cell} {fig}: ratio {med} is not median(FP32 qps / INT8 qps) of its rounds ({statistics.median(rat) if rat else None})")


def load(cell):
    d = ROOT / cell
    c = {"cell": cell}
    try:
        rs = rows(d / "results.jsonl")
        ab = parse_ab(d / "ab/ab.txt")
        arms = (d / "ab/arms.txt").read_text()
        old = rows(ROOT4 / cell / "results.jsonl")
    except (OSError, ValueError) as e:
        bad(f"{cell}: not scored ({e})")
        return None
    for fig, _ in FIGS:
        f = ab["figs"].get(fig)
        if not f:
            bad(f"{cell}: figure {fig} missing in ab.txt")
            continue
        if ab["minclean"] is None or f["n"] < ab["minclean"]:
            bad(f"{cell}: {fig} has {f['n']} clean pairs, MINCLEAN {ab['minclean']}")
        if f["coll"]:
            bad(f"{cell}: {fig} reports a COLLISION")
        if not f["verdict"]:
            bad(f"{cell}: {fig} has no VERDICT line")
        if fig.startswith("qps"):
            check_qps(cell, fig, f["med"])
    c["ab"] = ab["figs"]
    c["minclean"] = ab["minclean"]
    c["calib"] = {m.group(1): (int(m.group(2)), int(m.group(3))) for m in re.finditer(r"calib (\S+) ef,rerank = (\d+) (\d+)", arms)}
    c["jar"] = re.search(r"jvector int8 jar \(sha256\): (\S+)", arms).group(1)
    c["jar_sha"] = re.search(r"^(\w{64})  " + re.escape(c["jar"]), arms, re.M).group(1)
    c["jdk"] = re.search(r'run JDK: openjdk version "([^"]+)"', arms).group(1)
    for arm in (A, B):
        def g(ph):
            hit = [r for r in rs if r["phase"] == ph and r["arm"] == arm]
            if len(hit) != 1:
                bad(f"{cell}: {arm} has {len(hit)} '{ph}' rows")
                return {}
            return hit[0]
        c[arm] = dict(build=g("build"), peak=g("peak"), cal=g("calib"), mem=g("mem"), info=g("info"))
        c[arm]["grid"] = {(r["ef"], r["rerank"]): r["recall10"] for r in rs if r["phase"] == "query" and r["arm"] == arm}
        ef, rr = c["calib"].get(arm, (None, None))
        c[arm]["sweep"] = {(r["ef"], r["rerank"]): r["search_s_info"] for r in rs if r["phase"] == "query" and r["arm"] == arm}
        c[arm]["setting"] = (ef, rr)
        c[arm]["recall"] = c[arm]["grid"].get((ef, rr))
        if c[arm]["recall"] is None:
            bad(f"{cell}: no query row for {arm} at its calibrated setting {ef},{rr}")
    # harness check: jv-FP32 of the variant vs the 4.0.1 jv-FP32 at every shared efSearch (R = 0)
    o = {r["ef"]: r["recall10"] for r in old if r.get("phase") == "query" and r["arm"] == A and r["rerank"] == 0}
    n = {ef: v for (ef, rr), v in c[A]["grid"].items() if rr == 0}
    sh = sorted(set(o) & set(n))
    c["harness_max"] = max(abs(o[e] - n[e]) for e in sh) if sh else None
    c["harness_n"] = len(sh)
    if not sh:
        bad(f"{cell}: no shared efSearch with the 4.0.1 jv-FP32 rows")
    # provenance checks used by verdict.md prose
    pins_name = {"sift128-100000": "sift128-100k", "dbpedia-openai3-256-100000": "dbpedia-256-100k",
                 "dbpedia-openai3-768-100000": "dbpedia-768-100k", "dbpedia-openai3-1536-100000": "dbpedia-100k"}[cell]
    pins = (SCREEN / f"java-layer/PINS.int8-{pins_name}").read_text()
    c["pin_head"] = re.search(r"^pr datastax/jvector#709 \w+ (\w+)", pins, re.M).group(1)
    prep = (SCREEN / f"java-layer/prep-int8-{cell}.out").read_text()
    c["prep_ok"] = prep.rstrip().splitlines()[-1] == f"ALLDONE prep {cell}" and "FAILED" not in prep
    logs = sorted((d / "ab").glob(f"{B}.lat.*.log"))
    ps = {re.search(r"# Parameters: .*?ef = (\d+), nq = \d+, rerank = (\d+)", l.read_text()).groups() for l in logs}
    c["timed_settings"] = ps
    if ps != {tuple(map(str, c[B]["setting"]))}:
        bad(f"{cell}: timed INT8 logs ran {ps}, calibration says {c[B]['setting']}")
    psf = {re.search(r"# Parameters: .*?ef = (\d+), nq = \d+, rerank = (\d+)", l.read_text()).groups() for l in sorted((d / "ab").glob(f"{A}.lat.*.log"))}
    if psf != {tuple(map(str, c[A]["setting"]))}:
        bad(f"{cell}: timed FP32 logs ran {psf}, calibration says {c[A]['setting']}")
    c["gparams"] = tuple(c[arm]["build"][k] for arm in (A, B) for k in ("m", "beam_width", "neighbor_overflow", "alpha"))
    return c


def dim(c):
    return c[A]["build"]["dim"]


def evaluate(c):
    """README timed rule (2) per cell; returns the three conditions and the untimed candidate conditions."""
    a, b = c[A], c[B]
    ef, rr = b["setting"]
    r0 = [(e, v) for (e, r), v in sorted(b["grid"].items()) if r == 0 and e <= 400 and v >= 0.95]
    cand_recall = bool(r0)
    cand_mem = b["build"]["int8_bytes"] < b["build"]["fp32_bytes"]
    reached = bool(b["cal"]["reached"] and a["cal"]["reached"])
    p50_hi = float(c["ab"]["lat50"]["hi"])
    p99_hi = float(c["ab"]["lat99"]["hi"])
    fp = a["build"]["fp32_bytes"]
    if rr == 0:
        res_ok = b["build"]["int8_bytes"] < 0.95 * fp
        file_ok = b["build"]["graph_bytes"] < 0.95 * (a["build"]["graph_bytes"] + fp)
        mem_ok = res_ok and file_ok
    else:
        # R > 0: the fp32 vectors stay needed, no credit (README rule 2(3))
        res_ok = (b["build"]["int8_bytes"] + fp) < 0.95 * fp
        file_ok = (b["build"]["graph_bytes"] + fp) < 0.95 * (a["build"]["graph_bytes"] + fp)
        mem_ok = False
    return dict(cand_recall=cand_recall, cand_first_ef=(r0[0][0] if r0 else None), cand_mem=cand_mem, reached=reached,
                p50_hi=p50_hi, p50_ok=p50_hi <= 1.00, p99_hi=p99_hi, tail=p99_hi > 1.25, mem_ok=mem_ok, res_ok=res_ok, file_ok=file_ok,
                same_setting=a["setting"] == b["setting"], rr=rr,
                passes=reached and p50_hi <= 1.00 and mem_ok)


def load_all():
    cs = [load(x) for x in CELLS]
    if PROBLEMS:
        return None
    cs = sorted(cs, key=dim)
    shas = {c["jar_sha"] for c in cs} | {c["jar"] for c in cs}
    if len({c["jar_sha"] for c in cs}) != 1 or len({c["jdk"] for c in cs}) != 1:
        bad(f"jar or JDK differs between cells: {shas} {[c['jdk'] for c in cs]}")
    if len({c["pin_head"] for c in cs}) != 1 or len({c["gparams"] for c in cs}) != 1 or not all(c["prep_ok"] for c in cs):
        bad("pins, graph parameters or prep outputs differ between cells")
    for c in cs:
        c["rule"] = evaluate(c)
    return cs


def readme_rule():
    txt = README.read_text()
    sec = txt[txt.index("## jvector INT8 arm"):]
    pick = lambda start: next(x for x in sec.splitlines() if x.startswith(start))
    harness = re.search(r"`jv-FP32` of the variant is \(a\) the \*\*harness check\*\*.*?only difference is the vector type\)\.", pick("**Variant, not a replacement.**")).group(0)
    return dict(untimed=pick("1. *Untimed candidate rule*"), timed=pick("2. *Timed rule*"), harness=harness)


def fmt_fig(f):
    return f"{f['med']} [{f['lo']}, {f['hi']}]"
