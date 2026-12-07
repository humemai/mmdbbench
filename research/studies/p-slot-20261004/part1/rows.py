"""LineItem-shaped rows, the same fields and distributions as the #8478 Java repro (DocIngestPaths)."""
import random

MODES = ("RAIL", "SHIP", "TRUCK", "AIR", "MAIL", "FOB", "REG AIR")


def lineitems(n, seed=7, keyed=False):
    rnd = random.Random(seed)
    rows = []
    for i in range(n):
        r = {
            "l_orderkey": i // 4,
            "l_partkey": rnd.randrange(200_000),
            "l_quantity": float(1 + rnd.randrange(50)),
            "l_extendedprice": 900 + rnd.random() * 104_100,
            "l_discount": rnd.randrange(11) / 100.0,
            "l_returnflag": "ARN"[rnd.randrange(3)],
            "l_linestatus": "OF"[rnd.randrange(2)],
            "l_shipdate": "199%d-%02d-%02d" % (2 + rnd.randrange(7), 1 + rnd.randrange(12), 1 + rnd.randrange(28)),
            "l_shipmode": MODES[rnd.randrange(len(MODES))],
        }
        if keyed:
            r = {"id": i, **r}
        rows.append(r)
    return rows
