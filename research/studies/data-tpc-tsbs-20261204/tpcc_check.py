"""The twelve consistency conditions of TPC-C Clause 3.3.2 on the generated initial database (the load state), plus row counts and the manifest hashes (stdlib only).
Run: python tpcc_check.py --dir DIR --manifest tpcc_manifest.json --out result.json
Money is summed in integer cents. A condition is true for every warehouse (1, 2, 8, 9), district (2, 3, 4, 9, 11), order (5, 6, 7) or customer (10, 12)."""
import argparse
import array
import json
import os

import common as C
from common import say


def cents(s):
    neg = s.startswith("-")
    a, _, b = s.lstrip("-").partition(".")
    v = int(a) * 100 + int((b + "00")[:2])
    return -v if neg else v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    W = man["warehouses"]
    res = {"warehouses": W, "conditions": {}, "files": {}}
    bad = {}

    def fail(cond, what):
        bad.setdefault(cond, []).append(what)

    # file hashes against the manifest
    for name, t in man["tables"].items():
        sha, n = C.sha256_file(os.path.join(a.dir, t["file"]), True)
        ok = sha == t["sha256"] and n == t["bytes"]
        res["files"][name] = ok
        if not ok:
            fail("files", name)
    wd = lambda w, d: (w - 1) * 10 + (d - 1)  # noqa: E731
    ND = W * 10
    w_ytd = [0] * (W + 1)
    with open(os.path.join(a.dir, "warehouse.csv")) as f:
        for ln in f:
            p = ln.rstrip("\n").split(",")
            w_ytd[int(p[0])] = cents(p[8])
    d_ytd, d_next = [0] * ND, [0] * ND
    with open(os.path.join(a.dir, "district.csv")) as f:
        for ln in f:
            p = ln.rstrip("\n").split(",")
            i = wd(int(p[1]), int(p[0]))
            d_ytd[i], d_next[i] = cents(p[9]), int(p[10])
    # cond 1
    sum_d = [0] * (W + 1)
    for w in range(1, W + 1):
        sum_d[w] = sum(d_ytd[wd(w, d)] for d in range(1, 11))
        if w_ytd[w] != sum_d[w]:
            fail(1, f"w{w}")
    # customers: balance, ytd payment
    NC = ND * 3000
    c_bal, c_ytd = array.array("q", [0]) * NC, array.array("q", [0]) * NC
    with open(os.path.join(a.dir, "customer.csv")) as f:
        for ln in f:
            p = ln.split(",", 17)
            k = wd(int(p[2]), int(p[1])) * 3000 + int(p[0]) - 1
            c_bal[k], c_ytd[k] = cents(p[16]), cents(p[17].split(",", 1)[0])
    # history: conditions 8 and 9 and customer payments for 10
    h_w, h_d, h_c = [0] * (W + 1), [0] * ND, array.array("q", [0]) * NC
    with open(os.path.join(a.dir, "history.csv")) as f:
        for ln in f:
            p = ln.split(",", 7)
            amt = cents(p[6])
            h_w[int(p[4])] += amt
            h_d[wd(int(p[4]), int(p[3]))] += amt
            h_c[wd(int(p[2]), int(p[1])) * 3000 + int(p[0]) - 1] += amt
    for w in range(1, W + 1):
        if w_ytd[w] != h_w[w]:
            fail(8, f"w{w}")
    for i in range(ND):
        if d_ytd[i] != h_d[i]:
            fail(9, f"d{i}")
    # orders
    NO_ = ND * 3000
    o_cust = array.array("i", [0]) * NO_
    o_carrier_null = bytearray(NO_)
    o_cnt = array.array("b", [0]) * NO_
    d_max_o, d_orders = [0] * ND, [0] * ND
    d_sum_cnt = [0] * ND
    with open(os.path.join(a.dir, "orders.csv")) as f:
        for ln in f:
            p = ln.rstrip("\n").split(",")
            di = wd(int(p[2]), int(p[1]))
            k = di * 3000 + int(p[0]) - 1
            o_cust[k] = int(p[3])
            o_carrier_null[k] = 1 if p[5] == "" else 0
            o_cnt[k] = int(p[6])
            d_max_o[di] = max(d_max_o[di], int(p[0]))
            d_orders[di] += 1
            d_sum_cnt[di] += int(p[6])
    no_min, no_max, no_n = [10**9] * ND, [0] * ND, [0] * ND
    in_no = bytearray(NO_)
    with open(os.path.join(a.dir, "new_order.csv")) as f:
        for ln in f:
            p = ln.split(",")
            di = wd(int(p[2]), int(p[1]))
            o = int(p[0])
            no_min[di], no_max[di] = min(no_min[di], o), max(no_max[di], o)
            no_n[di] += 1
            in_no[di * 3000 + o - 1] = 1
    for i in range(ND):
        if not (d_next[i] - 1 == d_max_o[i] == no_max[i]):
            fail(2, f"d{i}")
        if no_n[i] and no_max[i] - no_min[i] + 1 != no_n[i]:
            fail(3, f"d{i}")
        if d_orders[i] - no_n[i] != 2100:
            fail(11, f"d{i}")
    for k in range(NO_):
        if bool(o_carrier_null[k]) != bool(in_no[k]):
            fail(5, f"order {k}")
            break
    # order lines
    ol_n, ol_null = array.array("b", [0]) * NO_, array.array("b", [0]) * NO_
    d_ol = [0] * ND
    c_amt = array.array("q", [0]) * NC
    with open(os.path.join(a.dir, "order_line.csv")) as f:
        for ln in f:
            p = ln.split(",", 9)
            di = wd(int(p[2]), int(p[1]))
            k = di * 3000 + int(p[0]) - 1
            ol_n[k] += 1
            d_ol[di] += 1
            if p[6] == "":
                ol_null[k] += 1
            else:
                c_amt[di * 3000 + o_cust[k] - 1] += cents(p[8])
    for i in range(ND):
        if d_sum_cnt[i] != d_ol[i]:
            fail(4, f"d{i}")
    for k in range(NO_):
        if o_cnt[k] != ol_n[k]:
            fail(6, f"order {k}")
            break
    for k in range(NO_):
        if o_carrier_null[k] != (1 if ol_null[k] == ol_n[k] and ol_n[k] > 0 else 0) or (0 < ol_null[k] < ol_n[k]):
            fail(7, f"order {k}")
            break
    for k in range(NC):
        if c_bal[k] != c_amt[k] - h_c[k]:
            fail(10, f"c{k}")
            break
    for k in range(NC):
        if c_bal[k] + c_ytd[k] != c_amt[k]:
            fail(12, f"c{k}")
            break
    for c in range(1, 13):
        res["conditions"][str(c)] = "FAIL " + ",".join(bad[c][:3]) if c in bad else "ok"
        say(f"condition {c}: {res['conditions'][str(c)]}")
    res["files_ok"] = all(res["files"].values())
    res["pass"] = not bad
    C.jdump(res, a.out)
    C.final(not bad, f"tpcc {W} warehouses: conditions 1 to 12 {'all hold' if not bad else 'FAILED ' + str(sorted(bad, key=str))}, files equal the manifest: {res['files_ok']}")


if __name__ == "__main__":
    main()
