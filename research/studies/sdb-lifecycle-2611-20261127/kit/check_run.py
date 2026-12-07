#!/usr/bin/env python3
"""check_run.py <out folder> [--phase s|p|m]: the reading of one finished claim, plan README section 9 items 1 to 3, in one command.

Reads SUMMARY.txt (the last RESULT line), lane-check.json (the start checks) and, when the Worker wrote it, lane-evidence.json (the end record), and
prints OK, SUSPECT or BAD with the sentences. Exit 0 OK, 1 SUSPECT, 2 BAD. It judges the host, not the numbers: rows are read by the repo's own gates.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cell_driver import evidence_problems  # noqa: E402


def main(argv):
    out = argv[1]
    phase = argv[argv.index("--phase") + 1] if "--phase" in argv else os.path.basename(out)[:1]
    lanes_ok = {"solo"}   # every claim of this kit runs on solo (the tpch1 cell needs 16 GB, a compare lane has 12), the smoke too
    if phase == "m":
        phase = "s"
    images = os.path.basename(out.rstrip("/")).endswith("0-images")
    if images:   # the images claim: lane solo, untimed, so its CPU and throttle figures judge nothing
        phase, lanes_ok = "s", {"solo"}
    bad, sus = [], []
    summ = os.path.join(out, "SUMMARY.txt")
    last = [x for x in open(summ).read().splitlines() if x.startswith("RESULT")] if os.path.exists(summ) else []
    if not last or not last[-1].startswith("RESULT PASS"):
        bad.append(f"SUMMARY.txt: {last[-1] if last else 'no RESULT line'}")
    if os.path.exists(os.path.join(out, "REFUSED.txt")):
        bad.append("REFUSED.txt exists")
    ev = os.path.join(out, "lane-evidence.json")
    if not os.path.exists(ev):
        sus.append("no lane-evidence.json yet (the Worker writes it when the job ends)")
    else:
        rec = json.load(open(ev))
        print("INFO throttle_ms", rec.get("throttle_ms"), "(phase S: reported, never a verdict)" if phase == "s" else "")
        for sev, t in evidence_problems(rec, phase, lanes_ok):
            if not (images and sev == "SUSPECT"):
                (bad if sev == "REFUSE" else sus).append(t)
    for t in bad:
        print("BAD", t)
    for t in sus:
        print("SUSPECT", t)
    print("OK" if not bad and not sus else "verdict " + ("BAD" if bad else "SUSPECT"))
    return 2 if bad else 1 if sus else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
