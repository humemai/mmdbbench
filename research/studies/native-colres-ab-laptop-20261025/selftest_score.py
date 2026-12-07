#!/usr/bin/env python3
"""REMOVE WHEN: the native-colres-ab-laptop study is finished. selftest_score.py [WORKDIR]: score.py on SYNTHETIC rounds (known ratios, SCORE_NOISE=none, no machine involved), as the nextbin study did by hand.
Writes OUTDIR/<arm>.<k>.{txt,meta} in the shape run_ab.sh makes, runs score.py, and checks the exit code and the verdict lines for each scenario. Prints 'selftest ok' or the failures (exit 1)."""
import json, math, os, random, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); W = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="colres-selftest-")
BASE = {"wide10k_proj_ms": 87.0, "wide10k_star_ms": 90.0, "wide100k_proj_ms": 910.0, "pt_sql_rec_us": 38.0, "pt_sql_scalar_us": 30.0, "pt_cypher_us": 27.0, "hop2_us": 410.0, "agg_ms": 57.0, "peak_rss_mib": 900.0}
GOOD = {"wide10k_proj_ms": 0.63, "wide10k_star_ms": 0.72, "wide100k_proj_ms": 0.75, "pt_sql_rec_us": 0.97, "pt_sql_scalar_us": 0.98, "pt_cypher_us": 0.96, "hop2_us": 0.83, "agg_ms": 0.99, "peak_rss_mib": 1.05}
def make(name, rounds, ratio, zratio=None, digest_b=None, sigma=0.02, seed=1):
    d = os.path.join(W, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); rng = random.Random(seed); zratio = zratio or {}
    shared_n = {}
    for k in range(rounds):
        for arm in "ABZ":
            vals = {}
            for f, b in BASE.items():
                shared = math.exp(rng.gauss(0, 0.002 if f == "peak_rss_mib" else sigma)) if arm == "A" else shared_n[f]
                if arm == "A": shared_n[f] = shared
                r = 1.0 if arm == "A" else ratio.get(f, 1.0) if arm == "B" else zratio.get(f, 1.0)
                vals[f] = b * r * shared * (1.0 if arm == "A" else math.exp(0.01 if k % 2 else -0.01))   # round noise shared by the three arms; B and Z alternate +-1% around their ratio, so a null A/A always contains 1.00 (the test is of the rule, not of chance)
            dg = {q: "d" * 19 + str(i) for i, q in enumerate(["pt_sql_rec", "pt_sql_scalar", "pt_cypher", "hop2", "agg", "wide10k_proj", "wide10k_star", "wide100k_proj"])}
            if arm == "B" and digest_b: dg["wide10k_star"] = digest_b
            txt = "".join(f"\nRESULT {f} {v:.9g} {f.rsplit('_', 1)[1]}\n" for f, v in vals.items()) + "".join(f"\nINFO digest {q} {h}\n" for q, h in dg.items()) + "\nCHECK ok cr\n"
            t0 = 1.8e9 + (k * 3 + "ABZ".index(arm)) * 120
            open(f"{d}/{arm}.{k}.txt", "w").write(txt); json.dump({"t0": t0, "t1": t0 + 30, "pkg_c": 55, "throttle_ms": 0, "ncores": 2, "own_pids": []}, open(f"{d}/{arm}.{k}.meta", "w"))
    return d
def score(d, **env):
    p = subprocess.run([sys.executable, "-I", f"{H}/score.py", d], capture_output=True, text=True, env={**os.environ, "SCORE_NOISE": "none", **env}); return p.returncode, p.stdout + p.stderr
fails = []
def expect(name, rc, out, want_rc, *needles):
    ok = rc == want_rc and all(n in out for n in needles)
    print(("pass " if ok else "FAIL ") + name + f" (rc {rc}, wanted {want_rc})")
    if not ok: fails.append(name); print(out[-1500:])
rc, out = score(make("good", 14, GOOD)); expect("all good -> default, buffer ships, ok", rc, out, 0, "columns become the DEFAULT", "SHIP #526 with columns as the default.", "reply-buffer reuse SHIPS", "GUARDS: ok", "Result: ok")
g = dict(GOOD, wide100k_proj_ms=0.90); d = make("grey14", 14, g)
rc, out = score(d); expect("0.90 on wide100k, 13 pairs -> rerun with 20", rc, out, 3, "No decision yet", "rerun with 20")
rc, out = score(d, SCORE_FINAL="1"); expect("... at the cap -> weak", rc, out, 3, "WEAK", "at the round cap")
rc, out = score(make("grey26", 26, g, seed=2)); expect("0.90 with 25 pairs -> opt-in", rc, out, 0, "OPT-IN only", "SHIP #526 as opt-in")
rc, out = score(make("pt", 14, dict(GOOD, pt_sql_scalar_us=1.05))); expect("point lookup 1.05 -> revert to call_bin", rc, out, 0, "REVERT the reply buffer to call_bin", "columns as the default, with the reply-buffer reuse reverted")
rc, out = score(make("hop2", 14, dict(GOOD, hop2_us=1.08))); expect("hop2 1.08 -> guard fail", rc, out, 0, "GUARDS: FAIL", "DO NOT SHIP #526 as it is")
rc, out = score(make("rss", 14, dict(GOOD, peak_rss_mib=1.25))); expect("peak RSS +25% -> opt-in", rc, out, 0, "OPT-IN only", "peak RSS median")
rc, out = score(make("aa", 14, GOOD, zratio={"wide10k_star_ms": 1.06})); expect("A/A 1.06 on wide10k_star -> weak", rc, out, 3, "WEAK", "A/A wide10k_star_ms")
rc, out = score(make("dig", 14, GOOD, digest_b="e" * 20)); expect("digest differs in arm B -> STOP", rc, out, 4, "STOP", "wide10k_star")
rc, out = score(make("few", 8, GOOD)); expect("7 pairs -> weak", rc, out, 3, "WEAK", "clean pairs (need 10)")
rc, out = score(make("slow", 14, dict(GOOD, wide10k_proj_ms=1.02))); expect("wide10k_proj not faster -> opt-in", rc, out, 0, "OPT-IN only", "wide10k_proj_ms (median")
print("selftest ok" if not fails else "selftest FAILED: " + ", ".join(fails)); sys.exit(1 if fails else 0)
