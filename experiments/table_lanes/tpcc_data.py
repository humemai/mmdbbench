"""TPC-C initial database of the table lanes: our own seeded generator, written from the TPC-C specification 5.11.0 (humemai/mmdbbench#341).

Ours, not TPC-certified, not BenchBase, and no TPC tool is used: the population rules are Clause 4.3.3.1 (cardinalities per warehouse: 1 WAREHOUSE, 10 DISTRICT,
30,000 CUSTOMER and HISTORY, 100,000 STOCK, 30,000 ORDER, 9,000 NEW-ORDER, 5 to 15 ORDER-LINE per order; 100,000 ITEM for all), the random rules are Clause 4.3.2
(a-string, n-string, the last-name syllables, NURand with the load constant C_LOAD). Results on this data are not comparable to TPC Benchmark Results.

Deterministic: every table of every warehouse draws from its own `random.Random(f"{seed}/{table}/{warehouse}")`, so the same seed and warehouse count give the same
bytes on every host and Python version (the module uses `random.Random` seeded with a str, `randint`, `randrange`, `shuffle` and `choices` only). The load constant
C_LOAD is drawn from the seed. Two choices that the specification leaves to the loader are fixed and written to the manifest: every timestamp (C_SINCE, H_DATE,
O_ENTRY_D) is 2026-01-01 00:00:00, and C_RUN (the run constant, the driver's) is not chosen here: it must satisfy |C_RUN - C_LOAD| in [65, 119] without 96 and 112.

One file per table, `|` delimited, no header, no quoting (every string is alphanumeric), NULL is the empty field, money has two decimals, rates four. Files:
item.tbl warehouse.tbl district.tbl customer.tbl history.tbl stock.tbl orders.tbl new_order.tbl order_line.tbl.

    uv run --no-project python -I experiments/table_lanes/tpcc_data.py generate --warehouses 10 --seed 20261207 --out DIR   # prints the manifest of the files as JSON
    uv run --no-project python -I experiments/table_lanes/tpcc_data.py check --warehouses 10 --out DIR                  # the twelve consistency conditions of Clause 3.3.2

Exit status of `check`: 0 when all twelve hold on every warehouse and district, 1 when one fails (each failure is one line).
"""

import argparse
import hashlib
import json
import os
import random
import string
import sys

ITEMS = 100000
DISTRICTS = 10
CUSTOMERS = 3000
ORDERS = 3000
DELIVERED = 2100  # orders 1..2100 of each district are delivered at load, 2101..3000 are new orders
STAMP = "2026-01-01 00:00:00"
ALNUM = string.ascii_letters + string.digits
SYLLABLES = ["BAR", "OUGHT", "ABLE", "PRI", "PRES", "ESE", "ANTI", "CALLY", "ATION", "EING"]
TABLES = ["item", "warehouse", "district", "customer", "history", "stock", "orders", "new_order", "order_line"]


def c_load(seed):
    return random.Random(f"{seed}/c_load").randrange(256)


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def rate(x):
    return f"{x // 10000}.{x % 10000:04d}"


def astr(rng, lo, hi):
    return "".join(rng.choices(ALNUM, k=rng.randint(lo, hi)))


def nstr(rng, n):
    return "".join(rng.choices(string.digits, k=n))


def data_str(rng, lo, hi):
    """An a-string of lo to hi characters; 10% of them hold the word ORIGINAL at a random position (Clause 4.3.3.1)."""
    s = astr(rng, lo, hi)
    if rng.randint(1, 10) == 1:
        p = rng.randint(0, len(s) - 8)
        s = s[:p] + "ORIGINAL" + s[p + 8 :]
    return s


