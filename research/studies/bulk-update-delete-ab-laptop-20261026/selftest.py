#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. selftest.py: SYNTHETIC rounds (no database, no benchmark process) written into a temp OUT directory, then score.py on them (SCORE_NOISE=none) to prove the plumbing: file names, RESULT parsing, ab.py pairing,
the verdict words, the sweep labels, the WEAK path (too few rounds) and the ok path (14 rounds). The numbers are invented; nothing here is a measurement."""
import json, os, random, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); rnd = random.Random(3)
BASE = {"upd": dict(A=10.0, Z=10.0, B=40.0, C=75.0, D=40.3, E=41.0, F=0.4, G=1.8, H=19.0), "del": dict(A=8.0, Z=8.0, B=35.0, C=60.0, E=36.0, F=0.35, G=1.6, H=16.0)}
ROWS = dict(A=500000, B=500000, C=500000, D=500000, E=500000, Z=500000, F=10000, G=100000, H=1000000)
def make(out, nrounds):
    d = os.path.join(out, "ab"); os.makedirs(d); t = 1.8e9
    for k in range(nrounds):
        for w in ("jvm", "native"):
            for wl in ("upd", "del"):
                arms = list(BASE[wl]); rnd.shuffle(arms)
                for arm in arms:
                    wall = BASE[wl][arm] * (1.4 if w == "jvm" and arm == "C" else 0.15 if (w, wl, arm) == ("native", "upd", "B") else 1.0) * rnd.lognormvariate(0, 0.02); n = ROWS[arm]
                    txt = (f"\nRESULT phase_s {wall * 0.97:.6g} s\n\nRESULT close_s {wall * 0.03:.6g} s\n\nRESULT wall_s {wall:.6g} s\n\nRESULT us_per_row {wall * 1e6 / n:.6g} us\n\nRESULT rows_touched {n} rows\n\nRESULT rows_total 1000000 rows\n"
                           f"\nRESULT peak_rss_mib {(2000 if arm in 'AZFGH' else 900) * rnd.lognormvariate(0, 0.01):.6g} MiB\n\nRESULT db_bytes 300000000 B\n\nRESULT db_bytes_nowal 299000000 B\n\nRESULT jvm_heap_max_mib {15500 if w == 'jvm' else 0} MiB\n\nINFO synthetic\n\nCHECK ok {wl}\n")
                    open(f"{d}/{w}-{wl}.{arm}.{k}.txt", "w").write(txt); json.dump({"t0": t, "t1": t + wall, "pkg_c": 60, "throttle_ms": 0}, open(f"{d}/{w}-{wl}.{arm}.{k}.meta", "w")); t += wall + 60
def run(out):
    p = subprocess.run([sys.executable, "-I", f"{H}/score.py", out], capture_output=True, text=True, env=dict(os.environ, SCORE_NOISE="none")); return p.returncode, p.stdout, p.stderr
bad = []
with tempfile.TemporaryDirectory() as tmp:
    a = os.path.join(tmp, "short"); make(a, 4); rc, out, err = run(a)
    if rc != 3 or not (out.splitlines() or [""])[-1].startswith("WEAK"): bad.append(f"short run: rc {rc}, last line {out.splitlines()[-1][:80] if out else err[-300:]}")
    b = os.path.join(tmp, "full"); make(b, 14); rc, out, err = run(b)
    last = out.splitlines()[-1] if out else ""
    if rc != 0 or last != "ok": bad.append(f"full run: rc {rc}, last line {last[:300]!r} stderr {err[-300:]!r}")
    for want in ("| jvm | upd | B SQL loop by key, tx 10,000 |", "one statement (50%) faster", "no difference", "cheaper per row than at 50%", "dearer per row than at 50%", "linear", "| jvm | upd | 1% |", "SQL loop by key, tx 10,000 faster"):
        if want not in out: bad.append(f"missing in ab-score.md: {want!r}")
    m = re.search(r"\| jvm \| upd \| C record API loop, tx 10,000 \|[^\n]*", out); print(m.group(0) if m else "no C row")
    m = re.search(r"\| native \| upd \| D UPSERT loop, tx 10,000 \|[^\n]*", out); print(m.group(0) if m else "no D row")
    print("\n".join(l for l in out.splitlines() if l.startswith("| native | upd | ") and ("1%" in l or "100%" in l)))
print("SELFTEST " + ("FAILED: " + "; ".join(bad) if bad else "ok"))
sys.exit(1 if bad else 0)
