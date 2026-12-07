#!/usr/bin/env python3
"""Check that build_sizes.draw_bindings draws the SAME bindings as the harness (experiments/document_lanes/document_data.draw_params), on synthetic works.
Not part of a run: a test of the kit, run once by hand with the harness folder. It also compares every drawn binding's match count with a brute-force scan.
Run: uv run --no-project python -I check_mirror.py --harness ~/repos/humemai/mmdbbench/experiments/document_lanes [--works 6000]"""
import argparse, json, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sizes as bs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--harness", required=True)
ap.add_argument("--works", type=int, default=6000)
a = ap.parse_args()
sys.path.insert(0, a.harness)
import document_data as dd  # noqa: E402

with tempfile.TemporaryDirectory() as root:
    dd.write_synthetic(root, a.works, 12000, seed=7)
    load, ins = dd.files_of(root, "load"), dd.files_of(root, "insert")
    docs = [d for _, d, _ in dd.iter_docs(load)]
    bad = 0
    for profile in ("smoke", "small", "micro"):
        p = dd.PROFILES[profile]
        n = dd.sizes(profile)
        try:
            params, _ = dd.draw_params(load, ins, profile, log=lambda *x: None)
        except SystemExit as e:
            print(profile, "harness cannot draw here:", e)
            continue
        agg = bs.new_agg()
        for d in docs:
            bs.agg_add(agg, d)
        mine = bs.draw_bindings(agg, p["K"], n["d07a"], dd.SEED, {"D08": 20, "D10": 20, "D11": 5, "D13": 5}, dd.D07A_TARGET)
        mt = bs.Matcher(agg)
        for q in ("D08", "D09", "D10", "D11", "D13", "D07a"):
            same = mine[q] == params[q]
            bad += not same
            print(profile, q, "same" if same else "DIFFERENT", len(mine[q]))
            if not same:
                print("  mine   ", json.dumps(mine[q])[:300])
                print("  harness", json.dumps(params[q])[:300])
        for b in mine["D08"]:
            want = sum(1 for d in docs if d.get("type") == b["type"] and d.get("publication_year") == b["year"])
            bad += want != mt.d08(b)
        for b in mine["D09"]:
            want = sum(1 for d in docs if isinstance(d.get("cited_by_count"), int) and b["lo"] <= d["cited_by_count"] < b["hi"])
            bad += want != mt.d09(b)
        for b in mine["D10"]:
            want = sum(1 for d in docs if dd.g(d, "open_access", "oa_status") == b["status"] and isinstance(d.get("publication_year"), int) and d["publication_year"] >= b["year"])
            bad += want != mt.d10(b)
        for b in mine["D11"]:
            want = sum(1 for d in docs if any(isinstance(t, dict) and t.get("id") == b["topic"] for t in d.get("topics") or []))
            bad += want != mt.d11(b)
        for b in mine["D13"]:
            want = sum(1 for d in docs if (dd.doi_registrant(d) or "").startswith(b["prefix"]) and dd.doi_registrant(d))
            bad += want != mt.d13(b)
        for b in mine["D07a"]:
            want = sum(1 for d in docs if d.get("type") == b["type"] and d.get("publication_year") == b["year"] and isinstance(d.get("cited_by_count"), int) and d["cited_by_count"] >= b["cbc_min"])
            bad += want != mt.d07a(b)
    print("MIRROR", "FAIL" if bad else "PASS", "differences:", bad)
    sys.exit(1 if bad else 0)
