"""Data generators and memory readers COPIED from repros/bindings-post1-glue-ab-laptop-20261109/glue_ab.py (that file runs main() on import and is
pinned by SHA256SUMS, so it cannot be imported or edited). Same bytes of code, so every arm loads the rows of the glue study."""
import os

DIM_E2, DIM_L3D = 64, 96
LI_NUM = ("l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_tax")
LI_STR = ("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
LI_SQL = {"l_orderkey": "LONG", "l_partkey": "LONG", "l_quantity": "DOUBLE", "l_extendedprice": "DOUBLE", "l_discount": "DOUBLE", "l_tax": "DOUBLE",
          "l_returnflag": "STRING", "l_linestatus": "STRING", "l_shipdate": "STRING", "l_shipmode": "STRING"}
PERSON_COLS = ("id", "name", "age", "city")
UNITS = ("li_par", "li_date", "li_seq", "li_num", "li_impar", "vtx_cv", "vtx_df", "rowops", "read")


def li_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    rf, ls = ("A", "N", "R"), ("O", "F")
    sm = ("AIR", "FOB", "MAIL", "RAIL", "REG AIR", "SHIP", "TRUCK")
    y = (1992 + (r * 13) % 7).tolist()
    m = (1 + (r * 7) % 12).tolist()
    d = (1 + (r * 3) % 28).tolist()
    return {
        "l_orderkey": r // 4 + 1,
        "l_partkey": (r * 7919) % 200_000 + 1,
        "l_quantity": (1 + r % 50).astype(np.float64),
        "l_extendedprice": ((r * 31) % 100_000) / 100.0 + 900.0,
        "l_discount": (r % 11) / 100.0,
        "l_tax": (r % 9) / 100.0,
        "l_returnflag": np.array([rf[k] for k in (r % 3).tolist()], dtype=object),
        "l_linestatus": np.array([ls[k] for k in (r % 2).tolist()], dtype=object),
        "l_shipdate": np.array([f"{a}-{b:02d}-{c:02d}" for a, b, c in zip(y, m, d)], dtype=object),
        "l_shipmode": np.array([sm[k] for k in (r % 7).tolist()], dtype=object),
    }


def person_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"id": r, "name": [f"person_{k}" for k in r.tolist()], "age": 18 + (r * 37) % 73, "city": [f"city_{k}" for k in ((r * 11) % 50).tolist()]}


def vec_matrix(np, start, n, dim, mul):
    r = np.arange(start, start + n, dtype=np.int64)
    j = np.arange(dim, dtype=np.int64)
    return (((r[:, None] * mul + j[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)


def product_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"pid": r, "views": r % 7}


def article_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"vid": r}


def narrow_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    cats = ("alpha", "beta", "gamma", "delta", "eps", "zeta", "eta")
    return {"id": r, "grp": (r % 100).astype(np.int64), "val": (r % 1000) / 10.0, "cat": np.array([cats[k] for k in (r % 7).tolist()], dtype=object)}


def proc_mem():
    d = {}
    try:
        with open("/proc/self/status") as f:
            for line in f:
                k = line.split(":", 1)[0]
                if k in ("RssAnon", "RssFile", "VmHWM", "VmRSS"):
                    d[k] = int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return d


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def cgroup_reader():
    base = None
    try:
        with open("/proc/self/cgroup") as f:
            for line in f:
                if line.startswith("0::"):
                    base = "/sys/fs/cgroup" + line[3:].strip()
        if base is None or not os.path.exists(base + "/memory.current"):
            return None, None

        def read():
            out = {"current": int(open(base + "/memory.current").read())}
            for line in open(base + "/memory.stat"):
                k, v = line.split()
                if k in ("anon", "file", "kernel", "shmem"):
                    out[k] = int(v)
            return out

        read()
        return read, base
    except (OSError, ValueError):
        return None, None