def last_name(n):
    return SYLLABLES[n // 100] + SYLLABLES[(n // 10) % 10] + SYLLABLES[n % 10]


def nurand(rng, a, x, y, c):
    return (((rng.randint(0, a) | rng.randint(x, y)) + c) % (y - x + 1)) + x


def address(rng):
    return [astr(rng, 10, 20), astr(rng, 10, 20), astr(rng, 10, 20), astr(rng, 2, 2).upper(), nstr(rng, 4) + "11111"]


class Out:
    """A table file written in order, hashed as it is written."""

    def __init__(self, path):
        self.f, self.h, self.rows, self.bytes = open(path, "wb"), hashlib.sha256(), 0, 0

    def row(self, *fields):
        b = ("|".join("" if x is None else str(x) for x in fields) + "\n").encode("ascii")
        self.f.write(b)
        self.h.update(b)
        self.rows += 1
        self.bytes += len(b)

    def close(self):
        self.f.close()
        return {"rows": self.rows, "bytes": self.bytes, "sha256": self.h.hexdigest()}


def generate(warehouses, seed, out):
    os.makedirs(out, exist_ok=True)
    o = {t: Out(os.path.join(out, t + ".tbl")) for t in TABLES}
    cl = c_load(seed)
    rng = random.Random(f"{seed}/item/0")
    for i in range(1, ITEMS + 1):
        o["item"].row(
            i, rng.randint(1, 10000), astr(rng, 14, 24), money(rng.randint(100, 10000)), data_str(rng, 26, 50)
        )
    for w in range(1, warehouses + 1):
        rng = random.Random(f"{seed}/warehouse/{w}")
        o["warehouse"].row(w, astr(rng, 6, 10), *address(rng), rate(rng.randint(0, 2000)), money(30000000))
        rng = random.Random(f"{seed}/district/{w}")
        for d in range(1, DISTRICTS + 1):
            o["district"].row(
                d, w, astr(rng, 6, 10), *address(rng), rate(rng.randint(0, 2000)), money(3000000), ORDERS + 1
            )
        rng = random.Random(f"{seed}/customer/{w}")
        for d in range(1, DISTRICTS + 1):
            for c in range(1, CUSTOMERS + 1):
                last = last_name(c - 1) if c <= 1000 else last_name(nurand(rng, 255, 0, 999, cl))
                o["customer"].row(
                    c,
                    d,
                    w,
                    last,
                    "OE",
                    astr(rng, 8, 16),
                    *address(rng),
                    nstr(rng, 16),
                    STAMP,
                    "BC" if rng.randint(1, 10) == 1 else "GC",
                    money(5000000),
                    rate(rng.randint(0, 5000)),
                    "-10.00",
                    "10.00",
                    1,
                    0,
                    astr(rng, 300, 500),
                )
        rng = random.Random(f"{seed}/history/{w}")
        for d in range(1, DISTRICTS + 1):
            for c in range(1, CUSTOMERS + 1):
                o["history"].row(c, d, w, d, w, STAMP, "10.00", astr(rng, 12, 24))
        rng = random.Random(f"{seed}/stock/{w}")
        for i in range(1, ITEMS + 1):
            o["stock"].row(
                i,
                w,
                rng.randint(10, 100),
                *[astr(rng, 24, 24) for _ in range(DISTRICTS)],
                0,
                0,
                0,
                data_str(rng, 26, 50),
            )
        rng = random.Random(f"{seed}/orders/{w}")
        for d in range(1, DISTRICTS + 1):
            perm = list(range(1, CUSTOMERS + 1))
            rng.shuffle(perm)
            for oid in range(1, ORDERS + 1):
                delivered = oid <= DELIVERED
                cnt = rng.randint(5, 15)
                o["orders"].row(oid, d, w, perm[oid - 1], STAMP, rng.randint(1, 10) if delivered else None, cnt, 1)
                if not delivered:
                    o["new_order"].row(oid, d, w)
                for n in range(1, cnt + 1):
                    o["order_line"].row(
                        oid,
                        d,
                        w,
                        n,
                        rng.randint(1, ITEMS),
                        w,
                        STAMP if delivered else None,
                        5,
                        "0.00" if delivered else money(rng.randint(1, 999999)),
                        astr(rng, 24, 24),
                    )
    files = {t + ".tbl": o[t].close() for t in TABLES}
    return {
        "generator": "experiments/table_lanes/tpcc_data.py",
        "spec": "TPC-C 5.11.0",
        "seed": seed,
        "warehouses": warehouses,
        "c_load": cl,
        "timestamp": STAMP,
        "files": files,
    }


def rows(out, table):
    with open(os.path.join(out, table + ".tbl"), encoding="ascii") as f:
        for ln in f:
            yield ln.rstrip("\n").split("|")


def check(warehouses, out):
    """The twelve consistency conditions of Clause 3.3.2 on the files. Returns the list of failures (empty when all hold)."""
    return check_rows(warehouses, lambda table: rows(out, table))


def check_rows(warehouses, rows, delivered=None):
    """The same on any source: `rows(table)` yields the text fields of each row in the column order of the file. `delivered` is {(w, d): orders delivered since
    the load}: the 2100 of condition 11 is the initial population's, and every delivery takes one NEW-ORDER row away."""
    delivered = delivered or {}
    bad = []

    def need(ok, msg):
        if not ok:
            bad.append(msg)

    w_ytd = {int(r[0]): round(float(r[8]) * 100) for r in rows("warehouse")}
    d_ytd, d_next = {}, {}
    for r in rows("district"):
        d_ytd[(int(r[1]), int(r[0]))] = round(float(r[9]) * 100)
        d_next[(int(r[1]), int(r[0]))] = int(r[10])
    sum_d = {}
    for (w, d), v in d_ytd.items():
        sum_d[w] = sum_d.get(w, 0) + v
    for w in range(1, warehouses + 1):
        need(w_ytd[w] == sum_d[w], f"1: warehouse {w}: W_YTD {w_ytd[w]} != sum D_YTD {sum_d[w]}")
    h_w, h_d, h_c = {}, {}, {}
    for r in rows("history"):
        a = round(float(r[6]) * 100)
        h_w[int(r[4])] = h_w.get(int(r[4]), 0) + a
        h_d[(int(r[4]), int(r[3]))] = h_d.get((int(r[4]), int(r[3])), 0) + a
        k = (int(r[2]), int(r[1]), int(r[0]))
        h_c[k] = h_c.get(k, 0) + a
    for w in range(1, warehouses + 1):
        need(w_ytd[w] == h_w.get(w), f"8: warehouse {w}: W_YTD {w_ytd[w]} != sum H_AMOUNT {h_w.get(w)}")
    for k, v in d_ytd.items():
        need(v == h_d.get(k), f"9: district {k}: D_YTD {v} != sum H_AMOUNT {h_d.get(k)}")
    o_max, o_cnt, o_olcnt, o_carrier, o_cust = {}, {}, {}, {}, {}
    for r in rows("orders"):
        k = (int(r[2]), int(r[1]))
        oid = int(r[0])
        o_max[k] = max(o_max.get(k, 0), oid)
        o_cnt[k] = o_cnt.get(k, 0) + 1
        o_olcnt[(k, oid)] = int(r[6])
        o_carrier[(k, oid)] = r[5] != ""
        o_cust[(k, oid)] = int(r[3])
    no_min, no_max, no_cnt, no_set = {}, {}, {}, set()
    for r in rows("new_order"):
        k = (int(r[2]), int(r[1]))
        oid = int(r[0])
        no_min[k] = min(no_min.get(k, oid), oid)
        no_max[k] = max(no_max.get(k, oid), oid)
        no_cnt[k] = no_cnt.get(k, 0) + 1
        no_set.add((k, oid))
    ol_cnt, ol_per_order, ol_sum_c = {}, {}, {}
    for r in rows("order_line"):
        k = (int(r[2]), int(r[1]))
        oid = int(r[0])
        ol_cnt[k] = ol_cnt.get(k, 0) + 1
        ol_per_order[(k, oid)] = ol_per_order.get((k, oid), 0) + 1
        is_deliv = o_carrier.get((k, oid), False)
        need((r[6] != "") == is_deliv, f"7: order line {k} {oid} {r[3]}: OL_DELIVERY_D and O_CARRIER_ID disagree")
        if r[6] != "":
            c = (k[0], k[1], o_cust[(k, oid)])
            ol_sum_c[c] = ol_sum_c.get(c, 0) + round(float(r[8]) * 100)
    for k in d_next:
        need(
            d_next[k] - 1 == o_max.get(k) == no_max.get(k),
            f"2: district {k}: D_NEXT_O_ID-1 {d_next[k] - 1}, max O_ID {o_max.get(k)}, max NO_O_ID {no_max.get(k)}",
        )
        need(
            no_max.get(k, 0) - no_min.get(k, 1) + 1 == no_cnt.get(k, 0),
            f"3: district {k}: new orders {no_min.get(k)}..{no_max.get(k)} are {no_cnt.get(k, 0)} rows",
        )
        need(
            o_cnt.get(k, 0) - no_cnt.get(k, 0) == DELIVERED + delivered.get(k, 0),
            f"11: district {k}: {o_cnt.get(k, 0)} orders - {no_cnt.get(k, 0)} new orders != {DELIVERED + delivered.get(k, 0)}",
        )
    sums = {}
    for (k, _), v in o_olcnt.items():
        sums[k] = sums.get(k, 0) + v
    for k, v in sums.items():
        need(v == ol_cnt.get(k), f"4: district {k}: sum O_OL_CNT {v} != order lines {ol_cnt.get(k)}")
    for key, v in o_olcnt.items():
        need(v == ol_per_order.get(key, 0), f"6: order {key}: O_OL_CNT {v} != {ol_per_order.get(key, 0)} lines")
        need(o_carrier[key] == (key not in no_set), f"5: order {key}: O_CARRIER_ID and NEW-ORDER disagree")
    for r in rows("customer"):
        c = (int(r[2]), int(r[1]), int(r[0]))
        bal, ytd = round(float(r[16]) * 100), round(float(r[17]) * 100)
        need(
            bal == ol_sum_c.get(c, 0) - h_c.get(c, 0),
            f"10: customer {c}: C_BALANCE {bal} != sum OL_AMOUNT {ol_sum_c.get(c, 0)} - sum H_AMOUNT {h_c.get(c, 0)}",
        )
        need(
            bal + ytd == ol_sum_c.get(c, 0),
            f"12: customer {c}: C_BALANCE + C_YTD_PAYMENT {bal + ytd} != sum OL_AMOUNT {ol_sum_c.get(c, 0)}",
        )
    return bad


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--warehouses", type=int, required=True)
    g.add_argument("--seed", required=True)
    g.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("--warehouses", type=int, required=True)
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "generate":
        print(json.dumps(generate(a.warehouses, a.seed, a.out), indent=1))
        return 0
    bad = check(a.warehouses, a.out)
    for b in bad[:50]:
        print("FAIL condition " + b)
    print("OK: the twelve conditions hold" if not bad else f"FAIL: {len(bad)} violations")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
