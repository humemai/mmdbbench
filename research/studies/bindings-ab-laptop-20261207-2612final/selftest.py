#!/usr/bin/env python3
"""REMOVE WHEN: the bindings speed study (README.md here) is finished. selftest.py: runs score.py on SYNTHETIC pair folders (no measurement, light CPU, a throwaway directory under the scratch dir) and asserts the outcome of every case:
clean A/A, noisy A/A, a pair made not reportable by a noisy A/A (NOT REPORTED) and one that is reported anyway (CI wholly outside the A/A CI), a clear win, no difference, not resolved, a WEAK pair (8 clean pairs), INVALID pairs (collision from a synthetic
noise file, wrong backend, 3 runs in a row without RESULT, no A/A for the comparison), and the last line `ok` / `WEAK n`. Run: uv run --no-project python -I selftest.py   (exit 0 and `SELFTEST OK` only if every case holds)."""
import atexit, json, os, random, shutil, subprocess, sys, tempfile, zlib
H = os.path.dirname(os.path.abspath(__file__)); SCR = os.environ.get("SCORE_TMP") or os.path.expanduser("~/build-scratch/tmp")
os.makedirs(SCR, exist_ok=True); W = tempfile.mkdtemp(prefix="bindings-selftest-", dir=SCR); T = [1_800_000_000.0]; samples = []; spans = {}
OUT = f"{W}/ab"; atexit.register(shutil.rmtree, W, True)


def pair(pkg, comp, a, b, args, ratio, sig, rounds=12, backend=None, empty=(), seed=0):
    name = f"{comp}-{a}-{b}-{args.replace(' ', '-')}".replace("+", "p"); d = f"{OUT}/{pkg}/{name}"; os.makedirs(d); rng = random.Random(zlib.crc32(f"{pkg}{name}{seed}".encode())); fig = "total" if comp == "ingest" else "seconds"
    open(f"{d}/arms.txt", "w").write(f"package {pkg}\ncomparison {comp}\nA {a}\nB {b}\nargs {args}\n"); spans[(pkg, name)] = {}
    for k in range(rounds + 1):
        for arm in (("A", "B") if k % 2 == 0 else ("B", "A")):
            t0 = T[0]; T[0] += 30; v = 10 * (1 + rng.gauss(0, sig)) * (ratio if arm == "B" else 1.0); spans[(pkg, name)].setdefault(k, []).append((t0, t0 + 10))
            txt = f"INFO v=1 backend={backend or pkg} python=3.12\n" + ("" if (arm, k) in empty else f"RESULT {fig} {v:.9g} s\nRESULT call {v / 2:.9g} s\n") + ("\nCHECK ok\n" if (arm, k) not in empty else "Traceback: boom\n")
            open(f"{d}/{arm}.{k}.txt", "w").write(txt); json.dump({"t0": t0, "t1": t0 + 10, "pkg_c": 60, "throttle_ms": 0}, open(f"{d}/{arm}.{k}.meta", "w"))
    return name


native = {
    "aa_ing": pair("native", "ingest", "insert_columns", "insert_columns", "--rows 1000000 --shape mixed", 1.0, 0.005),
    "win": pair("native", "ingest", "insert_columns", "insert_arrow", "--rows 1000000 --shape numeric", 0.8, 0.01),
    "same": pair("native", "ingest", "insert_many", "insert_dataframe_pandas", "--rows 1000000 --shape numeric", 1.0, 0.004),
    "coll": pair("native", "ingest", "insert_columns", "insert_dataframe_polars", "--rows 1000000 --shape numeric", 0.9, 0.01),
    "aa_udf": pair("native", "udf", "python_function", "python_function", "--mode select --rows 1000000", 1.0, 0.06),
    "overlap": pair("native", "udf", "python_function", "sql_expression", "--mode select --rows 1000000", 1.02, 0.03),
    "far": pair("native", "udf", "python_function", "python_function_det", "--mode where --rows 1000000", 1.6, 0.03),
    "aa_cb": pair("native", "callbacks", "none", "none", "--rows 1000000 --via insert_many", 1.0, 0.005),
    "weak": pair("native", "callbacks", "none", "after_create_noop", "--rows 1000000 --via insert_many", 1.1, 0.01, rounds=8),
    "backend": pair("native", "callbacks", "none", "before_create_noop", "--rows 1000000 --via insert_many", 1.1, 0.01, backend="jvm"),
    "empties": pair("native", "callbacks", "none", "before_create_veto_none", "--rows 1000000 --via insert_many", 1.1, 0.01, empty={("A", 3), ("B", 3), ("A", 4)}),
    "unres": pair("native", "callbacks", "none", "after_create_noop", "--rows 1000000 --via insert_columns", 1.0, 0.04),
}
jvm = {"noaa": pair("jvm", "ingest", "insert_columns", "insert_arrow", "--rows 1000000 --shape numeric", 0.8, 0.01)}
t_end = T[0]
# synthetic noise file: a benign sample every 3 s over the whole span (one timed tree), plus a second tree during round 5 of the `coll` pair
ts = 1_800_000_000.0 - 20
coll_span = spans[("native", native["coll"])][5][0]
while ts < t_end + 20:
    s = {"ts": ts, "noisy": False, "timed_trees": 1, "timed_roots": ["worker(1)"], "other_bench_cores": 0}
    if coll_span[0] <= ts <= coll_span[1]: s.update(timed_trees=2, timed_roots=["worker(1)", "intruder(2)"])
    samples.append(s); ts += 3
