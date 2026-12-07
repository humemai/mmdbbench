"""Print the cost table of the transactions page and of AUDIT.md from raw/cost-*.jsonl and raw/batch-ab-*.jsonl (no number is typed)."""

import json
import sys

D = "$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124/raw"


def load(path):
    return [json.loads(line) for line in open(path)]


def sig3(x):
    if x >= 1000:
        return f"{int(round(x, -2 if x < 100000 else -3)):,}"
    return f"{int(round(x))}"


rows = {}
for w in ("jvm", "native"):
    for d in load(f"{D}/cost-{w}.jsonl"):
        if d["what"] == "rows_per_second":
            rows[(w, d["wal"])] = d

names = {"jvm": "`arcadedb-jvm`", "native": "`arcadedb`"}
wal_names = {
    "no": "default (`set_wal_flush(\"no\")`), 10,000 rows",
    "yes_nometadata": "`set_wal_flush(\"yes_nometadata\")`, 2,000 rows",
    "yes_full": "`set_wal_flush(\"yes_full\")`, 500 rows",
}
mode = sys.argv[1]
if mode == "adoc":
    print('[cols="3,2,2,2,1"]')
    print("|===")
    print("| WAL flush and rows | Package | One transaction, rows per second | Bare writes, rows per second | Ratio")
    for wal in ("no", "yes_nometadata", "yes_full"):
        for w in ("jvm", "native"):
            d = rows[(w, wal)]
            one, bare = d["tx1"]["median"], d["auto"]["median"]
            print()
            r = one / bare
            print(f"| {wal_names[wal]}\n| {names[w]}\n| {sig3(one)}\n| {sig3(bare)}\n| {r:.1f}" if r < 10 else f"| {wal_names[wal]}\n| {names[w]}\n| {sig3(one)}\n| {sig3(bare)}\n| {r:.0f}")
    print("|===")
elif mode == "md":
    print("| WAL flush, rows | package | one tx | bare (auto) | tx per row | save() one tx | save() bare | one tx / bare |")
    print("|---|---|---|---|---|---|---|---|")
    for wal in ("no", "yes_nometadata", "yes_full"):
        for w in ("jvm", "native"):
            d = rows[(w, wal)]
            f = lambda k: f"{sig3(d[k]['median'])} ({sig3(d[k]['min'])} to {sig3(d[k]['max'])})"
            print(f"| {wal}, {d['n']} | {w} | {f('tx1')} | {f('auto')} | {f('txrow')} | {f('save_tx1')} | {f('save_auto')} | {d['tx1']['median'] / d['auto']['median']:.1f} |")
