"""make_batches.py PROPOSALS.json OUTDIR N: split the items of class "review" into N balanced text batches for agents. Each item shows its id, kind, repo, url, flags, the opening of the body (who is addressed),
and a window around every first-person-plural occurrence with its index; the agent decides per occurrence whether it means the author alone (change) or a group that includes someone else (keep).
Also writes OUTDIR/batch-K.index.json (the occurrence counts per id) so the decisions can be validated. Read-only."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transform import windows  # noqa: E402

rows = [r for r in json.load(open(sys.argv[1])) if r["class"] == "review"]
out, n = sys.argv[2], int(sys.argv[3])
batches, sizes = [[] for _ in range(n)], [0] * n
for r in sorted(rows, key=lambda r: -len(r["body"])):
    k = sizes.index(min(sizes))
    batches[k].append(r)
    sizes[k] += len(r["body"])
for k, b in enumerate(batches, 1):
    lines, index = [], {}
    for r in sorted(b, key=lambda r: r["createdAt"]):
        parts = [("title", r["title"] or ""), ("body", r["body"])]
        occ = {}
        for field, text in parts:
            if not text:
                continue
            ws = windows(text, 120)
            occ[field] = [w["i"] for w in ws]
            if ws:
                lines.append(f"### {r['id']} | {r['kind']} | {r['repo']} | {r['url']} | field={field}" + (f" | flags={r['flags']}" if r["flags"] and field == "body" else ""))
                if field == "body":
                    lines.append("OPENING: " + r["body"][:160].replace("\n", " "))
                for w in ws:
                    lines.append(f"  [{w['i']}] {w['ctx']}")
                lines.append("")
        index[r["id"]] = occ
    open(f"{out}/review-{k}.txt", "w").write("\n".join(lines))
    json.dump(index, open(f"{out}/review-{k}.index.json", "w"))
    print(f"review-{k}.txt: {len(b)} items, {len(chr(10).join(lines))} chars")
