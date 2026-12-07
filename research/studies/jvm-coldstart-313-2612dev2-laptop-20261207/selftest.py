#!/usr/bin/env python3
"""REMOVE WHEN: the JVM cold-start study of #313 (README.md here) is finished. selftest.py: runs score.py on SYNTHETIC cell folders (no measurement, light CPU, a throwaway directory under the scratch dir)
and asserts the outcome of every case: WIN, WORSE, GRAY, NO CHANGE, a pair not read under a noisy A/A control, a WEAK study (8 rounds), a cds_mapped mismatch (INVALID unit checks), a wrong wheel version
(INVALID), and the OWNER CORES amendment of ab.py (load on cores 0-3 kept, on the bulk cores 12-15 dropped, on an accepted sibling lane kept, without group totals strict). It also checks that ab.py is the
byte-identical amended scorer of the dev2c kit and that every file of SHA256SUMS exists. Run: uv run --no-project --python 3.12 python -I selftest.py   (exit 0 and `SELFTEST OK` only if every case holds)."""
import atexit, hashlib, json, os, random, shutil, subprocess, sys, tempfile, zlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import plan  # noqa: E402
SCR = os.environ.get("SCORE_TMP") or os.path.expanduser("~/build-scratch/tmp"); os.makedirs(SCR, exist_ok=True)
W = tempfile.mkdtemp(prefix="jvm-coldstart-selftest-", dir=SCR); atexit.register(shutil.rmtree, W, True)
fails = []
def chk(c, msg):
    if not c: fails.append(msg)
VERS = {"W1": "26.11.1", "W2": "26.11.1.post4"}
ENV = dict(os.environ, KIT_DRYRUN="1", KIT_FINAL="1", KIT_REPS="3", KIT_MIN_PAIRS="12", KIT_MAX_WIDTH="0.10", KIT_MAXR="32", KIT_SMOKE_ROUNDS="2", KIT_ENGINE_PREFIX="26.11.1", KIT_NOISE="x",
           KIT_W1_VERSION=VERS["W1"], KIT_W2_VERSION=VERS["W2"])
# figure -> (mean of A in seconds or MiB, ratio of B to A, ratio of C to B's value is 1, sigma of the arms, sigma of Z)
FIG = {"first_query_s": (0.100, 0.70, 0.004, 0.004), "q10_s": (0.0020, 1.30, 0.004, 0.004), "q20_s": (0.0010, 0.94, 0.003, 0.003), "rss_open_mib": (110.0, 1.0, 0.002, 0.002), "open_s": (0.65, 1.0, 0.005, 0.30),
       "import_s": (0.064, 1.0, 0.004, 0.004)}
