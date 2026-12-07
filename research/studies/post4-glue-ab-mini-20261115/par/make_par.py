#!/usr/bin/env python3
"""make_par.py TAG PR [PR PR] (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). ON THE MINI: writes a lane-kit STUDY FOLDER ($MINI_ROOT/par/TAG/) in the template format of research/mini-ab-lanes-20261114
(study.json, run_one.sh, score command, SHA256SUMS) that hosts the registered post4 units, so that lanes.sh can run them on the three compare pairs at once (README section 3, the parallel experiment).

One PR given: the SAME candidate on all three lanes (each lane runs the candidate's whole unit set, each with its own A/A arm Z): the validation of parallel compare lanes against the solo run of that candidate.
Three PRs given: lane k runs candidate k (its own B wheels, trees under base-c<PR>, units of cand/<PR>.env): the throughput use, three candidates at a time.
Nothing of the registered study changes: post4_ab.py and score.py are copied byte for byte (their sha256 go into SHA256SUMS and are checked by lanes.py at every start); the rules (rounds 0..12, +2 while a gating figure is WEAK or
INVALID, cap 20, arms ABZ, ABBA rotation) are those of the study (the lane runner's template has the same ones).
Usage: python3 -I make_par.py TAG 393            # the validation shape
       python3 -I make_par.py TAG 389 392 393    # three candidates
"""
import hashlib
import json
import os
import re
import shutil
import sys

HOME = os.path.expanduser("~")
ROOT = os.path.join(HOME, "studies/post4-glue-ab-20261115")
STUDY = os.path.join(ROOT, "repros/post4-glue-ab-laptop-20261114")
KIT = os.path.join(STUDY, "mini")
tag, prs = sys.argv[1], sys.argv[2:]
if not re.fullmatch(r"[a-z0-9-]+", tag) or len(prs) not in (1, 3) or any(not re.fullmatch(r"3[89]\d", p) for p in prs):
    sys.exit(__doc__)
if len(prs) == 1:
    prs = prs * 3
D = os.path.join(ROOT, "par", tag)
if os.path.exists(D):
    sys.exit(f"{D} exists: a par study folder is used once")
os.makedirs(D)


def units_of(pr):
    txt = open(os.path.join(STUDY, "cand", f"{pr}.env")).read()
    m = re.search(r'^UNITS="([^"]*)"', txt, re.M)
    return [x.split(":")[0] for x in m.group(1).split()]


lane_sets, units = {}, {}
for k, pr in enumerate(prs, 1):
    us = units_of(pr)
    lane_sets[str(k)] = us
    for u in us:
        units[u] = "ABZ"
study = {
    "id": f"post4-par-{tag}",
    "check_line": "CHECK ok {unit}",
    "env": {"GLUE_SCALE": "full"},
    "files": ["post4_ab.py", "score.py", "run_one.sh", "lane_score.py"],
    "lane_sets": {"3": lane_sets},
    "max_round": 20, "rounds": 12, "topup_step": 2,
    "note": "the registered post4 units on the lane kit; lane k runs lane_cand.json[k]; scoring per lane by lane_score.py through the registered score.py",
    "run_one": "run_one.sh",
    "score": ["{py}", "-I", "{study}/lane_score.py", "{out}"],
    "units": units,
}
json.dump(study, open(os.path.join(D, "study.json"), "w"), indent=1, sort_keys=True)
json.dump({str(k): pr for k, pr in enumerate(prs, 1)}, open(os.path.join(D, "lane_cand.json"), "w"))
for f in ("post4_ab.py", "score.py"):
    shutil.copyfile(os.path.join(STUDY, f), os.path.join(D, f))
for f in ("run_one.sh", "lane_score.py"):
    shutil.copyfile(os.path.join(KIT, "par", f), os.path.join(D, f))
    os.chmod(os.path.join(D, f), 0o755)
with open(os.path.join(D, "SHA256SUMS"), "w") as fh:
    for f in study["files"]:
        fh.write(hashlib.sha256(open(os.path.join(D, f), "rb").read()).hexdigest() + "  " + f + "\n")
print(f"wrote {D}: lanes {prs}, units {sorted(units)}")
