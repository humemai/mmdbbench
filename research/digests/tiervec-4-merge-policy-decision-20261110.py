"""Generates tiervec-4-merge-policy-decision-20261110.md and tiervec-4-merge-policy-comment-draft.md.

Read only on every source. Every figure in the two outputs is a cell or a regex capture taken from a source file (the source id and
line number sit next to it) or a min/max/count computed here from such cells. Hand-written text states the question, the readings and
the recommendation; it carries only thresholds quoted from the pre-registered rules (checked at the end against the source text).

Run: uv run --no-project python -I tiervec-4-merge-policy-decision-20261110.py
"""
import glob
import json
import re
import subprocess

B = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
LOG = B + "/repros/own-vector-20261107/logs/"
RS = B + "/research/"
TV = "$REPOS/humemai/tiervec"
RESULTS = "$BUILD_SCRATCH/own-vector-20261107/results"
OUT_NOTE = RS + "tiervec-4-merge-policy-decision-20261110.md"
OUT_COMMENT = RS + "tiervec-4-merge-policy-comment-draft.md"

SRC = {
    "S1": LOG + "tier-policy-sift128-report.md",
    "S2": LOG + "tier-policy-dbpedia768-report.md",
    "S3": LOG + "tier-diag-sift128-report.md",
    "S4": LOG + "tier-diag-dbpedia768-report.md",
    "S5": RS + "own-vector-t17-t20-layout-20261108.md",
    "S6": LOG + "tier-layout-sift128-report.md",
    "S7": LOG + "tier-layout-dbpedia768-report.md",
    "S8": LOG + "tier-p99-sift128-report.md",
    "S9": LOG + "tier-p99-dbpedia768-report.md",
    "S10": RS + "own-vector-t21-warm-control-20261108.md",
    "S11": RS + "own-vector-t21-rerun-20261108.md",
    "S12": RS + "own-vector-tier-merge-diag-attempt2-20261108.md",
    "S13": RS + "own-vector-native-rung-sift128-20261109.md",
    "S14": RS + "tiervec-scope-now-next-later-20261108.md",
    "S15": B + "repros/own-vector-20261107/PREREGISTRATION.md",
    "S16": RS + "own-vector-tier-latency-20261107.md",
    "S17": B + "/DECISIONS.md",
}
SRC["S15"] = B + "/repros/own-vector-20261107/PREREGISTRATION.md"
JAVA_MAIN = TV + "/src/main/java/com/humemai/vec/TieredIndex.java"
DESIGN = TV + "/docs/DESIGN.md"

_cache = {}


def lines(k):
    if k not in _cache:
        _cache[k] = open(SRC[k], encoding="utf-8").read().split("\n")
    return _cache[k]


def cells(s):
    s = s.strip()
    assert s.startswith("|") and s.endswith("|"), s[:80]
    return [c.strip() for c in s[1:-1].split("|")]


def win(k, start=None, end=None):
    ls = lines(k)
    i0 = 0
    if start:
        i0 = next(i for i, s in enumerate(ls) if start in s)
    i1 = len(ls)
    if end:
        i1 = next(i for i in range(i0 + 1, len(ls)) if end in ls[i])
    return i0, i1


def row(k, col0, start=None, end=None, ncols=None, **eq):
    ls = lines(k)
    i0, i1 = win(k, start, end)
    hits = []
    for i in range(i0, i1):
        s = ls[i]
        if not s.startswith("|"):
            continue
        c = cells(s)
        if c[0] != col0:
            continue
        if ncols is not None and len(c) != ncols:
            continue
        if all(c[int(j[1:])] == v for j, v in eq.items()):
            hits.append((i + 1, c))
    assert len(hits) == 1, (k, col0, eq, len(hits))
    return hits[0]


def rows_in(k, start, end, ncols, pred=None):
    ls = lines(k)
    i0, i1 = win(k, start, end)
    out = []
    for i in range(i0, i1):
        if ls[i].startswith("|"):
            c = cells(ls[i])
            if len(c) == ncols and (pred is None or pred(c)):
                out.append((i + 1, c))
    return out


def grep(k, pattern, start=None, end=None, nth=0):
    ls = lines(k)
    i0, i1 = win(k, start, end)
    hits = []
    for i in range(i0, i1):
        m = re.search(pattern, ls[i])
        if m:
            hits.append((i + 1, m))
    assert len(hits) > nth, (k, pattern, len(hits))
    return hits[nth]


def fl(x):
    return float(x.replace("+", "").replace("−", "-"))


def nums(s):
    return [float(x) for x in s.split()]


def ref(k, ln):
    return f"{k}:L{ln}"


def refs(*pairs):
    return ", ".join(ref(k, ln) for k, ln in pairs)


# ---------------------------------------------------------------- facts
DS = {"sift128": ("S1", "S3", "S6", "S8", "sift128"), "dbpedia768": ("S2", "S4", "S7", "S9", "dbpedia768")}
F = {}

for ds, (pol, dg, lay, p99, _) in DS.items():
    f = {}
    # policy report: graph tier, default, caps
    for name, key in (("graph tier", "graph"), ("default config (cap 8, fan 4)", "def"), ("cap 1", "c1"), ("cap 2", "c2"), ("cap 3", "c3"), ("cap 4", "c4"), ("cap 8", "c8")):
        for ef in ("50", "100"):
            ln, c = row(pol, name, c1=ef, ncols=12)
            f[(key, ef)] = dict(ln=ln, rec=c[2], p50=c[3], p99=c[4], segs=c[5], sizes=c[6], r_ef=c[8], r_eq=c[10])
    for name, key in (("default config (cap 8, fan 4)", "def"), ("cap 1", "c1"), ("cap 2", "c2"), ("cap 8", "c8")):
        ln, c = row(pol, name, start="### Build cost", end="### T9", ncols=12)
        f[("build", key)] = dict(ln=ln, mwa=c[5], twa=c[6], build_s=c[11], seals=c[2], merges=c[3])
    f["q1"] = grep(pol, r"- Q1: largest cap that holds at both ef: (\d+)")
    f["t9c2"] = grep(pol, r"- T9 \(cap 2\): (\w+)")
    f["t10c2"] = grep(pol, r"- T10 \(cap 2\): (\w+)")
    f["t10c8"] = grep(pol, r"- T10 \(cap 8\): (\w+)")
    for cap in ("2", "8"):
        for tl in ("2000", "500"):
            ln, c = row(pol, cap, start="### T10", end="### T11", c1=tl, c2="300 x 20", ncols=18)
            f[("t10", cap, tl)] = dict(ln=ln, ratio=c[7], mwa=c[13], twa=c[14], fresh=c[3])
    # tier-diag: T7, T6, T8, natural layout
    for s_ in ("1", "2", "4", "8", "16", "50"):
        ln, c = row(dg, f"T7 S={s_}", c1="50", ncols=12)
        f[("t7", s_)] = dict(ln=ln, p50=c[3], rec=c[2])
    ln, m = grep(dg, r"least squares p50 = ([\d.]+) \+ ([\d.]+) x S us, R\^2 ([\d.]+)", start="### T7", nth=0)
    f["t7fit"] = dict(ln=ln, a=m.group(1), b=m.group(2), r2=m.group(3))
    ln, m = grep(dg, r"- ef 50: p50 ratio ([\d.]+) \(limit 1.3\), recall difference ([+-][\d.]+)", start="### T6", end="### T7")
    f["t6"] = dict(ln=ln, ratio=m.group(1), drec=m.group(2))
    ln, m = grep(dg, r"- ef 50: p50 [\d.]+ us with tail 0, [\d.]+ us with tail 2000: difference \+([\d.]+) us \(([\d.]+) ns per tail vector\)", start="### T8")
    f["t8"] = dict(ln=ln, us=m.group(1), ns=m.group(2))
    ln, c = row(dg, "natural (default config, one build)", c1="50", ncols=12)
    f["nat"] = dict(ln=ln, p50=c[3], sizes=c[6])
    # layout note (S5): Q-A and T18 windows
    qa0, qa1 = f"## {ds}: Q-A", f"### {ds}: T18"
    qrows = {}
    for name in ("graph tier", "(98000,2000) full", "(98000,2000) split", "(90000,10000) full", "(90000,10000) split", "(99750,250) split", "(99500,500) split",
                 "(50000,50000) split", "98000+tail 2000", "90000+tail 10000", "(99750,250) full", "(99500,500) full"):
        ln, c = row("S5", name, start=qa0, end=qa1, ncols=18)
        qrows[name] = dict(ln=ln, rec50=c[1], d50=c[2], p50_50=c[3], r50=c[5], rec100=c[6], d100=c[7], r100=c[10], bar=c[11], splitfull=c[12],
                           build=c[14], held=c[15], anon=c[16])
    f["qa"] = qrows
    split_rows = [qrows[n] for n in ("(99750,250) split", "(99500,500) split", "(98000,2000) split", "(90000,10000) split")]
    f["worst_split_ratio"] = max(max(fl(r["r50"]), fl(r["r100"])) for r in split_rows)
    f["worst_split_drec"] = min(min(fl(r["d50"]), fl(r["d100"])) for r in split_rows)
    f["worst_split_ratio_s"] = f"{f['worst_split_ratio']:.2f}"
    f["worst_split_drec_s"] = f"{f['worst_split_drec']:+.4f}"
    ln, m = grep("S5", r"T17 split beam, m in 250, 500, 2000, 10000: \*\*(\w+)\*\*; largest m of the claim grid that holds with every smaller m holding: (\d+)", start=qa0, end=qa1)
    f["t17"] = dict(ln=ln, verdict=m.group(1), maxm=m.group(2))
    ln, m = grep("S5", r"Same arithmetic, no bar: full beam by m: (.*?); exact tail by m: (.*)$", start=qa0, end=qa1)
    f["fullbeam_by_m"] = dict(ln=ln, full=m.group(1), tail=m.group(2))
    # T18 long rows
    t0, t1 = f"### {ds}: T18", "- X = 0.02"
    t18 = {}
    for name in ("x0.02-t2000-L", "x0.02-t500-L", "x0.05-t2000-L", "x0.05-t500-L", "x0.10-t2000-L", "x0.10-t500-L", "x0.25-t2000-L", "x0.25-t500-L"):
        ln, c = row("S5", name, start=t0, end=t1, ncols=18)
        t18[name] = dict(ln=ln, valid=c[1], fresh=c[2], ins=c[3], inm=c[5], quiet=c[6], ratio=c[7], row=c[8], rebuilt=c[9], busy=c[11], bp=c[12], merges=c[13], big=re.search(r"\((\d+)\)", c[13]).group(1),
                         mean_longest=c[14], keeps=c[16], end=c[17])
    f["t18"] = t18
    rr = [fl(v["ratio"]) for v in t18.values()]
    f["t18_min"], f["t18_max"] = f"{min(rr):.2f}", f"{max(rr):.2f}"
    f["t18_nfail"] = sum(1 for v in t18.values() if v["row"] == "FAILS")
    f["t18_valid"] = sum(1 for v in t18.values() if v["valid"] == "yes")
    ln, m = grep("S5", r"rebuilt per 1000 <= 0\.8 x (\d+) x 1000 / (\d+) = (\d+);", start=t0, end=t1)
    f["bar"] = dict(ln=ln, speed=m.group(1), rate=m.group(2), bar=m.group(3))
    # layout heavy-phase cap 1
    for tl in ("2000", "500"):
        ln, c = row(lay, f"cap1-t{tl}-h", ncols=29)
        f[("cap1h", tl)] = dict(ln=ln, rebuilt=c[20], busy=c[25], bp=c[23], settle=c[24])
        ln, c = row(lay, f"x0.10-t{tl}-h", ncols=29)
        f[("x10h", tl)] = dict(ln=ln, rebuilt=c[20], busy=c[25], bp=c[23], big=c[17])
    # T13 p99 baselines (5 JVMs)
    for arm in ("c2t2000", "c2t500", "c8t2000", "c8t500", "nomaint", "dry"):
        ln, c = row(p99, arm, start="### T13", end="### T14", ncols=13)
        f[("t13", arm)] = dict(ln=ln, med=c[4], above=c[5], status=c[6], quiet=c[7], loop=c[8])
    # T21 (S10) and rerun
    w0, w1 = (f"### {ds}: ratio", "### dbpedia768: ratio" if ds == "sift128" else "### T21 applied")
    for arm in ("c2t2000", "c2t2000-warm", "c2t500", "c2t500-warm"):
        ln, c = row("S10", arm, start=w0, end=w1, ncols=14)
        f[("t21", arm)] = dict(ln=ln, med=c[3], above=c[4], status=c[5])
    F[ds] = f