def study(name, rounds=17, version_bug=False, cds_bug=False):
    out = f"{W}/{name}"; os.makedirs(f"{out}/ab"); os.makedirs(f"{out}/units"); t = 1_900_000_000.0
    for k in range(rounds):
        order = list(plan.ARM_ORDER); sh = (k // 2) % len(order); order = order[sh:] + order[:sh]
        if k % 2: order.reverse()
        for arm in order:
            wid, xoff, want_cds, _ = plan.ARMS[arm]
            for rep in range(3):
                rng = random.Random(zlib.crc32(f"{name}{arm}{k}{rep}".encode()))
                lines = []
                for fig, (a, rb, sig, sigz) in FIG.items():
                    # the reference arms A, Z carry 1.0, B and Y carry rb, C carries 1.0 (so B/C is rb and the B/A ratio is rb)
                    base = {"A": 1.0, "Z": 1.0, "B": rb, "Y": rb, "C": 1.0}[arm] if fig != "rss_open_mib" else 1.0
                    s = sigz if arm == "Z" else sig
                    lines.append(f"RESULT {fig} {a * base * (1 + rng.gauss(0, s)):.9g} s")
                mapped = want_cds and not (cds_bug and arm == "B" and k == 3)
                lines += ["RESULT heap_max_mib 2048 MiB", f"RESULT cds_mapped {1.0 if mapped else 0.0} bool"]
                dist = "26.11.1.post4" if (version_bug and arm == "A" and k == 2) else VERS[wid]
                ident = {"arm": arm, "backend": "jvm", "dist_version": dist, "engine": "26.11.1 (build abc/1/main)", "from_tree": True, "version": dist, "xshare_args": ["-Xshare:off"] if xoff else []}
                txt = "INFO identity " + json.dumps(ident) + "\n" + "\n".join(lines) + "\nCHECK ok c1\nINFO exit_code=0\n"
                tag = f"{out}/ab/c1.{arm}.{k}.{rep}"; open(tag + ".txt", "w").write(txt)
                json.dump({"t0": t, "t1": t + 3, "pkg_c": 60, "throttle_ms": 0, "throttle_read": True, "rc": 0, "cpus": [4, 5], "ncores": 2, "arm": arm}, open(tag + ".meta", "w")); t += 5
        open(f"{out}/units/c1.r{k:02d}.done", "w").close()
    return out
def score(out, final=True):
    r = subprocess.run([sys.executable, "-I", "-B", f"{H}/score.py", "main", out], capture_output=True, text=True, env=dict(ENV, KIT_FINAL="1" if final else "0"))
    return r, json.load(open(f"{out}/verdict.json"))
r, v = score(study("full"))
F = v["figures"]
def vd(pair, fig): return F[f"{pair}/{fig}"]["verdict"]
chk(r.returncode == 3, f"exit code {r.returncode}, want 3 (open_s is not read under a noisy A/A)")
chk(vd("B/A", "first_query_s") == "WIN", f"WIN: {vd('B/A', 'first_query_s')} {F['B/A/first_query_s']['ratio']}")
chk(vd("B/A", "q10_s") == "WORSE", f"WORSE: {vd('B/A', 'q10_s')}")
chk(vd("B/A", "q20_s") == "GRAY", f"GRAY: {vd('B/A', 'q20_s')} {F['B/A/q20_s']['ratio']}")
chk(vd("B/A", "rss_open_mib") == "NO CHANGE", f"NO CHANGE: {vd('B/A', 'rss_open_mib')}")
chk(vd("B/A", "open_s") == "NOT READ (A/A noisy)", f"noisy A/A: {vd('B/A', 'open_s')} aa {F['B/A/open_s']['aa']}")
chk(vd("B/C", "first_query_s") == "WIN" and vd("B/C", "rss_open_mib") == "NO CHANGE", f"B/C: {vd('B/C', 'first_query_s')} {vd('B/C', 'rss_open_mib')}")
chk(v["decision"] == "NOT-READ-FULLY" and v["rerun_allowed"], f"decision {v['decision']}")
chk(v["weak_units"] == ["c1"], f"a noisy A/A control must ask for more rounds: {v['weak_units']}")
r, v = score(study("weak", rounds=8))
chk(v["figures"]["B/A/first_query_s"]["verdict"] == "WEAK" and v["weak_units"] == ["c1"], f"WEAK: {v['figures']['B/A/first_query_s']['verdict']} {v['weak_units']}")
r, v = score(study("cds", cds_bug=True))
chk(v["figures"]["B/A/first_query_s"]["verdict"].startswith("INVALID") and any("cds:" in w for w in v["invalid_units"].get("c1", [])), f"cds mismatch: {v['invalid_units']}")
r, v = score(study("ver", version_bug=True))
chk(v["figures"]["B/A/first_query_s"]["verdict"].startswith("INVALID") and any("wheel version" in w for w in v["invalid_units"].get("c1", [])), f"wrong wheel version: {v['invalid_units']}")
r, v = score(study("part"), final=False)
chk(v["decision"] == "PARTIAL" and v["figures"]["B/A/first_query_s"]["verdict"] == "NOT READ (partial)", f"partial: {v['decision']}")
# ab.py is the amended scorer of the dev2c kit, byte for byte
ab = hashlib.sha256(open(f"{H}/ab.py", "rb").read()).hexdigest()
chk(ab == "ed093359da966592951cd6737948349a3ec7a68578908f445ce8dd95d78cfdf4", f"ab.py is not the dev2c scorer: {ab}")
for line in open(f"{H}/SHA256SUMS"):
    name = line.split()[1]; chk(os.path.exists(f"{H}/{name}"), f"SHA256SUMS names a missing file {name}")
# OWNER CORES (dev2c, 2026-12-07): ab.py on one synthetic figure of 12 rounds; the noise file holds 0.6 core of java for the whole span placed on cores 0-3, on the bulk cores 12-15, on an accepted sibling lane, or without group totals.
def owner_case(kind):
    rows = []; sm = []; t = 1_900_000_000.0
    for k in range(13):
        for arm in (("A", "B") if k % 2 == 0 else ("B", "A")):
            rows.append({"round": k, "arm": arm, "value": 10.0 * (1.0 if arm == "A" else 0.9) * (1 + 0.001 * ((k * 7) % 5)), "unit": "s", "t0": t, "t1": t + 10, "pkg_c": 60, "throttle_ms": 0}); t += 12
    x = 1_900_000_000.0 - 20
    while x < t + 20:
        tot = {"P0-3": 0.1, "E4-7": 1.9, "E8-11": 0.0, "LP12-15": 0.0}; s = {"ts": x, "noisy": False, "timed_trees": 1, "timed_roots": ["bash(1)"], "other_bench_cores": 0.6, "other_bench_roots": ["java(7)=0.60"], "other_bench_sibling_cores": 0, "other_bench_sibling_lanes": {}, "other_bench_sibling_roots": []}
        if kind == "owner": tot["P0-3"] = 0.7
        if kind == "bulk": tot["LP12-15"] = 0.6
        if kind == "sibling": tot["E8-11"] = 0.6; s.update(other_bench_sibling_cores=0.6, other_bench_sibling_lanes={"compare3": 0.6}, other_bench_sibling_roots=["compare3:java(7)=0.60"])
        if kind != "nototals": s["total"] = tot; s["foreign"] = {g: 0.0 for g in tot}
        sm.append(s); x += 3
    jf, nf2 = f"{W}/own-{kind}.jsonl", f"{W}/own-{kind}-noise.jsonl"
    open(jf, "w").write("\n".join(json.dumps(r) for r in rows) + "\n"); open(nf2, "w").write("\n".join(json.dumps(s) for s in sm) + "\n")
    return subprocess.run([sys.executable, "-I", f"{H}/ab.py", jf, "--noise", nf2], capture_output=True, text=True).stdout
def clean_of(out): return int(next(l for l in out.splitlines() if l.startswith("clean pairs")).split()[2].rstrip(","))
o = owner_case("owner"); chk(clean_of(o) == 12 and "OWNER-CORES: 13 round(s)" in o and "OTHER-BENCH:" not in o, f"0.6 core of java on cores 0-3 must be kept: {o[-400:]!r}")
o = owner_case("bulk"); chk(clean_of(o) == 0 and "dropped by reason: OTHER-BENCH 12" in o and "OWNER-CORES" not in o, f"0.6 core of java on cores 12-15 must be dropped: {o[-400:]!r}")
o = owner_case("sibling"); chk(clean_of(o) == 12 and "SIBLING-LANE: 13 round(s)" in o and "OTHER-BENCH:" not in o, f"0.6 core of java on an accepted sibling lane must be kept: {o[-400:]!r}")
o = owner_case("nototals"); chk(clean_of(o) == 0 and "dropped by reason: OTHER-BENCH 12" in o, f"a sample without group totals must stay strict: {o[-400:]!r}")
print("SELFTEST FAIL:\n- " + "\n- ".join(fails) if fails else "SELFTEST OK: 9 score cases + ab.py identity + 4 owner-core cases")
sys.exit(1 if fails else 0)
