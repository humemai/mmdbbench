#!/usr/bin/env python3
"""make_followup.py: writes followup-order.md, the follow-up comment for ArcadeData/arcadedb#11007 on the query-order test (2026-10-31), from
out-timing/TIMING.txt (sweep order knows2, tagcreator, replyknows) and out-order/TIMING.txt (replyknows, knows2, tagcreator) only.
Exit 1 when a file, a row or the order line is missing."""
import os, re, sys

H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "followup-order.md"); SRC = []


def die(m):
    sys.exit("make_followup: " + m)


def read(p):
    if not os.path.exists(p):
        die("missing " + p)
    SRC.append(p)
    return open(p).read()


def sweep(path):
    t = read(path); sec = t[t.index("SWEEP SHAPE"):]
    jv = re.search(r"JVMs A (\d+), B (\d+)", sec)
    rows = {m.group(1): m.groups()[1:] for m in re.finditer(
        r"^\s*(knows2|tagcreator|replyknows)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+median ([\d.]+), min ([\d.]+), max ([\d.]+)", sec, re.M)}
    if not jv or len(rows) != 3:
        die(f"{path}: sweep table not parsed")
    pos = {m.group(1): m.groups()[1:] for m in re.finditer(r"^\s*(first|warm|run \d)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", sec[sec.index("by position"):], re.M)}
    return jv.groups(), rows, pos


def order_of(folder):
    logs = [f for f in os.listdir(folder) if f.startswith("sweep-") and f.endswith(".log")]
    orders = set()
    for f in logs:
        m = re.search(r"^SWEEP_ORDER (\S+)", read(os.path.join(folder, f)), re.M)
        orders.add(m.group(1) if m else "knows2,tagcreator,replyknows")   # logs from before the option print no line: the default order
    if len(orders) != 1:
        die(f"{folder}: mixed or missing orders {orders}")
    return orders.pop().split(",")


(j1, r1, p1), (j2, r2, p2) = sweep(os.path.join(H, "out-timing", "TIMING.txt")), sweep(os.path.join(H, "out-order", "TIMING.txt"))
o1, o2 = order_of(os.path.join(H, "out-timing")), order_of(os.path.join(H, "out-order"))
if o1 != ["knows2", "tagcreator", "replyknows"] or o2 != ["replyknows", "knows2", "tagcreator"]:
    die(f"unexpected orders {o1} {o2}")
nth = {1: "first", 2: "second", 3: "third"}
tab = ["| Query | B/A, sweep order (position) | per-round B/A: median, min, max | B/A, replyknows first (position) | per-round B/A: median, min, max |",
       "|---|---:|---|---:|---|"]
for q in ("replyknows", "knows2", "tagcreator"):
    a, b = r1[q], r2[q]
    tab.append(f"| `{q}` | {a[2]} ({nth[o1.index(q) + 1]}) | {a[3]}, {a[4]}, {a[5]} | {b[2]} ({nth[o2.index(q) + 1]}) | {b[3]}, {b[4]}, {b[5]} |")
f1 = p1.get("run 1"); f2 = p2.get("run 1")
if not f1 or not f2:
    die("run 1 position missing")
md = f"""Follow-up with one more untimed check, on the hypothesis above (the queries that run first make the difference). Same program and jars as the `Where the difference shows` section (`e5040d0339` against `888b83c926`, {j1[0] if j1 == j2 else str(j1[0]) + ' and ' + str(j2[0])} fresh JVMs per arm in each order, A and B alternating, 2 CPUs pinned, JDK 25), `sweep` mode, once in the benchmark's order and once with `replyknows` first (the attached program with one change: `sweep()` runs the queries in the order of `-Dsweep.order=replyknows,knows2,tagcreator`, default unchanged). B/A is the ratio of the medians of the per-JVM medians, above 1 means main is slower.

{chr(10).join(tab)}

With `replyknows` first, main is not slower on it; the query that runs third is the one where main looks slower, in both orders. That fits the reading that the earlier shapes are involved. Two limits: {min(int(j1[0]), int(j2[0]))} JVMs per arm give wide per-round ranges, and a `replyknows` that runs first is measured in a much colder state (median of the first timed run {f2[0]} ms on 26.10.2, against {f1[0]} ms when it runs third), so this narrows the question rather than settles it. We have not run JIT compilation or inlining logs.
"""
if ", " in md:
    die("em dash in the text")
open(OUT, "w").write(md)
open(OUT + ".sources", "w").write("\n".join(sorted(set(SRC))) + "\n")
print(f"make_followup: wrote {OUT}")
