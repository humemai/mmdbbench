#!/usr/bin/env python3
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
"""classify.py OUT.jsonl [N=3]: counts per class, per class x kind for the non-ok classes, and the first N examples per class."""
import json, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
hdr = [r for r in rows if "engine" in r]; rows = [r for r in rows if "class" in r]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
if hdr: print("engine", hdr[0]["engine"], "| prelude errors:", len(hdr[0].get("prelude_errors", [])), *hdr[0].get("prelude_errors", []), sep="\n  ")
print("cases", len(rows)); cc = collections.Counter(r["class"] for r in rows)
for k, v in cc.most_common(): print("  %-16s %d" % (k, v))
print("spurious refusals:", sum(1 for r in rows if "spurious" in r.get("note", "")), "| aborted whole tx:", sum(1 for r in rows if r.get("aborted")),
      "| B failed outside command():", sum(1 for r in rows if r.get("b_threw") and r.get("b_phase") != "command"))
for cl in cc:
    if cl in ("ok",): continue
    bk = collections.Counter((r["tmpl"], r["action"]) for r in rows if r["class"] == cl)
    print("\n== %s by kind x action (top 12)" % cl, *["  %s %s: %d" % (k[0], k[1], v) for k, v in bk.most_common(12)], sep="\n")
    for r in [r for r in rows if r["class"] == cl][:n]: print("  e.g.", json.dumps(r)[:700])
