#!/usr/bin/env python3
# REMOVE WHEN: the remote tx-atomicity check of 2026-10-21 is read and any finding filed or dropped
"""compare.py EMBEDDED.jsonl HTTP.jsonl [BOLT.jsonl] [--rows CLASSPAIR]  per class: embedded vs HTTP vs Bolt; graph_sizes agreement; the differing cases listed by group.
Remote classes: aborted / aborted-same = the server rolled the whole transaction back itself (final graph = setup graph; -same: the expected graph is the setup graph too)."""
import json, sys, collections
def load(p): return {r["id"]: r for r in map(json.loads, open(p)) if "class" in r}
a = [x for x in sys.argv[1:] if not x.startswith("--")]
emb = load(a[0]); rem = {"http": load(a[1])}
if len(a) > 2: rem["bolt"] = load(a[2])
for p, R in rem.items():
    print("==", p, "cases", len(R), "| embedded classes on them:", dict(collections.Counter(emb[i]["class"] for i in R)))
    print("  %s classes:" % p, dict(collections.Counter(r["class"] for r in R.values())))
    t = collections.Counter((emb[i]["class"], r["class"]) for i, r in R.items())
    for (e, x), n in sorted(t.items()): print("  embedded %-15s -> %-15s %d" % (e, x, n))
    # final graph: the remote final graph equals the setup graph (aborted/commit-refused) or the expected graph (ok); sizes compared with the embedded run's
    sz = collections.Counter()
    for i, r in R.items():
        e = emb[i]; es, rs = e.get("graph_sizes"), r.get("graph_sizes")
        if es and rs: sz["sizes-equal" if es == rs else "sizes-differ"] += 1
        else: sz["no-sizes"] += 1
    print("  graph_sizes (setup/expected/final) vs embedded:", dict(sz))
    # per mechanism x class pair, for the pairs that are not the expected rollback equivalents
    exp_pairs = {("commit-refused", "aborted"), ("commit-refused", "aborted-same"), ("ok", "aborted-same"), ("ok", "ok"), ("commit-refused", "commit-refused"), ("ok", "aborted")}
    odd = collections.defaultdict(list)
    for i, r in R.items():
        k = (emb[i]["class"], r["class"])
        same_sz = emb[i].get("graph_sizes") == r.get("graph_sizes")
        if k not in exp_pairs or (k[1] != "aborted" and not same_sz):   # an aborted remote run loses what the embedded run kept: listed in the summary, not as odd
            odd[(k, emb[i]["mech"], emb[i]["action"], "" if same_sz else "sizes-differ")].append(i)
    for k, ids in sorted(odd.items(), key=lambda kv: -len(kv[1])): print("  ODD", k, len(ids), ids[:3])
