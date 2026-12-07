"""Short table from native.out and jvm.out: python -I summary.py <native.out> <jvm.out>. Exit 1 if a cell line is missing."""

import json
import sys

EXPECTED_PER_BUCKET = (5, 15, 16, 17, 40)
EXPECTED_DIMS = (8, 32)


def load(path, modes):
    cells, backend = {}, None
    try:
        with open(path) as f:
            for line in f:
                parts = line.rstrip("\n").split(" ", 2)
                if len(parts) == 3 and parts[0] == "PROBE":
                    if parts[1] == "backend":
                        backend = json.loads(parts[2])
                    else:
                        cells[parts[1]] = json.loads(parts[2])
    except FileNotFoundError:
        pass
    missing = [
        f"b{p}_d{d}_{m}" for m in modes for d in EXPECTED_DIMS for p in EXPECTED_PER_BUCKET
        if f"b{p}_d{d}_{m}" not in cells
    ]
    return backend, cells, missing


def fmt(res, key):
    if not isinstance(res, dict):
        return "-"
    if "exc" in res:
        return "EXC"
    return str(res.get(key, "-"))


def table(title, backend, cells):
    print(f"== {title} (backend {backend})")
    print("cell              buckets          build  approx r1/r5   exact r1/r5    approx==exact scores  pq_avail(per bucket)")
    for cid in sorted(cells, key=lambda c: (c.split("_")[2], int(c.split("_")[1][1:]), int(c.split("_")[0][1:]))):
        c = cells[cid]
        if "fatal" in c or "crash" in c or "timeout_s" in c:
            print(f"{cid:17} {json.dumps(c)[:120]}")
            continue
        build = "ok" if c.get("build") == "ok" else "EXC"
        a, x = c.get("approx"), c.get("exact")
        same = c.get("approx_vs_exact_score_maxdiff")
        same = "-" if same is None else f"maxdiff={same:.2g} ids_same={c.get('approx_vs_exact_same_ids')}"
        pq = [r.get("isPQSearchAvailable") for r in c.get("lsm_indexes", []) if isinstance(r, dict)]
        print(
            f"{cid:17} {str(c.get('buckets')):16} {build:5}  "
            f"{fmt(a, 'recall1')}/{fmt(a, 'recall5')}".ljust(56)
            + f"{fmt(x, 'recall1')}/{fmt(x, 'recall5')}".ljust(15)
            + f"{same:36} {pq}"
        )


def main(native_path, jvm_path):
    nb, native, nmiss = load(native_path, ("guard",))
    jb, jvm, jmiss = load(jvm_path, ("guard", "bypass"))
    table("native", nb, native)
    table("jvm", jb, jvm)
    for name, miss in (("native", nmiss), ("jvm", jmiss)):
        if miss:
            print(f"MISSING {name}: {' '.join(miss)}")
    return 1 if nmiss or jmiss else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
