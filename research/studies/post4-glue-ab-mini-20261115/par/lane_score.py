#!/usr/bin/env python3
"""lane_score.py LANE_OUT (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). The score command of the par study folders (study.json "score"): lanes.py calls it with the lane's out directory
(<run>/lane<k>/out, holding ab/<unit>.<arm>.<round>.{txt,meta,err} as the registered run_ab.sh writes them). The registered score.py also reads OUT/units.txt, OUT/arms.txt and OUT/probe/<unit>.{A,B}.txt (the
untimed probe step of run_ab.sh, which the lane runner does not have): the probes and arms.txt of the SOLO run of the lane's candidate (cand-<PR> in the registered study folder, same wheels) are copied in, units.txt is the
set of units the lane ran. Then the registered score.py runs on that directory, unchanged (SCORE_NOISE is set by lanes.py when it has a slice; otherwise `none` is NOT used: the noise file is the mini's own sampler)."""
import glob
import json
import os
import shutil
import subprocess
import sys

OUT = os.path.abspath(sys.argv[1])
H = os.path.dirname(os.path.abspath(__file__))
lane = os.path.basename(os.path.dirname(OUT)).replace("lane", "")
pr = json.load(open(os.path.join(H, "lane_cand.json")))[lane]
SOLO = os.path.expanduser(f"~/studies/post4-glue-ab-20261115/repros/post4-glue-ab-laptop-20261114/cand-{pr}")
if not os.path.isdir(SOLO + "/probe"):
    sys.exit(f"lane_score.py: the solo run of #{pr} has no probe folder ({SOLO}/probe): run it solo first")
os.makedirs(OUT + "/probe", exist_ok=True)
for f in glob.glob(SOLO + "/probe/*"):
    shutil.copy(f, OUT + "/probe/")
shutil.copy(SOLO + "/arms.txt", OUT + "/arms.txt")
units = sorted({os.path.basename(p).split(".")[0] for p in glob.glob(OUT + "/ab/*.txt")})
open(OUT + "/units.txt", "w").write("\n".join(units) + "\n")
rc = subprocess.run([sys.executable, "-I", os.path.join(H, "score.py"), OUT]).returncode
sys.exit(rc)