ln, c = row("S11", "rerun, fresh JVMs", ncols=7)
F["rerun"] = dict(ln=ln, valid=c[1], med=c[3], above=c[4], status=c[5], ratios=c[2])

# merge diagnostic (S12)
ln, m = grep("S12", r"- d400: (\w+); F_pace per run ([\d. ]+)")
d400 = nums(m.group(2))
F["d400"] = dict(ln=ln, status=m.group(1), lo=f"{min(d400):.2f}", hi=f"{max(d400):.2f}")
ln, m = grep("S12", r"- d0: (\w+); F_pace per run ([\d. ]+)")
d0 = nums(m.group(2))
F["d0"] = dict(ln=ln, status=m.group(1), lo=f"{min(d0):.2f}", hi=f"{max(d0):.2f}")
ln, m = grep("S12", r"- F_merge per run ([\d. ]+); F_total per run ([\d. ]+);")
fm, ft = nums(m.group(1)), nums(m.group(2))
F["m0"] = dict(ln=ln, fm_lo=f"{min(fm):.2f}", fm_hi=f"{max(fm):.2f}", ft_lo=f"{min(ft):.2f}", ft_hi=f"{max(ft):.2f}")
ln, m = grep("S12", r"T33 verdict: \*\*(.*?)\*\*")
F["t33"] = dict(ln=ln, v=m.group(1))
ln, m = grep("S12", r"T35 verdict: \*\*(.*?)\*\*")
F["t35"] = dict(ln=ln, v=m.group(1))
ln, m = grep("S12", r"relative risk ([\d.]+)", nth=0)
F["t35rr"] = dict(ln=ln, rr=m.group(1))
F["fins"] = {}
for b_ in ("0-99", "100-199", "200-299"):
    ln, m = grep("S12", r"- turns " + b_ + r": F_ins \(st1/d400\) ([\d.]+) ranges (\w+)")
    F["fins"][b_] = dict(ln=ln, v=m.group(1), rg=m.group(2))

# native rung (S13)
nat = {}
for cell in ("c8t2000", "c2t500"):
    for arm in ("J-G1", "N-V"):
        ln, c = row("S13", cell, start="## T52", end="N-V over J-G1", c1=arm, ncols=7)
        nat[(cell, arm)] = dict(ln=ln, ratios=c[3], status=c[4])
t51 = rows_in("S13", "## T51", "T51 verdict", 8, pred=lambda c: c[1].isdigit())
assert len(t51) == 6, len(t51)
qs = [fl(c[4]) for _, c in t51]
nat["q"] = (f"{min(qs):.3f}", f"{max(qs):.3f}", [ln for ln, _ in t51])
for lay_ in ("T1-200", "T2s-200", "T1t-200"):
    ln, c = row("S13", lay_, start="## T51", end="T51 verdict", c1="50", ncols=8)
    nat[(lay_, "50")] = dict(ln=ln, nv=c[5], jg=c[6])
ln, m = grep("S13", r"T50 (\w+); T51 N-V (\w+)")
nat["verdict"] = dict(ln=ln, t50=m.group(1), t51=m.group(2))
F["native"] = nat

