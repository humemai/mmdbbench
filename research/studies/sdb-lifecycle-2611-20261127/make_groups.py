#!/usr/bin/env python3
"""make_groups.py EXPERIMENTS: writes studies.json, groups-s.json, groups-m.json and images-arms.json of this kit, so the two plans cannot drift apart.

EXPERIMENTS is the experiments/ folder of the harness commit the kit is built from. The 24 cells are stated here (humemai/mmdbbench#211: eight
workloads at lc10k, lc100k, and lc1m) and the driver holds the generator's selection to them. Caps, memory caps and the cells the cap rule leaves
out are read from that tree, never typed."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = "b1"
ARM, LANE = "surrealdb_lifecycle", "lifecycle"
SCALES = ("lc10k", "lc100k", "lc1m")
WORKLOADS = ("empty", "doc", "doc_idx10", "graph", "graph_gav", "vector", "sparse", "ts")
SMOKE = {"lc10k": WORKLOADS, "lc1m": ("empty",)}   # every workload at the smallest size, and one cell under the 24 GB cap

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import cap_rule   # noqa: E402
import runner     # noqa: E402

data = cap_rule.load()


def label(scale, wl):
    return f"{LANE}/{scale}/{ARM}/{wl}"


def cap(scale, wl):
    rule = cap_rule.rule_cap(LANE, scale, wl, "", data)
    full = runner.TIMEOUT_BY_SCALE[scale]
    return rule if rule is not None and rule < full else full


def group(title, plan):
    cells = []
    for scale, wls in plan.items():
        mem = runner.MEM_BY_SCALE[scale]
        assert mem.endswith("g"), mem
        c = {"backend": ARM, "lane": LANE, "scale": scale, "mem_gb": int(mem[:-1])}
        if tuple(wls) != WORKLOADS:
            c["workloads"] = list(wls)
        cells.append(c)
    labels = [label(s, w) for s, wls in plan.items() for w in wls]
    return {"title": title, "arms": [ARM],
            "engine_version": "surrealdb-embedded:2.3.10 (sdk 2.0.0)",   # the held pin (SDK 2.0.0), as on the SurrealDB embedded rows of the page
            "image": "dbbench:client", "lc_iters": 5, "lc_warmup": 2, "unexpressible": ["graph_gav", "sparse"],
            "expect_labels": labels,
            "caps": {label(s, w): cap(s, w) for s, wls in plan.items() for w in wls},
            "left_out": {label(s, w): cap_rule.censored_before(LANE, s, ARM, w, "", data) for s, wls in plan.items() for w in wls
                         if cap_rule.censored_before(LANE, s, ARM, w, "", data)},
            "cells": cells}


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")


full = group("SurrealDB embedded on the lifecycle table, eight workloads at three sizes", {s: WORKLOADS for s in SCALES})
smoke = group("SurrealDB lifecycle smoke, never a result", SMOKE)
assert len(full["expect_labels"]) == 24 and len(smoke["expect_labels"]) == 9
dump("studies.json", {"s": f"cmp-sdblife-2611-s-20261127-{BUILD}", "m": f"cmp-sdblife-2611-smoke-20261127-{BUILD}", "build": BUILD})
dump("groups-s.json", {"phase": "s", "kept": [], "groups": {"sdblife": full}})
dump("groups-m.json", {"phase": "m", "kept": [], "groups": {"sdbsmoke": smoke}})
dump("images-arms.json", {"arms": [ARM]})
print("wrote studies.json groups-s.json groups-m.json images-arms.json")
print("caps:", sorted(set(full["caps"].values())), "left out by the cap rule:", full["left_out"])
