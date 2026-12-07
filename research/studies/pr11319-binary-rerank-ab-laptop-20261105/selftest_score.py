#!/usr/bin/env python3
# REMOVE WHEN: the verdict of PR 11319 is posted on ArcadeData/arcadedb#11319 and recorded in DECISIONS.md.
"""selftest_score.py: synthetic rounds through score.py (and through tools/ab.py, SCORE_NOISE=none) for every outcome of the pre-registered rule: SHIP, GRAY (interval contains 1.00), GRAY (control moved),
DROP, INVALID (A/A median outside the band), INVALID (answer check missing), WEAK (too few clean pairs), and the --mincount output. The rounds are fabricated JMH files: nothing here is a measurement.
Usage: uv run --no-project python selftest_score.py   (exit 0 = every scenario produced the expected outcome and exit code)"""
import json, os, random, subprocess, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__)); SCORE = os.path.join(H, "score.py")
ARMS = {"ad-BINARY": ("gate", 0), "ad-BINARY-head": ("gate", 1), "ad-BINARY-aa": ("aa", 1), "jv-BQ": ("control", 0), "jv-BQ-head": ("control", 1), "ad-NONE": ("none", 0), "ad-NONE-head": ("none", 1)}
TRIO = ("ad-BINARY", "ad-BINARY-head", "ad-BINARY-aa")


def make(d, ratios, rounds, answer_ok=True, seed=1, jitter=0.004):
    rnd = random.Random(seed); os.makedirs(d, exist_ok=True)
    for k in range(rounds):
        drift = 1 + 0.02 * rnd.random()   # shared per round (what pairing removes)
        for arm, (role, is_b) in ARMS.items():
            lat = 600.0 * drift * (ratios[role] if is_b else 1.0) * (1 + jitter * (rnd.random() * 2 - 1))
            metrics = {"lat": {"50.0": lat, "95.0": lat * 1.3, "99.0": lat * 1.6}}
            for metric in (("lat", "qps1", "qpsN") if arm in TRIO else ("lat",)):
                if metric == "lat": pm = {"score": lat, "scorePercentiles": metrics["lat"]}
                else: pm = {"score": 1e6 / lat * (1 if metric == "qps1" else 1.9), "scorePercentiles": {}}
                base = os.path.join(d, f"{arm}.{metric}.{k}")
                json.dump([{"primaryMetric": pm}], open(base + ".json", "w")); json.dump({"t0": 1000.0 * k, "t1": 1000.0 * k + 50, "pkg_c": 60, "throttle_ms": 0}, open(base + ".meta", "w"))
    open(os.path.join(d, "arms.txt"), "w").write("A (base; synthetic): commit " + "a" * 40 + "\nB (PR head; synthetic): commit " + "b" * 40 + "\n")
    if answer_ok: open(os.path.join(d, "answer-check.OK"), "w").write("synthetic\n")


SCEN = [  # name, ratios gate/aa/control/none (B over A), rounds, answer_ok, expected outcome, expected exit
    ("SHIP", dict(gate=0.90, aa=1.0, control=1.0, none=1.0), 14, True, "SHIP", 0),
    ("GRAY interval contains 1.00", dict(gate=1.0, aa=1.0, control=1.0, none=1.0), 14, True, "GRAY", 0),
    ("GRAY control moved", dict(gate=0.90, aa=1.0, control=1.06, none=1.0), 14, True, "GRAY", 0),
    ("DROP", dict(gate=1.08, aa=1.0, control=1.0, none=1.0), 14, True, "DROP", 0),
    ("INVALID A/A outside band", dict(gate=0.90, aa=1.06, control=1.0, none=1.0), 14, True, "INVALID", 2),
    ("INVALID answer check missing", dict(gate=0.90, aa=1.0, control=1.0, none=1.0), 14, False, "INVALID", 2),
    ("WEAK too few clean pairs", dict(gate=0.90, aa=1.0, control=1.0, none=1.0), 7, True, "WEAK", 3),
]
bad = 0
for name, ratios, rounds, ans, want, want_rc in SCEN:
    d = tempfile.mkdtemp(prefix="pr11319-selftest-"); make(d, ratios, rounds, ans)
    env = dict(os.environ, SCORE_NOISE="none")
    p = subprocess.run([sys.executable, SCORE, d], capture_output=True, text=True, env=env)
    got = [l for l in p.stdout.splitlines() if l.startswith("VERDICT ")]
    got = got[-1].split()[1] if got else "none"
    comment = os.path.exists(os.path.join(d, "comment.md")); want_comment = want in ("SHIP", "DROP", "GRAY")
    ok = got == want and p.returncode == want_rc and comment == want_comment
    print(f"{'ok  ' if ok else 'FAIL'} {name}: outcome {got} (want {want}), exit {p.returncode} (want {want_rc}), comment.md {comment} (want {want_comment})")
    if not ok:
        bad += 1; print(p.stdout[-1500:], p.stderr[-800:])
    if name == "SHIP":
        mc = subprocess.run([sys.executable, SCORE, d, "--mincount"], capture_output=True, text=True, env=env).stdout.strip()
        print(f"     --mincount: {mc}"); bad += 0 if mc.startswith("MINCLEAN ") and int(mc.split()[1]) >= 10 else 1
sys.exit(1 if bad else 0)
