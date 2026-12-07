#!/usr/bin/env python3
"""build_prereg.py NOTES BUILD: PREREG.md from PREREG.md.in, with every count and hash read from the built folder. Refuses an em dash, a left token,
and a text built from fewer than three solo rounds unless it says DRAFT. Carries no wall time and no figure of any solo row."""
import collections
import hashlib
import json
import os
import re
import sys

notes, build = sys.argv[1:3]
cells_doc = json.load(open(os.path.join(build, "cells.json"), encoding="utf-8"))
sched = json.load(open(os.path.join(build, "schedule.json"), encoding="utf-8"))
cells, left = cells_doc["cells"], cells_doc["left_out"]


def sha(name):
    return hashlib.sha256(open(os.path.join(build, name), "rb").read()).hexdigest()


def commit(study):
    return re.search(r"^COMMIT=([0-9a-f]{40})", open(os.path.join(build, "src", study, "config.env")).read(), re.M).group(1)


classes = collections.Counter(c["class"] for c in cells)
big = [c for c in left if c["reason"].startswith("memory")]
rounds = cells_doc["solo_rounds_read"]
short = sum(len(c["solo_rounds"]) < 3 for c in cells)
studies = collections.Counter(c["study"] for c in cells)
standin = os.path.exists(os.path.join(build, "STANDIN.txt"))
final = not standin and rounds == [1, 2, 3] and not short and set(studies) == {"b5", "crate", "sdblife"}
bal = sched["balance"]
tokens = {
    "STATUS": "" if final else (f"**DRAFT, not to be posted.** Built {'from stand-in companion runs, ' if standin else ''}with {short} cell(s) short of three "
                                "solo runs. The counts and hashes below change with the rebuild after every solo claim has ended."),
    "NCELLS": str(len(cells)),
    "NB5": str(studies.get("b5", 0)), "NCRATE": str(studies.get("crate", 0)), "NSDB": str(studies.get("sdblife", 0)),
    "NBIG": str(len(big)),
    "BIGLIST": "\n".join(f"- `{c['id']}`" for c in big),
    "NOTHER": str(len(left) - len(big)),
    "CLASSES": ", ".join(f"{k} {classes[k]}" for k in ("memory", "disk", "compute", "heat", "light")),
    "PAIRS": str(bal["pairs"]), "STANDINS": str(bal["standin_pairs"]), "ANCHORS": str(sum(bal["anchors"].values())), "CHECKS": str(bal["solo_check_runs"]),
    "CLAIMS": str(bal["claims"]), "SEED": str(sched["seed"]),
    "H_B5": commit("b5")[:10], "H_CRATE": commit("crate")[:10], "H_SDB": commit("sdblife")[:10],
    "ODDS": open(os.path.join(notes, "odds.out.txt"), encoding="utf-8").read().rstrip(),
    "LOCK": "\n".join(f"{sha(n)}  {n}" for n in ("SHA256SUMS", "cells.json", "schedule.json", "bounds.txt", "analyze.py", "common.py", "inventory.py",
                                                 "plan.py", "pair_driver.py", "cellspec.py", "slot_runner.py")),
}
text = open(os.path.join(notes, "PREREG.md.in"), encoding="utf-8").read()
for k, v in tokens.items():
    text = text.replace(f"@@{k}@@", v)
if "@@" in text or ", " in text or "–" in text:
    raise SystemExit("PREREG: a token is left, or a dash that is not allowed")
with open(os.path.join(notes, "PREREG.md"), "w", encoding="utf-8") as fh:
    fh.write(text.lstrip("\n"))
print("PREREG.md written" + ("" if final else " (marked DRAFT)"))
