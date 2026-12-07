#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-async-proxy-ab-laptop-20261104 study is finished. dry_report.py [OUTDIR] (default: dry next to this file): reads OUTDIR/ap.<arm>.<unit>.<k>.txt of the dry run and writes dry-report.md next to this file:
CHECK ok per run (the run's own checks: the package came from the arm's tree, every pass stored n rows, the cb callbacks fired n times with the expected sample, the DEFS proof: main defines a proxy class per callback, the PR none after warm-up),
cfg= of every RESULT row equal to the arm's (A and Z main, B new), the tree of every run (INFO file= under x/armA for A and Z, under x/armB for B), and the tree hashes of A and B differ (OUTDIR/arms.txt). The first bold span is the count tools/release_gated.py reads (`N of M runs CHECK ok`,
M = rounds 0 and 1 x 3 arms x 2 units = 12; with control sync_proc, ab-r4: x 3 units = 18). Last line `DRY OK` or `DRY FAILED: ...`; exit 0 only on DRY OK. Numbers in the report are dry (SCALE 0.05, 2 passes), not claims."""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(H, "dry")
UNITS = ["create_record", "command"]; ARMS = ["A", "B", "Z"]; CFG = {"A": "main", "Z": "main", "B": "new"}; ROUNDS = [0, 1]
bad, rows, n_ok = [], [], 0
_ac = os.path.join(O, "arms.txt")
CTRL = (re.search(r"^control (\w+)", open(_ac, errors="replace").read(), re.M) or [0, "nocb"])[1] if os.path.exists(_ac) else "nocb"   # 2026-11-05 (ab-r3): nocb (ab, ab-r2) or sync
if CTRL == "sync_proc": UNITS = UNITS + ["sync"]   # 2026-11-05 (ab-r4): the control is its own unit (one fresh process per round and arm); create_record and command carry only cb_us
CFIG = "sync" if CTRL == "sync_proc" else CTRL      # name of the control figure (RESULT <CFIG>_us)
want_n = len(UNITS) * len(ARMS) * len(ROUNDS)
arms_txt = open(os.path.join(O, "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(O, "arms.txt")) else ""
m = re.search(r"tree A \S+ sha (\w{64}); tree B \S+ sha (\w{64})", arms_txt)
if not m: bad.append("no arms.txt with the tree hashes")
elif m[1] == m[2]: bad.append("tree A and tree B have the same hash")
for k in ROUNDS:
    for u in UNITS:
        for a in ARMS:
            f = os.path.join(O, f"ap.{a}.{u}.{k}.txt")
            if not os.path.exists(f): bad.append(f"missing run {a} {u} round {k}"); continue
            t = open(f, errors="replace").read()
            ok = bool(re.search(r"^CHECK ok " + re.escape(u) + r"\s*$", t, re.M)); n_ok += ok
            if not ok: bad.append(f"{a} {u} r{k}: " + (re.search(r"^CHECK FAIL .*$", t, re.M) or re.search(r"Traceback.*|.*Error.*", t) or [t[-200:]])[0][:200])
            cfgs = set(re.findall(r"^RESULT \w+ \S+ \S+ cfg=(\S+)", t, re.M))
            if ok and cfgs != {CFG[a]}: bad.append(f"{a} {u} r{k}: RESULT cfg {sorted(cfgs)} expected {CFG[a]}")
            want = "/x/armB/" if a == "B" else "/x/armA/"; fl = (re.search(r"^INFO arm .* file=(\S+)", t, re.M) or [0, ""])[1]
            if ok and want not in fl: bad.append(f"{a} {u} r{k}: imported {fl or 'no file'}, expected under {want}")
            g = lambda pat: (re.search(pat, t, re.M) or [None, "-"])[1]
            if CTRL == "sync_proc":   # exactly the rows of the unit: cb_us in the callback units, sync_us in the sync unit
                names = set(re.findall(r"^RESULT (\w+) ", t, re.M)); wantn = {"sync_us"} if u == "sync" else {"cb_us"}
                if ok and names != wantn: bad.append(f"{a} {u} r{k}: RESULT rows {sorted(names)} expected {sorted(wantn)}")
            elif ok and not re.search(rf"^RESULT {CFIG}_us ", t, re.M): bad.append(f"{a} {u} r{k}: no RESULT {CFIG}_us row")
            rows.append((u, a, k, ok, g(r"^RESULT cb_us (\S+)"), g(rf"^RESULT {CFIG}_us (\S+)"), (re.findall(r"^INFO defs timed cb passes=(\d+)", t, re.M) or ["-"])[0]))
md = [f"# Dry run (control {CTRL}; untimed, cores 14,15, NIGHT_DRY=1, AP_SCALE 0.05, 2 timed passes; no claims)", "", f"**{n_ok} of {want_n} runs CHECK ok**", "",
      f"| unit | arm | round | CHECK ok | cb_us (dry) | {CFIG}_us (dry) | class definitions in the timed cb passes |", "|---|---|---|---|---|---|---|"]
md += [f"| {u} | {a} | {k} | {'yes' if ok else 'NO'} | {h[:7]} | {n[:7]} | {p} |" for u, a, k, ok, h, n, p in rows]
last = "DRY OK" if not bad and n_ok == want_n else "DRY FAILED: " + "; ".join(bad[:5]) + ("" if n_ok == want_n else f"; {n_ok} of {want_n} runs CHECK ok")
md += ["", last]
open(os.path.join(H, "dry-report.md"), "w").write("\n".join(md) + "\n"); print("\n".join(md[:4])); print(last)
sys.exit(0 if last == "DRY OK" else 1)
