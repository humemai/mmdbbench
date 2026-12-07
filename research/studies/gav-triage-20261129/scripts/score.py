#!/usr/bin/env python3
"""score.py stand-in for the gav triage study: run_ab.sh calls `score.py minclean LOG` and `score.py score STUDY OUT`.
minclean is the sweep's own; score only prints each figure's ab.py verdict lines (no inbox event, no swept-SHA advance)."""
import glob
import os
import sys

SWEEP = os.path.expanduser("~/repos/humemai/mmdbbench/.notes/bench/repros/regression-sweep-7b587f73bf-laptop-20261128-full")
sys.dont_write_bytecode = True
sys.path.insert(0, SWEEP)
import score as sweep_score  # noqa: E402

if sys.argv[1] == "minclean":
    sys.exit(sweep_score.main(sys.argv[1:]))
for log in sorted(glob.glob(os.path.join(sys.argv[3], "*", "ab-verdicts.log"))):
    for f in sweep_score.parse(log):
        print(os.path.basename(os.path.dirname(log)), "|", f["name"], "| n", f["n"], "ratio", f["ratio"], "ci", f["lo"], f["hi"], sweep_score.classify(f))