nf = f"{W}/noise.jsonl"; open(nf, "w").write("\n".join(json.dumps(s) for s in samples) + "\n")
env = dict(os.environ, SCORE_NOISE=nf, SCORE_EXPECT="none")
r = subprocess.run([sys.executable, "-I", f"{H}/score.py", OUT], capture_output=True, text=True, env=env); print(r.stdout[-3500:], r.stderr[-2000:])
fails = []
def chk(c, msg):
    if not c: fails.append(msg)
rec = {(x["package"], x["pair"]): x for x in json.load(open(f"{OUT}/ab-score.json"))}
def g(pkg, k): return rec[(pkg, (native if pkg == "native" else jvm)[k])]
chk(r.returncode == 3, f"exit code {r.returncode}, want 3 (some pairs are weak)")
x = g("native", "aa_ing"); chk(x["status"] == "REPORTED" and x["verdict"] == "A/A clean" and 0.97 <= x["lo"] <= x["hi"] <= 1.03, f"clean A/A: {x['status']} {x['verdict']} [{x['lo']}, {x['hi']}]")
x = g("native", "win"); chk(x["status"] == "REPORTED" and x["verdict"] == "B faster", f"clear win: {x['status']} {x['verdict']}")
x = g("native", "same"); chk(x["status"] == "REPORTED" and x["verdict"] == "no difference", f"no difference: {x['status']} {x['verdict']} [{x['lo']}, {x['hi']}]")
x = g("native", "coll"); chk(x["status"] == "INVALID" and any("COLLISION" in w for w in x["reason"]), f"collision: {x['status']} {x['reason']}")
x = g("native", "aa_udf"); chk(x["status"] == "REPORTED" and x["verdict"] == "A/A noisy" and not (0.97 <= x["lo"] and x["hi"] <= 1.03), f"noisy A/A: {x['status']} {x['verdict']} [{x['lo']}, {x['hi']}]")
x = g("native", "overlap"); chk(x["status"] == "NOT REPORTED", f"pair under a noisy A/A: {x['status']} [{x['lo']}, {x['hi']}] {x['reason']}")
x = g("native", "far"); chk(x["status"] == "REPORTED" and x["verdict"] == "B slower", f"pair wholly outside a noisy A/A: {x['status']} {x['verdict']}")
x = g("native", "aa_cb"); chk(x["status"] == "REPORTED" and x["verdict"] == "A/A clean", f"callbacks A/A: {x['status']} {x['verdict']}")
x = g("native", "weak"); chk(x["status"] == "WEAK" and x["n"] == 8, f"weak pair: {x['status']} n={x['n']}")
x = g("native", "backend"); chk(x["status"] == "INVALID" and any("backend" in w for w in x["reason"]), f"wrong backend: {x['status']} {x['reason']}")
x = g("native", "empties"); chk(x["status"] == "INVALID" and any("without a RESULT" in w for w in x["reason"]), f"3 empty runs: {x['status']} {x['reason']}")
x = g("native", "unres"); chk(x["status"] == "REPORTED" and x["verdict"] == "not resolved", f"not resolved: {x['status']} {x['verdict']} [{x['lo']}, {x['hi']}]")
x = g("jvm", "noaa"); chk(x["status"] == "INVALID" and any("no A/A" in w for w in x["reason"]), f"no A/A: {x['status']} {x['reason']}")
last = open(f"{OUT}/ab-score.md").read().rstrip("\n").splitlines()[-1]; chk(last.startswith("WEAK "), f"last line of ab-score.md with weak pairs: {last!r}")
weak_lines = open(f"{OUT}/weak.txt").read().splitlines(); chk(len(weak_lines) == 6 and f"WEAK {len(weak_lines)}" == last, f"weak.txt has {len(weak_lines)} lines, last line {last!r}")
# a folder with only clean pairs ends with `ok` and exit 0
ok = f"{W}/ok"; os.makedirs(f"{ok}/native")
for k in ("aa_ing", "win", "same", "aa_cb"):
    shutil.copytree(f"{OUT}/native/{native[k]}", f"{ok}/native/{native[k]}")
r2 = subprocess.run([sys.executable, "-I", f"{H}/score.py", ok], capture_output=True, text=True, env=env)
chk(r2.returncode == 0 and r2.stdout.rstrip("\n").splitlines()[-1] == "ok", f"clean folder: rc {r2.returncode}, last line {r2.stdout.rstrip().splitlines()[-1:]}; weak.txt {open(ok + '/weak.txt').read()!r}")
# OWNER CORES (dev2c, 2026-12-07): ab.py on one synthetic figure of 12 rounds; the noise file holds 0.6 core of java for the whole span, placed (by the per-group totals of the sample) on cores 0-3, on the bulk cores 12-15,
# on a lane that is an accepted sibling, or without any group totals (the mini sampler). Wanted: 0-3 kept (OWNER-CORES), 12-15 dropped (OTHER-BENCH), sibling kept (SIBLING-LANE), no totals dropped (strict, as before).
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
print("SELFTEST FAIL:\n- " + "\n- ".join(fails) if fails else "SELFTEST OK: 13 cases + clean-folder case + 4 owner-core cases")
sys.exit(1 if fails else 0)