# scale check on the result files (read only)
scale = {}
for fn in ("recall.jsonl", "mixed.jsonl"):
    tier_big = 0
    big_idx = {}
    total = 0
    for line in open(f"{RESULTS}/{fn}", encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        total += 1
        if r.get("n") is not None and int(r["n"]) >= 1000000:
            big_idx[r.get("index")] = big_idx.get(r.get("index"), 0) + 1
            if any(k.startswith("tier_") for k in r):
                tier_big += 1
    scale[fn] = dict(total=total, big=big_idx, tier_big=tier_big)
F["scale"] = scale

# code facts
java = open(JAVA_MAIN, encoding="utf-8").read().split("\n")


def jline(pat):
    return next(i + 1 for i, s in enumerate(java) if pat in s)


CODE = dict(defaults=jline("public static Config defaults()"), pick=jline("private List<Segment> pickMerge"), ratio_if=jline("if (cfg.mergeTriggerRatio() > 0.0 && ns >= 2)"),
            count_if=jline("if (ns > cfg.maxSegments())"), excl_if=jline("if (cfg.mergeTriggerRatio() > 0.0 && cfg.maxSegments() >= 2)"), kform=jline("int k = Math.max(2, Math.max(ns - cfg.maxSegments() + 1"), largest=jline("private static int largestIndex"))
pick_main = "\n".join(java[CODE["pick"] - 1:CODE["largest"] - 1]).strip()
hp = glob.glob(B + "/repros/own-vector-20261107/src/**/TieredIndex.java", recursive=True)
assert len(hp) >= 1, hp
hj = open(hp[0], encoding="utf-8").read().split("\n")
hs = next(i for i, s in enumerate(hj) if "private List<Segment> pickMerge" in s)
he = next(i for i, s in enumerate(hj) if "private static int largestIndex" in s)
pick_harness = "\n".join(hj[hs:he]).strip()
CODE["same_pick"] = pick_main == pick_harness
CODE["harness_path"] = hp[0].replace(B + "/", "")
CODE["tv_head"] = subprocess.run(["git", "-C", TV, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
CODE["stamp"] = subprocess.run(["date", "+%Y-%m-%d %H:%M %Z"], capture_output=True, text=True, check=True).stdout.strip()
ln, m = grep("S14", r"`ownvec-sift128m-tier-1m` and `ownvec-dbpedia1536m-tier-1m`")
CODE["queue1m_ln"] = ln
ln, m = grep("S14", r"sift128 about 45 min, 35 to 70; dbpedia768 about 3 h")
CODE["layout_est_ln"] = ln
ln, m = grep("S14", r"the heavy-phase figure is a lower bound because the loop ended before the big merge finished")
CODE["lowerbound_ln"] = ln
ln, m = grep("S17", r"prerequisite P6a")
CODE["p6a_ln"] = ln
CODE["suite_ln"] = next(i + 1 for i, s_ in enumerate(open(B + "/repros/own-vector-20261107/src/harness/suite.sh", encoding="utf-8").read().split("\n")) if '--index tier --ctor "maxSegments=$CAP,mergeFan=2,mergeRatePerSec=0"' in s_)
design_txt = open(DESIGN, encoding="utf-8").read()
assert "rewrites about (1 + X) / X vectors per inserted vector" in design_txt

S, D = F["sift128"], F["dbpedia768"]


def cap_pair(f, key):
    return f"{f[(key, '50')]['r_eq']}/{f[(key, '100')]['r_eq']}"


def cap_refs(pol, f, keys):
    return [(pol, f[(k, ef)]["ln"]) for k in keys for ef in ("50", "100")]


# ---------------------------------------------------------------- evidence rows
E = []


def add(study, varied, measured, numbers, n, source):
    E.append((study, varied, measured, numbers, n, source))


add("Tier policy, current default after a 100k bulk build (fix5)", "none: `maxSegments` 8, `mergeFan` 4, full beam, against the plain graph tier",
    "recall@10 and p50 at ef 50; p50 at equal recall",
    f"sift128: {S[('def','50')]['segs']} segments ({S[('def','50')]['sizes']}), recall {S[('def','50')]['rec']} vs {S[('graph','50')]['rec']}, p50 {S[('def','50')]['p50']} vs {S[('graph','50')]['p50']} us, p99 {S[('def','50')]['p99']} vs {S[('graph','50')]['p99']} us, {S[('def','50')]['r_eq']}x graph p50 at equal recall (ef 50), {S[('def','100')]['r_eq']}x (ef 100). "
    f"dbpedia768: {D[('def','50')]['segs']} segments ({D[('def','50')]['sizes']}), recall {D[('def','50')]['rec']} vs {D[('graph','50')]['rec']}, p50 {D[('def','50')]['p50']} vs {D[('graph','50')]['p50']} us, p99 {D[('def','50')]['p99']} vs {D[('graph','50')]['p99']} us, {D[('def','50')]['r_eq']}x at equal recall (ef 50), {D[('def','100')]['r_eq']}x (ef 100)",
    "1 build per cell; the same layout built a second time in the diagnostic gave p50 " + f"{S['nat']['p50']} us (sift128, ef 50)",
    refs(("S1", S[("def", "50")]["ln"]), ("S1", S[("graph", "50")]["ln"]), ("S2", D[("def", "50")]["ln"]), ("S2", D[("graph", "50")]["ln"]), ("S3", S["nat"]["ln"])))

add("Tier diagnostic T7: segment count (fix3)", "equal-size segments S = 1, 2, 4, 8, 16, 50 built by forced seals, full beam",
    "p50 at ef 50 against S; least squares line",
    f"sift128 p50: S=1 {S[('t7','1')]['p50']}, S=2 {S[('t7','2')]['p50']}, S=4 {S[('t7','4')]['p50']}, S=8 {S[('t7','8')]['p50']}, S=50 {S[('t7','50')]['p50']} us; fit {S['t7fit']['a']} + {S['t7fit']['b']} x S us, R^2 {S['t7fit']['r2']}. "
    f"dbpedia768 p50: S=1 {D[('t7','1')]['p50']}, S=2 {D[('t7','2')]['p50']}, S=4 {D[('t7','4')]['p50']}, S=8 {D[('t7','8')]['p50']}, S=50 {D[('t7','50')]['p50']} us; fit {D['t7fit']['a']} + {D['t7fit']['b']} x S us, R^2 {D['t7fit']['r2']}",
    "1 build per S",
    refs(("S3", S[("t7", "1")]["ln"]), ("S3", S["t7fit"]["ln"]), ("S4", D[("t7", "1")]["ln"]), ("S4", D["t7fit"]["ln"])))

add("Tier diagnostic T6: merge to one segment", "default layout, then `mergeNow()`", "p50 and recall at ef 50 against the plain graph tier",
    f"sift128: p50 ratio {S['t6']['ratio']}, recall difference {S['t6']['drec']}. dbpedia768: p50 ratio {D['t6']['ratio']}, recall difference {D['t6']['drec']}",
    "1 build", refs(("S3", S["t6"]["ln"]), ("S4", D["t6"]["ln"])))

add("Tier policy T9: segment cap (fix5)", f"`maxSegments` 1, 2, 3, 4, 8, each with `mergeFan` 2 and `mergeRatePerSec` 0 (`suite.sh:{CODE['suite_ln']}`)",
    "p50 at equal recall against the plain graph tier, ef 50 / ef 100 (bar 1.3)",
    f"sift128: cap 1 {cap_pair(S,'c1')}, cap 2 {cap_pair(S,'c2')}, cap 3 {cap_pair(S,'c3')}, cap 4 {cap_pair(S,'c4')}, cap 8 {cap_pair(S,'c8')}; largest cap that holds: {S['q1'][1].group(1)}. "
    f"dbpedia768: cap 1 {cap_pair(D,'c1')}, cap 2 {cap_pair(D,'c2')}, cap 3 {cap_pair(D,'c3')}, cap 4 {cap_pair(D,'c4')}, cap 8 {cap_pair(D,'c8')}; largest cap that holds: {D['q1'][1].group(1)}; T9 at cap 2: {D['t9c2'][1].group(1)} (sift128 {S['t9c2'][1].group(1)})",
    "1 build per cap", refs(*cap_refs("S1", S, ("c1", "c2", "c3", "c4", "c8")), ("S1", S["q1"][0]), ("S2", D["q1"][0])))

add("Tier policy: build cost of the caps (fix5)", "same caps, base build of 100k", "build seconds; total write amplification (vectors built per vector inserted)",
    f"sift128: default {S[('build','def')]['build_s']} s / {S[('build','def')]['twa']}, cap 1 {S[('build','c1')]['build_s']} s / {S[('build','c1')]['twa']}, cap 2 {S[('build','c2')]['build_s']} s / {S[('build','c2')]['twa']}, cap 8 {S[('build','c8')]['build_s']} s / {S[('build','c8')]['twa']}. "
    f"dbpedia768: default {D[('build','def')]['build_s']} s / {D[('build','def')]['twa']}, cap 1 {D[('build','c1')]['build_s']} s / {D[('build','c1')]['twa']}, cap 2 {D[('build','c2')]['build_s']} s / {D[('build','c2')]['twa']}, cap 8 {D[('build','c8')]['build_s']} s / {D[('build','c8')]['twa']}",
    "1 build per cap",
    refs(("S1", S[("build", "def")]["ln"]), ("S1", S[("build", "c1")]["ln"]), ("S1", S[("build", "c2")]["ln"]), ("S2", D[("build", "def")]["ln"]), ("S2", D[("build", "c1")]["ln"]), ("S2", D[("build", "c2")]["ln"])))

add("Tier layout Q-A (fix7): one big plus one small segment", "layout (n-m, m), m = 2000 and 10000 of n = 100000; split beam against full beam",
    "p50 at equal recall against the plain graph tier, ef 50 / ef 100 (bar 1.3); recall difference at equal ef (bar -0.01)",
    f"sift128 (98000,2000): split {S['qa']['(98000,2000) split']['r50']}/{S['qa']['(98000,2000) split']['r100']}, full {S['qa']['(98000,2000) full']['r50']}/{S['qa']['(98000,2000) full']['r100']}. "
    f"sift128 (90000,10000): split {S['qa']['(90000,10000) split']['r50']}/{S['qa']['(90000,10000) split']['r100']} with recall difference {S['qa']['(90000,10000) split']['d50']}/{S['qa']['(90000,10000) split']['d100']}, full {S['qa']['(90000,10000) full']['r50']}/{S['qa']['(90000,10000) full']['r100']}. "
    f"dbpedia768 (98000,2000): split {D['qa']['(98000,2000) split']['r50']}/{D['qa']['(98000,2000) split']['r100']}, full {D['qa']['(98000,2000) full']['r50']}/{D['qa']['(98000,2000) full']['r100']}. "
    f"dbpedia768 (90000,10000): split {D['qa']['(90000,10000) split']['r50']}/{D['qa']['(90000,10000) split']['r100']} with recall difference {D['qa']['(90000,10000) split']['d50']}/{D['qa']['(90000,10000) split']['d100']}, full {D['qa']['(90000,10000) full']['r50']}/{D['qa']['(90000,10000) full']['r100']}. "
    f"Worst split cell over m = 250 to 10000: ratio {S['worst_split_ratio_s']} (sift128), {D['worst_split_ratio_s']} (dbpedia768); worst recall difference {S['worst_split_drec_s']}, {D['worst_split_drec_s']}",
    "1 build per layout; forced layouts, not built by the merge policy",
    refs(("S5", S["qa"]["(98000,2000) split"]["ln"]), ("S5", S["qa"]["(90000,10000) split"]["ln"]), ("S5", S["qa"]["(90000,10000) full"]["ln"]), ("S5", D["qa"]["(98000,2000) split"]["ln"]),
         ("S5", D["qa"]["(98000,2000) full"]["ln"]), ("S5", D["qa"]["(90000,10000) split"]["ln"]), ("S5", D["qa"]["(90000,10000) full"]["ln"])))

add("Tier layout: split beam recall cost and the 50000 row", "same layouts; m = 50000 outside the claim",
    "split minus full recall at ef 50 / ef 100; (50000,50000) split recall difference to the graph",
    f"sift128 (90000,10000): {S['qa']['(90000,10000) split']['splitfull']}; (50000,50000) split recall difference {S['qa']['(50000,50000) split']['d50']}/{S['qa']['(50000,50000) split']['d100']} ({S['qa']['(50000,50000) split']['bar']}). "
    f"dbpedia768 (90000,10000): {D['qa']['(90000,10000) split']['splitfull']}; (50000,50000) split {D['qa']['(50000,50000) split']['d50']}/{D['qa']['(50000,50000) split']['d100']} ({D['qa']['(50000,50000) split']['bar']})",
    "1 build per layout",
    refs(("S5", S["qa"]["(90000,10000) split"]["ln"]), ("S5", S["qa"]["(50000,50000) split"]["ln"]), ("S5", D["qa"]["(90000,10000) split"]["ln"]), ("S5", D["qa"]["(50000,50000) split"]["ln"])))

add("Tier layout: exact tail instead of a small segment", "one segment plus an exact fp32 tail of 2000 or 10000 vectors",
    "p50 at equal recall, ef 50 / ef 100 (bar 1.3)",
    f"sift128: tail 2000 {S['qa']['98000+tail 2000']['r50']}/{S['qa']['98000+tail 2000']['r100']} ({S['qa']['98000+tail 2000']['bar']}), tail 10000 {S['qa']['90000+tail 10000']['r50']}/{S['qa']['90000+tail 10000']['r100']} ({S['qa']['90000+tail 10000']['bar']}). "
    f"dbpedia768: tail 2000 {D['qa']['98000+tail 2000']['r50']}/{D['qa']['98000+tail 2000']['r100']} ({D['qa']['98000+tail 2000']['bar']}), tail 10000 {D['qa']['90000+tail 10000']['r50']}/{D['qa']['90000+tail 10000']['r100']} ({D['qa']['90000+tail 10000']['bar']}); "
    f"tail scan cost at ef 50: {S['t8']['us']} us ({S['t8']['ns']} ns per vector) on sift128, {D['t8']['us']} us ({D['t8']['ns']} ns per vector) on dbpedia768",
    "1 build per layout", refs(("S5", S["qa"]["98000+tail 2000"]["ln"]), ("S5", D["qa"]["98000+tail 2000"]["ln"]), ("S3", S["t8"]["ln"]), ("S4", D["t8"]["ln"])))

tb = S["bar"]["bar"], D["bar"]["bar"]
add("Tier layout Q-B (fix7): size-ratio trigger X, long phase", "`maxSegments` 2, `mergeFan` 2, `mergeTriggerRatio` X = 0.02 to 0.25, `tailLimit` 500 or 2000; paced inserts, 3000 turns of 20 (rate 400 per s sift128, 100 per s dbpedia768)",
    "fresh hit rate; insert p99; query p99 inside a merge over the quiet p99; rebuilt vectors per 1000 inserts; worker busy share; back-pressure waits",
    f"In-merge p99 over quiet p99 (bar 2.0): sift128 {S['t18_min']} to {S['t18_max']}, dbpedia768 {D['t18_min']} to {D['t18_max']}; {S['t18_nfail']} of {S['t18_valid']} and {D['t18_nfail']} of {D['t18_valid']} valid rows fail; fresh hit rate and insert p99 pass in all rows. "
    f"X = 0.10, tail 2000: rebuilt per 1000 {S['t18']['x0.10-t2000-L']['rebuilt']} / {D['t18']['x0.10-t2000-L']['rebuilt']} (bar {tb[0]} / {tb[1]}), busy {S['t18']['x0.10-t2000-L']['busy']} / {D['t18']['x0.10-t2000-L']['busy']}, back-pressure waits {S['t18']['x0.10-t2000-L']['bp']} / {D['t18']['x0.10-t2000-L']['bp']}, keeps up: {S['t18']['x0.10-t2000-L']['keeps']} / {D['t18']['x0.10-t2000-L']['keeps']}. "
    f"X = 0.10, tail 500: rebuilt per 1000 {S['t18']['x0.10-t500-L']['rebuilt']} / {D['t18']['x0.10-t500-L']['rebuilt']}, busy {S['t18']['x0.10-t500-L']['busy']} / {D['t18']['x0.10-t500-L']['busy']}, back-pressure waits {S['t18']['x0.10-t500-L']['bp']} / {D['t18']['x0.10-t500-L']['bp']}, keeps up: {S['t18']['x0.10-t500-L']['keeps']} / {D['t18']['x0.10-t500-L']['keeps']}. "
    f"X = 0.05, tail 2000: keeps up {S['t18']['x0.05-t2000-L']['keeps']} / {D['t18']['x0.05-t2000-L']['keeps']}; X = 0.02, tail 2000: {S['t18']['x0.02-t2000-L']['keeps']} / {D['t18']['x0.02-t2000-L']['keeps']}",
    "1 run per cell (sift128 / dbpedia768)",
    refs(("S5", S["t18"]["x0.10-t2000-L"]["ln"]), ("S5", S["t18"]["x0.10-t500-L"]["ln"]), ("S5", S["t18"]["x0.05-t2000-L"]["ln"]), ("S5", S["t18"]["x0.02-t2000-L"]["ln"]), ("S5", S["bar"]["ln"]),
         ("S5", D["t18"]["x0.10-t2000-L"]["ln"]), ("S5", D["t18"]["x0.10-t500-L"]["ln"]), ("S5", D["t18"]["x0.05-t2000-L"]["ln"]), ("S5", D["bar"]["ln"])))

add("Tier layout Q-B: cap 1 baseline, heavy phase", "`maxSegments` 1 (merge into the big segment at every seal), 6000 paced inserts, `tailLimit` 2000 or 500",
    "rebuilt vectors per 1000 inserts; worker busy share; back-pressure waits",
    f"sift128: tail 2000 rebuilt {S[('cap1h','2000')]['rebuilt']}, busy {S[('cap1h','2000')]['busy']}, waits {S[('cap1h','2000')]['bp']}; tail 500 rebuilt {S[('cap1h','500')]['rebuilt']}, busy {S[('cap1h','500')]['busy']}, waits {S[('cap1h','500')]['bp']} (bar {tb[0]}). "
    f"dbpedia768: tail 2000 rebuilt {D[('cap1h','2000')]['rebuilt']}, busy {D[('cap1h','2000')]['busy']}, waits {D[('cap1h','2000')]['bp']}; tail 500 rebuilt {D[('cap1h','500')]['rebuilt']}, busy {D[('cap1h','500')]['busy']}, waits {D[('cap1h','500')]['bp']} (bar {tb[1]}). "
    f"Same phase at X = 0.10, tail 2000: rebuilt {S[('x10h','2000')]['rebuilt']} / {D[('x10h','2000')]['rebuilt']}, with {S[('x10h','2000')]['big']} / {D[('x10h','2000')]['big']} merges into the big segment (the 6000 inserts stay under 10 percent of the big segment, so this phase never rewrites it). The scope note calls a heavy-phase write amplification figure a lower bound because the loop ended before the big merge finished",
    "1 run per cell",
    refs(("S6", S[("cap1h", "2000")]["ln"]), ("S6", S[("cap1h", "500")]["ln"]), ("S7", D[("cap1h", "2000")]["ln"]), ("S7", D[("cap1h", "500")]["ln"]), ("S6", S[("x10h", "2000")]["ln"]), ("S7", D[("x10h", "2000")]["ln"]), ("S14", CODE["lowerbound_ln"])))

add("Tier p99 under heavy inserts T13 (fix6, JVM)", "cap 2 or cap 8 (default), `tailLimit` 2000 or 500; 300 turns of 20 inserts; controls: no maintenance, no index activity",
    "loop p99 over the quiet p99 of the same JVM (bar 2.0); status over 5 JVMs",
    f"sift128 median ratio: c2t2000 {S[('t13','c2t2000')]['med']} ({S[('t13','c2t2000')]['status']}), c2t500 {S[('t13','c2t500')]['med']} ({S[('t13','c2t500')]['status']}), c8t2000 {S[('t13','c8t2000')]['med']} ({S[('t13','c8t2000')]['status']}), c8t500 {S[('t13','c8t500')]['med']} ({S[('t13','c8t500')]['status']}); "
    f"no maintenance {S[('t13','nomaint')]['med']} ({S[('t13','nomaint')]['status']}), no index activity {S[('t13','dry')]['med']} ({S[('t13','dry')]['status']}). "
    f"dbpedia768: c2t2000 {D[('t13','c2t2000')]['med']} ({D[('t13','c2t2000')]['status']}), c2t500 {D[('t13','c2t500')]['med']} ({D[('t13','c2t500')]['status']}), c8t2000 {D[('t13','c8t2000')]['med']} ({D[('t13','c8t2000')]['status']}), c8t500 {D[('t13','c8t500')]['med']} ({D[('t13','c8t500')]['status']})",
    "5 fresh JVMs per arm",
    refs(("S8", S[("t13", "c2t2000")]["ln"]), ("S8", S[("t13", "c8t2000")]["ln"]), ("S8", S[("t13", "nomaint")]["ln"]), ("S8", S[("t13", "dry")]["ln"]), ("S9", D[("t13", "c2t2000")]["ln"]), ("S9", D[("t13", "c8t2000")]["ln"])))

add("Warm-up control T21 and rerun (JVM)", "150 untimed warm turns before the timed loop; cap 2 arms", "median loop p99 over quiet p99",
    f"sift128: c2t2000 {S[('t21','c2t2000')]['med']} ({S[('t21','c2t2000')]['status']}) vs warm {S[('t21','c2t2000-warm')]['med']} ({S[('t21','c2t2000-warm')]['status']}); c2t500 {S[('t21','c2t500')]['med']} ({S[('t21','c2t500')]['status']}) vs warm {S[('t21','c2t500-warm')]['med']} ({S[('t21','c2t500-warm')]['status']}); "
    f"rerun of c2t500-warm over {F['rerun']['valid']} JVMs: median {F['rerun']['med']}, {F['rerun']['above']} runs above 2.0, status {F['rerun']['status']}. "
    f"dbpedia768: c2t2000 {D[('t21','c2t2000')]['med']} ({D[('t21','c2t2000')]['status']}), warm {D[('t21','c2t2000-warm')]['med']} ({D[('t21','c2t2000-warm')]['status']})",
    "5 JVMs per arm; rerun 10",
    refs(("S10", S[("t21", "c2t2000")]["ln"]), ("S10", S[("t21", "c2t500-warm")]["ln"]), ("S11", F["rerun"]["ln"]), ("S10", D[("t21", "c2t2000-warm")]["ln"])))

add("Merge-latency diagnostic T31 to T36 (fix10me, JVM, sift128 only)", "arm `m0` = the X = 0.10, tail 2000 long-phase cell; controls with no inserts and no merges (`d400` paced, `d0` unpaced)",
    "loop p99 over the unpaced quiet p99; in-merge p99 over clean-steady p99; GC overlap",
    f"`d400` (one segment, no inserts, no merges, paced like the loop): {F['d400']['lo']} to {F['d400']['hi']} ({F['d400']['status']} 2.0); `d0` (unpaced): {F['d0']['lo']} to {F['d0']['hi']} ({F['d0']['status']}); `m0`: total {F['m0']['ft_lo']} to {F['m0']['ft_hi']}, in-merge over clean {F['m0']['fm_lo']} to {F['m0']['fm_hi']}; "
    f"insert-and-tail arm `st1` over `d400`, turns 0-99 / 100-199 / 200-299: {F['fins']['0-99']['v']} / {F['fins']['100-199']['v']} / {F['fins']['200-299']['v']}; merge-specific: {F['t33']['v']}; {F['t35']['v']} (relative risk {F['t35rr']['rr']})",
    "5 fresh JVMs per arm",
    refs(("S12", F["d400"]["ln"]), ("S12", F["d0"]["ln"]), ("S12", F["m0"]["ln"]), ("S12", F["fins"]["0-99"]["ln"]), ("S12", F["t33"]["ln"]), ("S12", F["t35"]["ln"])))

N = F["native"]
add("Native rung stage 1 (sift128, native image against JVM)", "same cells in a GraalVM native image (N-V) and on the JVM (J-G1); layouts one segment, (98000,2000) split, one segment plus tail 500",
    "p99 ratio of the heavy-phase cells; p50 ratio N-V over J-G1",
    f"p99 over quiet, c8t2000: N-V {N[('c8t2000','N-V')]['ratios']} ({N[('c8t2000','N-V')]['status']}), J-G1 {N[('c8t2000','J-G1')]['ratios']} ({N[('c8t2000','J-G1')]['status']}); "
    f"c2t500: N-V {N[('c2t500','N-V')]['ratios']} ({N[('c2t500','N-V')]['status']}), J-G1 {N[('c2t500','J-G1')]['ratios']} ({N[('c2t500','J-G1')]['status']}). "
    f"p50 N-V over J-G1 {N['q'][0]} to {N['q'][1]} over the six layout cells. p50 ranges at ef 50, N-V: one segment {N[('T1-200','50')]['nv']}, (98000,2000) split {N[('T2s-200','50')]['nv']}, one segment plus tail 500 {N[('T1t-200','50')]['nv']} us",
    "5 fresh runs per cell",
    refs(("S13", N[("c8t2000", "N-V")]["ln"]), ("S13", N[("c2t500", "N-V")]["ln"]), ("S13", N[("c2t500", "J-G1")]["ln"]), ("S13", N[("T1-200", "50")]["ln"]), ("S13", N[("T2s-200", "50")]["ln"]), ("S13", N["verdict"]["ln"])))

sc = F["scale"]
big_r = sc["recall.jsonl"]["big"]
big_m = sc["mixed.jsonl"]["big"]
add("Scale and platform check (script over the result files)", "rows of `recall.jsonl` and `mixed.jsonl` with n of 1,000,000 or more", "which index types have rows at 1M; any `tier_*` column at 1M",
    f"recall.jsonl: {sc['recall.jsonl']['total']} rows, rows at n >= 1M by index type {big_r}, with a `tier_*` column: {sc['recall.jsonl']['tier_big']}; mixed.jsonl: {sc['mixed.jsonl']['total']} rows, at n >= 1M {big_m}, with a `tier_*` column: {sc['mixed.jsonl']['tier_big']}",
    "n/a", f"results/recall.jsonl and results/mixed.jsonl in {RESULTS.rsplit('/results', 1)[0]} (counted here), queue lines S14:L{CODE['queue1m_ln']}")

# ---------------------------------------------------------------- the decision note
R = dict(default=1, t7=2, t6=3, caps=4, build=5, layout=6, splitcost=7, tail=8, ratio=9, cap1heavy=10, p99=11, warm=12, diag=13, native=14, scale=15)
assert E[R['diag'] - 1][0].startswith('Merge-latency') and E[R['native'] - 1][0].startswith('Native rung') and E[R['scale'] - 1][0].startswith('Scale')
bar_s, bar_d = S["bar"]["bar"], D["bar"]["bar"]
rs_, rd_ = S["bar"]["rate"], D["bar"]["rate"]
sp_s, sp_d = S["bar"]["speed"], D["bar"]["speed"]
x10s, x10d = S["t18"]["x0.10-t2000-L"], D["t18"]["x0.10-t2000-L"]
x10st, x10dt = S["t18"]["x0.10-t500-L"], D["t18"]["x0.10-t500-L"]
d90s, d90d = S["qa"]["(90000,10000) split"], D["qa"]["(90000,10000) split"]
d90sf, d90df = S["qa"]["(90000,10000) full"], D["qa"]["(90000,10000) full"]
d98df, d98ds = D["qa"]["(98000,2000) full"], D["qa"]["(98000,2000) split"]
d50s, d50d = S["qa"]["(50000,50000) split"], D["qa"]["(50000,50000) split"]

W = []
w = W.append
w(f"# tiervec issue #4: default merge policy, what the measurements decide ({CODE['stamp']})")
w("")
w(f"Written by `tiervec-4-merge-policy-decision-20261110.py` from the result notes and reports named in the source key; every figure in the tables is a cell or a regex capture from those files (source id and line number beside it) or a min, max or count computed by that script. Hand-written text carries only thresholds quoted from the pre-registered rules, estimates quoted from the scope note, and arithmetic on cells. tiervec HEAD when read: `{CODE['tv_head']}`. Nothing was run, built or posted. Companion: `tiervec-4-merge-policy-comment-draft.md` (not posted).")
w("")
w("## (a) The question and the two policies as the code defines them")
w("")
w("Issue humemai/tiervec#4 asks which merge policy should be the default in `TieredIndex.Config.defaults()`: the current count rule, or one large segment plus a small recent one. Its acceptance test needs recall and latency at equal recall against one sealed graph, tail latency while writes and merges run, build and merge time, write amplification, resident memory, a write amplification bound written into the issue before the study, and a sweep of `smallLimit` and `tailLimit` over small collections. The issue has no comments and no bound written.")
w("")
w(f"**Policy A, the current default** (`TieredIndex.java:{CODE['defaults']}`): `tailLimit` 2000, `tailAgeMs` 60000, `smallLimit` 1000, `maxSegments` 8, `mergeFan` 4, `deadFraction` 0.3, `mergeRatePerSec` 50000, `hardTailFactor` 4, `tailQuant` NONE, `buildThreads` `max(1, min(4, cpus - 1))`, `splitBeam` false, `mergeTriggerRatio` 0.0 (off). `pickMerge` (`TieredIndex.java:{CODE['pick']}`): the ratio block is skipped; when the segment count `ns` exceeds `maxSegments` the `k` smallest segments by live rows are rebuilt into one, `k = max(2, ns - maxSegments + 1, min(mergeFan, ns))` (line {CODE['kform']}). Every search runs the full beam `ef` in every segment. After a 100k bulk load this leaves {S[('def','50')]['segs']} segments ({S[('def','50')]['sizes']}).")
w("")
w(f"**Policy B, one large segment plus a small recent one**: no new code, three existing knobs. `maxSegments` 2 and `mergeFan` 2 keep at most one small segment next to the big one; `mergeTriggerRatio` X above 0 makes the segment with the most live rows the big one, excludes it from the count rule (lines {CODE['ratio_if']} and {CODE['excl_if']}), and merges ALL segments into one when the live rows of the others exceed X times the big one (the big segment is rewritten about (1 + X) / X vectors per inserted vector on top of the small merges, `docs/DESIGN.md`); `splitBeam` true gives segment `s` the beam `max(k, ceil(ef * rows(s) / rows of all searched segments))`. The variants measured: B0 `maxSegments` 1 (the count rule includes the big segment, so a merge happens at every seal, called cap 1), B1 `maxSegments` 2, `mergeFan` 2 (cap 2), B2 B1 plus X in 0.02, 0.05, 0.10, 0.25, each with the full or the split beam.")
w("")
w(f"Code reading, not measured: with `maxSegments` 2 and the default `mergeFan` 4 and no ratio trigger, `ns` = 3 gives `k = max(2, 2, min(4, 3))` = 3, so all three segments merge and the big one is rewritten at every third segment. The measured cap 2 and ratio arms therefore set `mergeFan` 2 (`PREREGISTRATION.md`, arms of the layout study). With `mergeFan` 2 and no ratio trigger nothing bounds the size of the small segment: it absorbs every new seal until it is about as large as the big one. The ratio trigger is what keeps the layout at (n - m, m) with m at most X times n. `pickMerge` in `tiervec` main and in the harness copy used for all measurements below: {'identical text' if CODE['same_pick'] else 'DIFFERENT text, diff before trusting any row'} (compared by script, `{CODE['harness_path']}`).")
w("")
w("## (b) Evidence table")
w("")
w("All figures are p50 or p99 query latency in microseconds, recall@10, or ratios, as labelled in the cell. Every tiervec figure below is JVM (JDK 25, Vector API) at n = 100000 on one laptop, except the native row (GraalVM native image, sift128 only). `n` says how many builds or fresh JVMs stand behind a cell. A p50 at equal recall is the tier p50 over the plain graph tier p50 interpolated at the tier's recall. Memory: see the table after this one.")
w("")
w("| # | study | what it varied | what it measured | numbers | n | source |")
w("|---|---|---|---|---|---|---|")
for i, (st, va, me, nu, n_, so) in enumerate(E, 1):
    w(f"| {i} | {st} | {va} | {me} | {nu} | {n_} | {so} |")
w("")
w("Memory and build cost of the two-segment layout against the plain graph tier (layout study, one build each; `held MB` is the bytes the index holds, `anon MB` is the JVM resident anonymous memory after the build and includes heap the builds left behind, so it is not an index size):")
w("")
w("| dataset | arm | held MB | anon MB after build | build s | source |")
w("|---|---|---|---|---|---|")
for ds_, f_ in (("sift128", S), ("dbpedia768", D)):
    for nm in ("graph tier", "(90000,10000) split"):
        q = f_["qa"][nm]
        w(f"| {ds_} | {nm} | {q['held']} | {q['anon']} | {q['build']} | {ref('S5', q['ln'])} |")
w("")
w("Source key (paths relative to `.notes/bench/`):")
w("")
for k in sorted(SRC, key=lambda s: int(s[1:])):
    w(f"- {k}: `{SRC[k].replace(B + '/', '')}`")
w(f"- Code: `{JAVA_MAIN.replace('$REPOS/humemai/', '')}` (tiervec `{CODE['tv_head']}`), `tiervec/docs/DESIGN.md`, harness copy `{CODE['harness_path']}`.")
w("")
w("## (c) What the evidence supports and what it does not")
w("")
w("**Supported (all descriptive under `docs/ROADMAP.md` unless the n column says 5 or more).**")
w("")
w(f"1. The current default is the slowest layout that was tried. After a bulk load it leaves {S[('def','50')]['segs']} segments, and its p50 at equal recall is {S[('def','50')]['r_eq']}x (sift128) and {D[('def','50')]['r_eq']}x (dbpedia768) the plain graph at ef 50 (row 1). The cost rises linearly with the segment count (row 2: R^2 {S['t7fit']['r2']} and {D['t7fit']['r2']}), and merging to one segment removes it (row 3). The same default layout built in two separate runs gave p50 {S[('def','50')]['p50']} and {S['nat']['p50']} us on sift128. Because each cell is n=1 this is a description, not a 1.3x claim under the ROADMAP rule; the mechanism (every segment runs a full beam) and the dose response make it very unlikely to reverse.")
w(f"2. Of the caps, only cap 1 holds the 1.3 bar on both datasets; cap 2 holds on sift128 ({cap_pair(S,'c2')}) and fails on dbpedia768 ({cap_pair(D,'c2')}) with the full beam (row 4). Cap 1 pays for it in build time and rewrite: {S[('build','c1')]['build_s']} s against {S[('build','def')]['build_s']} s (sift128) and {D[('build','c1')]['build_s']} s against {D[('build','def')]['build_s']} s (dbpedia768) for the base build (row 5), and under paced inserts it does not keep up at the registered rates: rebuilt per 1000 inserts at tail 2000: {S[('cap1h','2000')]['rebuilt']} on sift128 and {D[('cap1h','2000')]['rebuilt']} on dbpedia768, against bars of {bar_s} and {bar_d}, worker busy {S[('cap1h','500')]['busy']} and {D[('cap1h','500')]['busy']} at tail 500 (row 10). The rewrite cost scales with n, so cap 1 may be fine at agent-sized collections; nothing below 100k was measured.")
w(f"3. One big plus one small segment stays inside the p50 and recall bars at m up to 10 percent of n when the beam is split: worst split cell {S['worst_split_ratio_s']} (sift128) and {D['worst_split_ratio_s']} (dbpedia768) against 1.3, worst recall difference {S['worst_split_drec_s']} and {D['worst_split_drec_s']} against -0.01 (row 6). On dbpedia768 the split beam is needed: the full beam on the same layout reads {d98df['r50']}/{d98df['r100']} at m = 2000 and {d90df['r50']}/{d90df['r100']} at m = 10000, the split beam {d98ds['r50']}/{d98ds['r100']} and {d90d['r50']}/{d90d['r100']}. On sift128 the full beam also holds. The split beam costs recall against the full beam on the same layout, {d90s['splitfull']} (sift128) and {d90d['splitfull']} (dbpedia768) at m = 10000 (row 7).")
w(f"4. An exact tail of 2000 vectors instead of a small segment fails the bar on dbpedia768 ({D['qa']['98000+tail 2000']['r50']}) and is near it on sift128 ({S['qa']['98000+tail 2000']['r50']}); 10000 fails on both (row 8). The tail is a latency cost per vector held ({S['t8']['ns']} and {D['t8']['ns']} ns), not only a memory one.")
w(f"5. The size-ratio trigger at X = 0.10 with tail 2000 keeps up with the registered insert rates: rebuilt per 1000 inserts {x10s['rebuilt']} (sift128) and {x10d['rebuilt']} (dbpedia768) against bars of {bar_s} and {bar_d}, busy {x10s['busy']} and {x10d['busy']}, no back-pressure wait (row 9). Tail 500 does not (waits {x10st['bp']} and {x10dt['bp']}). X = 0.02 does not keep up in either dataset at tail 2000; X = 0.05 keeps up on sift128: {S['t18']['x0.05-t2000-L']['keeps']}; on dbpedia768: {D['t18']['x0.05-t2000-L']['keeps']}.")
w(f"6. Merges do not explain the p99 inflation. On sift128 over 5 fresh JVMs an idle one-segment index paced like the loop already reads {F['d400']['lo']} to {F['d400']['hi']} times its unpaced quiet p99, the unpaced loop {F['d0']['lo']} to {F['d0']['hi']}, the `m0` cell {F['m0']['ft_lo']} to {F['m0']['ft_hi']}, and the in-merge p99 sits at {F['m0']['fm_lo']} to {F['m0']['fm_hi']} of the clean-steady p99; GC is excluded (row {R['diag']}). On the native image the heavy-phase p99 ratios are below 2.0 where the JVM's are split or above (row {R['native']}). The T18 bar of 2.0 compares a paced loop with an unpaced baseline, so its {S['t18_nfail']} of {S['t18_valid']} and {D['t18_nfail']} of {D['t18_valid']} failures (row 9) are not evidence against the layout. They show pacing plus the insert state: the diagnostic's insert-and-tail arm reads {F['fins']['0-99']['v']} times the paced no-insert arm in turns 0 to 99 (warm-up included) and {F['fins']['100-199']['v']} and {F['fins']['200-299']['v']} in the later buckets (row {R['diag']}), a cost of live inserts and the exact tail that the confirmation run has to keep in view.")
w("")
w("**Not supported, or not measured.**")
w("")
w("- No figure here may be quoted outside the notes as a 1.3x claim: every layout and policy cell is one build or one run (`docs/ROADMAP.md`: at least five runs in fresh JVMs; the layout study's own T20 lists none of its cells as repeated). Only rows 11 to 14 have 5 or more JVMs, and of those only row 14 measures layout search cost (sift128 on the native image, three layouts, not m = 10000, not dbpedia768).")
w("- The layout the policy builds under inserts has no recall or equal-recall latency row. The Q-A layouts are forced by hand (`mergeAll`, sealed layouts), the Q-B long-phase rows record freshness and latency but no recall. The step from \"(90000,10000) holds\" to \"what `mergeTriggerRatio` 0.10 leaves after the paced inserts of the long phase (3000 turns of 20) holds\" is argued, not measured. The margin is thin where it matters: dbpedia768 at m = 10000 reads "
  f"{d90d['r50']}/{d90d['r100']} against 1.3 and a recall difference of {d90d['d50']}/{d90d['d100']} against -0.01.")
w(f"- The p99 bar (T18) is neither passed nor failed: the baseline mismatch of row {R['diag']} means the cell must be re-scored against a paced quiet baseline (DECISIONS.md #278 (b), line {CODE['p6a_ln']}, names it prerequisite P6a), and that baseline does not exist in the harness yet. The diagnostic ran on sift128 only; dbpedia768 was not repeated.")
w("- Write amplification bound: the issue asks for the bound to be written before the study and it is not there. The only bound that exists is the keep-up bar written into the layout study: rebuilt vectors per 1000 inserts at most 0.8 x merge speed x (1000 / insert rate), which is "
  f"0.8 x {sp_s} x 1000 / {rs_} = {bar_s} on sift128 and {bar_d} on dbpedia768 (merge speeds taken from the cap 1 build), with worker busy share at most 0.8 and no back-pressure wait. This is a derived bar, not a number you chose.")
w("- Bulk load under the ratio trigger: the Q-B arms start from a base already merged into one segment (`mergeAll`), so the cost of reaching the layout from a bulk load is unmeasured. The nearest figure is cap 1 (row 5), which merges the whole index at the end of a load.")
w(f"- Scale and dimensions: n = 100000 on 128 and 768 dimensions only. The result files hold rows at 1M for the flat and graph tiers, none for the tiered index (row 15); the 1M tier groups for 128 and 1536 dimensions are queued behind the checkpoint and not run (`tiervec-scope-now-next-later-20261108.md:{CODE['queue1m_ln']}`); no 1536-dimension layout row exists. No collection below 100000 was measured, so the `smallLimit` and `tailLimit` sweep of the acceptance test has no data and the exact-scan-below-N rule has no measured basis.")
w("- Platform: all layout and policy rows are the JVM. Native has stage 1 on sift128 only (row 14, 5 runs per cell, three layouts, two p99 cells); stage 2 on dbpedia768 is queued. A native p50 is 1.26 to 1.31 times the JVM's on the same cells, so the bars may need a platform line.")
w(f"- Memory: held bytes of the two-segment layout are below the plain graph tier's ({S['qa']['(90000,10000) split']['held']} against {S['qa']['graph tier']['held']} MB on sift128, {D['qa']['(90000,10000) split']['held']} against {D['qa']['graph tier']['held']} on dbpedia768); the anon figures after the build are higher for the two-segment layout (second table) but include heap garbage of the builds and one JVM per cell, so no memory claim follows. The acceptance test's resident-memory column has no controlled measurement.")
w("- Deletes and replaces: none of these rows deleted or replaced a vector (`dead` is 0 in every row, tier-latency note section 2), so the policy under `deadFraction` compaction is untested.")
w("- One machine, one seed, one insert rate per dataset.")
w("")
w("## (d) Recommendation")
w("")
w("**The default should become one large segment plus one small recent one: `Config.defaults().withMaxSegments(2).withMergeFan(2).withMergeTriggerRatio(0.10).withSplitBeam(true)`, with `tailLimit` 2000 and `smallLimit` 1000 unchanged.** It should not be flipped until the run in (e) is read, because the issue's own acceptance test and the layout study's pre-registered readings (T19: no default is proposed when T18 fails; T20: no 1.3x figure leaves the notes below 5 JVMs) both block it on today's evidence. Until then `Config.defaults()` stays as it is and DESIGN.md should say what the measurements say about it.")
w("")
w("Why this arm and not its neighbours:")
w("")
w("- Against policy A: A is the worst arm measured (row 1 to 3) and its cost grows with every segment it leaves. This part of the decision is firm.")
w(f"- Against cap 1 (`maxSegments` 1): cap 1 is the p50 reference, but it rewrites the whole index at every seal, builds {S[('build','c1')]['build_s']} s against {S[('build','c2')]['build_s']} s for cap 2 on sift128, and does not keep up at the registered rates at n = 100000 (row 10). It is the fallback below.")
w(f"- Against cap 2 without a ratio trigger: nothing bounds the small segment, and the layout study showed that a 50 percent small segment fails on recall even with the split beam ((50000,50000) split: recall difference {d50s['d50']} on sift128 and {d50d['d50']} on dbpedia768, row 7). X = 0.10 is the largest ratio inside the measured claim grid.")
w(f"- Against X = 0.02 and 0.05: they rewrite the big segment more often (merges into the big segment at tail 2000 for X = 0.02, 0.05 and 0.10: {S['t18']['x0.02-t2000-L']['big']}, {S['t18']['x0.05-t2000-L']['big']} and {S['t18']['x0.10-t2000-L']['big']} on sift128, {D['t18']['x0.02-t2000-L']['big']}, {D['t18']['x0.05-t2000-L']['big']} and {D['t18']['x0.10-t2000-L']['big']} on dbpedia768) and do not both keep up (X = 0.02 fails to keep up on both datasets, X = 0.05 on dbpedia768; row 9). X = 0.25 maps to m = 50000, outside the claim.")
w(f"- Against `splitBeam` false: on sift128 the full beam holds too, but on dbpedia768 it fails the bar at m = 2000 and 10000 (row 6), and the split beam is what makes the layout viable at 768 dimensions. The cost is recall, {d90s['splitfull']} and {d90d['splitfull']} at m = 10000.")
w("- Tail: keep 2000. Tail 500 does not keep up under X = 0.10 (row 9); the exact tail has a latency cost per vector (row 8) that smaller gap 1 in (e) should price, but it is not what decides this issue.")
w("")
w("**The condition that reverses it.** If the confirmation run in (e) shows, in 5 of 5 fresh JVMs, on either dataset, that the layout this policy leaves has p50 at equal recall above 1.3 times the sealed graph's or recall more than 0.01 below it at ef 50 or 100, or that it fails the keep-up bar at the registered rate, then the default becomes cap 1 (`maxSegments` 1) for collections up to the size where its rewrite keeps up, and policy B stays an opt-in. If it holds on one dataset only, ship nothing and report the split.")
w("")
w("## (e) Missing evidence, as runs")
w("")
w("**The one run that settles the default.** A pre-registered confirmation study on sift128 and dbpedia768, n = 100000, JVM first, with these arms: A (current default), B0 (`maxSegments` 1), B2 (`maxSegments` 2, `mergeFan` 2, `mergeTriggerRatio` 0.10) with `splitBeam` off and on; `tailLimit` 2000; 5 fresh JVMs per arm (10 for any cell the T21 rerun rules would send to a rerun). Each JVM: (1) bulk-load 100000 vectors through the default flow, with no `mergeAll`, record build seconds, merge write amplification and RSS; (2) record a PACED quiet p99 baseline (the paced idle loop of the merge diagnostic, DECISIONS.md #278 (b), prerequisite P6a); (3) run the long phase of 3000 turns of 20 inserts and 4 queries at the registered rate, settle, record in-merge and clean p99 against the paced baseline, rebuilt vectors per 1000 inserts, busy share, back-pressure waits; (4) build one sealed graph over the same vectors and run the recall sweep at ef 50 and 100 on the layout the policy left. Bars, written before the run: p50 at equal recall at most 1.3 times the sealed graph, recall within 0.01, keep-up as defined in (c), in-merge p99 at most 2.0 times the PACED baseline, fresh hit rate 1.000. B2 replaces A if it meets every bar in every JVM on both datasets; otherwise B0. "
  f"If time is short the decisive cell is dbpedia768 only, arms A, B2 split off and B2 split on, because its margin is the thin one (row 6 and 7). Cost: the layout study took about 45 minutes (sift128) and about 3 hours (dbpedia768) at n=1 per cell by its own estimate (`tiervec-scope-now-next-later-20261108.md:{CODE['layout_est_ln']}`); this study has more arms and 5 JVMs per arm, so it is an overnight job on the untimed lane at best, and it needs the paced-baseline rule and the bulk-load flow added to the harness first.")
w("")
w("Smaller gaps, each its own study:")
w("")
w("1. `smallLimit` and `tailLimit` over small collections, as the issue asks: n in 1000, 3000, 10000 and 30000, `smallLimit` in 0, 1000, 5000 and 20000, `tailLimit` in 250, 500 and 2000; exact scan against graph at equal recall, 5 JVMs for any cell within 1.3 of the bar. It also tells whether cap 1 is affordable at agent sizes.")
w("2. Native stage 2 (dbpedia768, queued) and a native run of the confirmation study; the native image is what most embedded users get.")
w("3. The tier group at 1M for 128 and 1536 dimensions (queued): X x big is 100000 vectors at 1M, so the rewrite and the keep-up bar change by an order of magnitude.")
w("4. The same layouts with deletes and replaces (`deadFraction`, `segFilter`) once a delete-heavy workload is chosen.")
w("5. A controlled resident-memory measurement per arm (peak and steady, one JVM, fixed heap), because the anon column here is confounded.")
w("")
note_txt = "\n".join(W) + "\n"

# ---------------------------------------------------------------- the comment draft
C = []
c = C.append
c("DRAFT, NOT POSTED. For humemai/tiervec#4. Review before posting; items for you to confirm are listed under the rule below the comment body.")
c("")
c("---")
c("")
c("I read the results I have for this issue. The current default (`maxSegments` 8, `mergeFan` 4) should not stay, and my candidate for the new default is one large segment plus one small recent one: `maxSegments` 2, `mergeFan` 2, `mergeTriggerRatio` 0.10, `splitBeam` true, with `tailLimit` 2000 and `smallLimit` 1000 unchanged. I am not changing `Config.defaults()` yet: every cell in the table below is a single build or run on the JVM at 100k vectors, the layouts were built by hand and not by the policy, and the write amplification bound this issue asks for was never written down.")
c("")
c(f"The bound, written before the confirmation run: rebuilt vectors per 1000 inserts at most 0.8 x merge speed x (1000 / insert rate), which is {bar_s} on sift128 (400 inserts per second) and {bar_d} on dbpedia768 (100 per second), with worker busy share at most 0.8 and no back-pressure wait.")
c("")
c("| arm (100k vectors, one build or run per cell) | sift128 | dbpedia768 |")
c("|---|---|---|")
c(f"| current default, p50 at equal recall over the plain graph (ef 50) | {S[('def','50')]['r_eq']} with {S[('def','50')]['segs']} segments | {D[('def','50')]['r_eq']} with {D[('def','50')]['segs']} segments |")
c(f"| `maxSegments` 1, same measure (ef 50 / ef 100) | {cap_pair(S,'c1')} | {cap_pair(D,'c1')} |")
c(f"| `maxSegments` 2, full beam, same measure (ef 50 / ef 100) | {cap_pair(S,'c2')} | {cap_pair(D,'c2')} |")
c(f"| layout (90000, 10000), split beam, same measure | {d90s['r50']} / {d90s['r100']} | {d90d['r50']} / {d90d['r100']} |")
c(f"| same layout, full beam | {d90sf['r50']} / {d90sf['r100']} | {d90df['r50']} / {d90df['r100']} |")
c(f"| split beam recall cost against the full beam, same layout | {d90s['splitfull']} | {d90d['splitfull']} |")
c(f"| `maxSegments` 1, 300 turns of 20 paced inserts, rebuilt vectors per 1000 (tail 2000, a lower bound) | {S[('cap1h','2000')]['rebuilt']} | {D[('cap1h','2000')]['rebuilt']} |")
c(f"| `mergeTriggerRatio` 0.10, 3000 turns of 20 paced inserts, rebuilt per 1000 (tail 2000), keeps up | {x10s['rebuilt']}, {x10s['keeps']} | {x10d['rebuilt']}, {x10d['keeps']} |")
c("")
c(f"What the table says: the current default leaves {S[('def','50')]['segs']} segments after a bulk load and every search pays a full beam in each, about {S['t7fit']['b']} microseconds per extra segment on sift128 and {D['t7fit']['b']} on dbpedia768 at ef 50. `maxSegments` 1 matches the plain graph but rewrites the whole index at every seal and does not keep up at the rates above. The two paced rows are different phases, and the first is a lower bound because that phase ends before the last big merge finishes, so the comparison understates the gap. The unbalanced layout stays inside a ratio of 1.3 and a recall difference of 0.01 for a small segment up to 10 percent of the big one, and on dbpedia768 only with the split beam. With `mergeTriggerRatio` 0.10 and tail 2000 the worker keeps up on both datasets; tail 500 does not.")
c("")
c(f"The p99 bar I set (in-merge p99 at most 2.0 times the quiet p99) failed in all {S['t18_valid']} and {D['t18_valid']} long-phase rows, from {S['t18_min']} to {S['t18_max']} on sift128 and {D['t18_min']} to {D['t18_max']} on dbpedia768. I do not read that against this policy. Over 5 fresh JVMs on sift128 an idle one-segment index with no inserts and no merges, paced like the loop, already reads {F['d400']['lo']} to {F['d400']['hi']} times the unpaced quiet p99, the in-merge p99 sits at {F['m0']['fm_lo']} to {F['m0']['fm_hi']} of the clean p99, and GC is excluded. The bar compares a paced loop with an unpaced baseline, so I will re-score it against a paced baseline.")
c("")
c("What I do not have: the recall and latency of the layout the policy actually leaves after a long insert stream (the layouts above were sealed by hand), anything below 100k vectors, so the `smallLimit` and `tailLimit` sweep is still open, the tiered index at 1M or at 1536 dimensions, a delete-heavy workload, a controlled memory figure, and native numbers beyond sift128. None of the cells in the table has the 5 fresh JVMs that `docs/ROADMAP.md` asks for before a 1.3x claim, so read the numbers as description.")
c("")
c("I would revert to `maxSegments` 1 for small collections, and keep this policy opt-in, if the confirmation run shows the policy-built layout above 1.3 times the sealed graph's p50 at equal recall, more than 0.01 below its recall, or failing the keep-up bar, in 5 of 5 JVMs on either dataset.")
c("")
c("I can run that confirmation study on both datasets (current default, `maxSegments` 1, and `mergeTriggerRatio` 0.10 with the split beam off and on, 5 fresh JVMs per arm, paced baseline, sealed graph as the reference) and post the full tables here when it finishes; tell me if you want a different ratio or a different bound before I start.")
c("")
c("---")
c("")
c("For you to confirm before posting (not part of the comment):")
c("")
c("- The write amplification bound in the second paragraph is the keep-up bar derived in the layout study, not a number you chose. The issue says it is yours to write; change it there if you want another.")
c("- The issue says measurements are published with the harness and not copied into the issue. This draft carries six rows of a summary table from the internal notes; the harness is not in the tiervec repo yet. Drop the table if you want to keep that rule literally.")
c("- The numbers come from `.notes` studies (private, no remote). Posting them is your per-item permission step.")
c("- The comment commits you to a run that needs the paced-baseline rule and the bulk-load flow added to the harness first.")
c("")
comment_txt = "\n".join(C) + "\n"

open(OUT_NOTE, "w", encoding="utf-8").write(note_txt)
open(OUT_COMMENT, "w", encoding="utf-8").write(comment_txt)

# ---------------------------------------------------------------- checks
srcblob = "\n".join("\n".join(lines(k)) for k in SRC) + "\n".join(java) + design_txt
srcblob += "\n".join(open(SRC["S12"], encoding="utf-8").read().split("\n"))
bad = []
for name, txt in (("note", note_txt), ("comment", comment_txt)):
    body = txt
    for tok in sorted(set(re.findall(r"(?<![\w.])\d+\.\d+(?![\w])|(?<![\w.,])\d{4,}(?![\w.])", body))):
        if tok not in srcblob:
            bad.append((name, tok))
em = [n for n, t in (("note", note_txt), ("comment", comment_txt)) if ", " in t or "–" in t]
print("em/en dash in:", em)
print("numeric tokens not found verbatim in any source file:", bad)
print("same pickMerge:", CODE["same_pick"])
print("note lines:", len(W), "comment lines:", len(C))
