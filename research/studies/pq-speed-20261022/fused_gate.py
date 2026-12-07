#!/usr/bin/env python3
"""fused_gate.py DBROOT CALIBDIR OUT.txt OUT.env: the fusedPQ gate (README, written before any timed run). stdlib.
Inputs: GATE lines from DBROOT/{PRODUCT,FUSED}/build.log (phase build: the process that built the index) and CALIBDIR/gate-{PRODUCT,FUSED}.txt (phase reopen: fresh process).
Same pqSubspaces/pqClusters, same efSearch x rerank grid on both. FAIL (the FUSED timed arm is skipped, this output is the repro for an upstream report) if, for any setting and phase:
  FUSED recall < PRODUCT recall - 0.005, or any FUSED query returns fewer than 10 results, or any FUSED query has a duplicate id, or a phase is missing for an arm,
  or a FUSED setting's recall differs by more than 0.005 between the build process and the reopened one (a reopen must not change what a search finds).
PRODUCT's own anomalies (short, dup, build-vs-reopen drift) are listed too and also fail the gate (a broken PRODUCT baseline voids the comparison)."""
import os, re, sys
root, cal, out_txt, out_env = sys.argv[1:5]
def load(path, arm):
    d = {}
    if os.path.exists(path):
        for l in open(path):
            if l.startswith("GATE "):
                m = dict(re.findall(r"(\w+)=(\S+)", l))
                if m["arm"] == arm: d[(m["phase"], m["ef"], m["rerank"])] = (float(m["recall"]), int(m["short"]), int(m["dup"]))
    return d
data = {}
for arm in ("PRODUCT", "FUSED"):
    d = load(os.path.join(root, arm, "build.log"), arm); d.update(load(os.path.join(cal, f"gate-{arm}.txt"), arm)); data[arm] = d
fails = []; lines = []
for arm in ("PRODUCT", "FUSED"):
    for ph in ("build", "reopen"):
        if not any(k[0] == ph for k in data[arm]): fails.append(f"{arm}: no GATE lines for phase {ph}")
keys = sorted({k for a in data.values() for k in a}, key=lambda k: (k[0], k[2] != "default", int(k[2]) if k[2] != "default" else 10, int(k[1])))
lines.append(f"{'phase':7s} {'rerank':>7s} {'ef':>4s} {'PQ recall':>10s} {'fused recall':>13s} {'diff':>8s}  short(PQ/fused) dup(PQ/fused)")
for k in keys:
    p, f = data["PRODUCT"].get(k), data["FUSED"].get(k)
    if not p or not f: fails.append(f"setting {k} missing for one arm"); continue
    diff = f[0] - p[0]; flag = ""
    if diff < -0.005 - 1e-9: flag += " RECALL"; fails.append(f"{k}: fused recall {f[0]:.4f} < PQ {p[0]:.4f} - 0.005")
    for nm, v in (("PRODUCT", p), ("FUSED", f)):
        if v[1]: fails.append(f"{k}: {nm} returned fewer than 10 results in {v[1]} queries")
        if v[2]: fails.append(f"{k}: {nm} has duplicate ids in {v[2]} queries")
    lines.append(f"{k[0]:7s} {k[2]:>7s} {k[1]:>4s} {p[0]:10.4f} {f[0]:13.4f} {diff:+8.4f}  {p[1]}/{f[1]:<12d} {p[2]}/{f[2]}{flag}")
for arm in ("PRODUCT", "FUSED"):
    for (ph, ef, rr), v in data[arm].items():
        if ph == "build" and ("reopen", ef, rr) in data[arm] and abs(v[0] - data[arm][("reopen", ef, rr)][0]) > 0.005 + 1e-9:
            fails.append(f"{arm} ef={ef} rerank={rr}: recall {v[0]:.4f} in the build process, {data[arm][('reopen', ef, rr)][0]:.4f} after the reopen")
verdict = "PASS" if not fails else "FAIL"
open(out_txt, "w").write("\n".join(lines) + f"\nFUSED-GATE {verdict}\n" + "".join(f"  - {f}\n" for f in fails))
open(out_env, "w").write(f"FUSED_GATE={verdict}\n"); print("\n".join(lines)); print(f"FUSED-GATE {verdict}"); [print("  - " + f) for f in fails]
