#!/usr/bin/env python3
"""smoke_judge.py BUILD RUNS: does the smoke show the machinery working? Every unit ran, every data run is readable by the registered rules, a filler
was started and removed, the served engines sized themselves to 6 cpus. Prints the covariates to look at; no figure is compared. Exit 0 / 1."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402


def main(argv):
    build, root = argv
    schedule = json.load(open(os.path.join(build, "schedule.json"), encoding="utf-8"))
    want = {(u["id"], r["slot"]) for u in schedule["claims"]["m1"]["units"] for r in u["runs"] if r["role"] != "standin"}
    recs = [r for r in common.records(root) if r["claim"].startswith("m1")]
    samples = common.samples_by_claim(recs)
    bad = []
    got = set()
    for r in recs:
        if r["role"] == "filler":
            continue
        why = common.invalid_reasons(r, recs, samples) + ([] if r["verdict"] == "PASS" else [r["verdict"]])
        c = common.covariates(r, samples[r["claim_dir"]]) or {}
        threads = sorted({w for x in r["rows"] for w in str(x.get("server_cmd") or "").split() if "threads" in w or "workers" in w})
        print(f"{r['run']:22} {r['cell'][:52]:52} {r['end'] - r['start']:6.0f} s outside {c.get('outside_cores')} temp max {c.get('temp_max_c')} "
              f"throttled {c.get('throttled_share')} {threads[:3]}")
        if why:
            bad.append(f"{r['run']}: {why}")
        got.add((r["unit"], r["slot"]))
    fills = [r for r in recs if r["role"] == "filler"]
    print(f"fillers: {len(fills)} ({sum(r['verdict'] == 'KILLED' for r in fills)} removed at the end of their neighbour)")
    if want - got:
        bad.append(f"no record for {sorted(want - got)}")
    if not fills:
        bad.append("no filler ran")
    bad += [f"filler failed: {r['run']} {r['note']}" for r in fills if r["verdict"] == "FAIL"]
    for name in sorted(os.listdir(root)):
        with open(os.path.join(root, name, "SUMMARY.txt"), encoding="utf-8") as fh:
            if "containers_left=0" not in fh.read():
                bad.append(f"{name}: no clean end (containers left, or no RESULT line)")
    for b in bad:
        print("BAD", b)
    print("SMOKE OK" if not bad else f"SMOKE FAILED: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
