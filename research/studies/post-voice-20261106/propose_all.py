"""propose_all.py INVENTORY.json OUT.json: for every item of the author since 2026-07-01 outside stateloop/humemai/tae898 that contains first-person-plural words, compute the proposed rewrite (transform.propose), its flags and its verify result.
Items are classed: auto (issue, PR or discussion body without flags, verify ok), review (anything flagged, every comment, or a verify failure). Prints the class counts. Read-only."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transform import propose, verify  # noqa: E402

import re  # noqa: E402

PRON = re.compile(r"\b(we|we're|we've|we'll|we'd|our|ours|ourselves|us|let's)\b", re.I)


def strip(t):
    return " ".join(chunk for prot, chunk in __import__("transform")._split(t) if not prot)


inv = json.load(open(sys.argv[1]))
rows = []
for it in inv:
    if it["repo"].startswith(("stateloop/", "humemai/", "tae898/")) or it["createdAt"] < "2026-07-01":
        continue
    title, body = it["title"] or "", it["body"]
    if not PRON.search(strip(title + "\n" + body)):
        continue
    nt, ft = propose(title) if title else (title, [])
    nb, fb = propose(body)
    okt, wt = verify(title, nt) if title else (True, "ok")
    okb, wb = verify(body, nb)
    flags = ft + fb
    ok = okt and okb
    cls = "review" if (flags or not ok or it["kind"].endswith("comment")) else "auto"
    rows.append({**it, "new_title": nt, "new_body": nb, "flags": flags, "verify": [okt, wt, okb, wb], "ok": ok, "class": cls})
json.dump(rows, open(sys.argv[2], "w"))
from collections import Counter  # noqa: E402

print("items:", len(rows), dict(Counter(r["class"] for r in rows)))
print("verify failures:", sum(1 for r in rows if not r["ok"]))
print("flagged:", sum(1 for r in rows if r["flags"]))
print("review by kind:", dict(Counter(r["kind"] for r in rows if r["class"] == "review")))
print("auto by kind:", dict(Counter(r["kind"] for r in rows if r["class"] == "auto")))
random.seed(7)
auto = [r for r in rows if r["class"] == "auto"]
print("sample of 5 auto edits (first changed words):")
for r in random.sample(auto, min(5, len(auto))):
    a, b = r["body"].split(), r["new_body"].split()
    ch = [(x, y) for x, y in zip(a, b) if x != y][:3]
    print("  ", r["repo"], r["kind"], r["url"].split("/")[-1], ch)
