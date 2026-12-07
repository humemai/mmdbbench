import re, statistics
rows = []
for l in open("est_lines.txt"):
    m = re.match(r"(\d+):\s+\[\d+/\d+\] (\S+) ([0-9.]+)s .*-> (\S+)", l)
    ln, rid, sec, res = int(m.group(1)), m.group(2), float(m.group(3)), m.group(4)
    rows.append((ln, rid, sec, res))
def cell(rid):
    c = "pgwire" if "clientpgwire" in rid else ("lean" if "clientlean" in rid else "official")
    base = re.sub(r"_client(lean|pgwire)", "", rid)
    return base, c
# pass-1 originals (all three clients, 2026-11-07 jvm and 2026-11-08 native): line windows of the qV03/qV04 and qN03/qN04 stages
JV, NA = (94100, 94400), (95800, 96050)
def win(w): return [r for r in rows if w[0] <= r[0] <= w[1]]
def pass1(w, with_mp=True):
    d = {}
    seq = {}
    for ln, rid, sec, res in win(w):
        base, c = cell(rid)
        if c == "pgwire": continue
        if res != "ok": continue   # native strict: server_not_ready, not a target (strict native is the catch-up strict stage)
        r1 = re.sub(r"_r1", "_r", base)
        key = (base, c)
        seq.setdefault(key, []).append(sec)   # a second occurrence is the multipass overlay of the dense cell
        d[key] = seq[key]
    return d
def per_rep(w):
    d = pass1(w)
    out = {}
    for (base, c), secs in d.items():
        name = ("oltp strict" if base.endswith("_dstrict") else "oltp" if "_oltp_" in base else "olap" if "_olap_" in base else "search")
        out.setdefault(name, 0.0)
        out[name] += secs[0]
        if name == "search" and len(secs) > 1:
            out["search multipass"] = out.get("search multipass", 0.0) + secs[1]
    return out
jvm, nat = per_rep(JV), per_rep(NA)
# the pgwire twin at reps 2 and 3 from the catch-up (2026-11-12), by line windows of the four twin-only passes
tw = {"jvm": [], "native": []}
for ln, rid, sec, res in rows:
    base, c = cell(rid)
    if c != "pgwire" or not re.search(r"_r[23](_dstrict)?$", base): continue
    arm = "jvm" if (102800 <= ln <= 103000 or 103600 <= ln <= 103850) else "native" if (103050 <= ln <= 103230 or 103880 <= ln <= 104050) else None
    if arm: tw[arm].append((base, sec))
print("pass-1 lean+official seconds per rep (original chain, sum of the two HTTP jobs)")
for arm, d in (("jvm", jvm), ("native", nat)): print(" ", arm, {k: round(v, 1) for k, v in d.items()})
def sec_main(d, keys): return sum(d[k] for k in keys)
mains = {"jvm": ["oltp", "oltp strict", "olap", "search"], "native": ["oltp", "olap", "search"]}
mpc = {"jvm": jvm.get("search multipass", 0.0), "native": nat.get("search multipass", 0.0)}
dd = {"jvm": jvm, "native": nat}
twin_mean = {}
for arm in tw:
    byc = {}
    for base, sec in tw[arm]:
        name = ("oltp strict" if base.endswith("_dstrict") else "oltp" if "_oltp_" in base else "olap" if "_olap_" in base else "search")
        byc.setdefault(name, []).append(sec)
    # the catch-up twin-only passes also ran the multipass twin: it is the second "search" entry of a pass, so keep only the cell-level mean of the pair
    twin_mean[arm] = {k: statistics.mean(v) for k, v in byc.items()}
print("twin (pgwire) mean seconds per rep, reps 2 and 3 of the catch-up", {a: {k: round(v, 1) for k, v in m.items()} for a, m in twin_mean.items()})
STAGES = {"jvm": 2, "native": 2}       # stages per pass and arm
PRE_S, GATE_S = 120, 60                # per stage: images, pair check; per cell: temp gate wait (catch-up samples: 0 to 131 s)
ncell = {"jvm": 4, "native": 3}
tot = {}
for arm in ("jvm", "native"):
    cells = sec_main(dd[arm], mains[arm])
    over = STAGES[arm] * PRE_S + ncell[arm] * GATE_S
    tot[arm] = (cells, over)
    print(f"{arm}: cells {cells/60:.1f} min + overhead {over/60:.1f} min = {(cells+over)/60:.1f} min per rep")
rep = sum(c + o for c, o in tot.values())
two = 2 * rep
print(f"both arms, one rep: {rep/60:.0f} min; two reps: {two/60:.0f} min = {two/3600:.1f} h; band x0.8 to x1.3: {0.8*two/3600:.1f} to {1.3*two/3600:.1f} h")
mp_extra = 2 * (mpc["jvm"] + mpc["native"])
print(f"multipass overlays (lean+official, two reps, both arms): +{mp_extra/60:.0f} min = +{mp_extra/3600:.1f} h")
tw_extra = 0.0
for arm in ("jvm", "native"):
    tw_extra += sum(twin_mean[arm][k] for k in mains[arm])
tw_extra *= 2
print(f"pgwire twin run again (duplicates, --clients all), two reps, both arms: +{tw_extra/60:.0f} min = +{tw_extra/3600:.1f} h; total {(two+tw_extra)/3600:.1f} h, band {0.8*(two+tw_extra)/3600:.1f} to {1.3*(two+tw_extra)/3600:.1f} h")
