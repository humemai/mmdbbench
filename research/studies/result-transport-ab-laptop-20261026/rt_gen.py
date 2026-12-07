"""REMOVE WHEN: the result-transport-ab-laptop study (README.md in this folder) is finished and its verdict is folded into the which-package table. rt_gen.py: the data generator shared by tmpl_build.py (writes the template databases) and rt_ab.py (checks a stored record).
Widths: narrow = id, grp, val, cat (4 scalar columns); wide = 50 columns (id + 16 INTEGER i0..i15 + 16 DOUBLE d0..d15 + 17 STRING s0..s16); vec128 / vec768 = the 4 narrow columns + vec ARRAY_OF_FLOATS of 128 / 768 float32.
Everything is a pure function of the row number (and, for vectors, of numpy's default_rng seeded 7000 + slice number, slice = 50,000 rows), so a template and a check never disagree."""
import numpy as np
SLICE = 50_000
WIDTHS = ("narrow", "wide", "vec128", "vec768")
DIM = {"narrow": 0, "wide": 0, "vec128": 128, "vec768": 768}
NI, ND, NS = 16, 16, 17
def columns(width):
    if width == "wide":
        return [("id", "INTEGER")] + [(f"i{k}", "INTEGER") for k in range(NI)] + [(f"d{k}", "DOUBLE") for k in range(ND)] + [(f"s{k}", "STRING") for k in range(NS)]
    c = [("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING")]
    if DIM[width]: c.append(("vec", "ARRAY_OF_FLOATS"))
    return c
def vec_slice(width, s, m):  # float32 array (m, DIM) of slice number s
    return np.random.default_rng(7000 + s).standard_normal((m, DIM[width]), dtype=np.float32)
def slice_cols(width, lo, hi):  # lo is a multiple of SLICE; dict column -> list of Python values for rows lo..hi-1
    ids = np.arange(lo, hi, dtype=np.int64); out = {"id": ids.tolist()}
    if width == "wide":
        for k in range(NI): out[f"i{k}"] = ((ids * (k + 3)) % 100003).tolist()
        for k in range(ND): out[f"d{k}"] = (((ids * (k + 11)) % 10007) / 7.0).tolist()
        for k in range(NS): out[f"s{k}"] = [f"s{k}-{v}" for v in ((ids * (k + 5)) % 1009).tolist()]
    else:
        out["grp"] = (ids % 1000).tolist(); out["val"] = (((ids * 37) % 10007) / 7.0).tolist(); out["cat"] = [f"c{v}" for v in (ids % 20).tolist()]
        if DIM[width]: out["vec"] = vec_slice(width, lo // SLICE, hi - lo).tolist()
    return out
def rows(width, lo, hi):
    c = slice_cols(width, lo, hi); names = list(c)
    return [dict(zip(names, r)) for r in zip(*c.values())]
def expected_row(width, i, nrows):  # the stored row i as a dict (vec: float32 numpy array)
    s = i // SLICE; lo = s * SLICE; hi = min(nrows, lo + SLICE); r = {"id": i}
    if width == "wide":
        for k in range(NI): r[f"i{k}"] = (i * (k + 3)) % 100003
        for k in range(ND): r[f"d{k}"] = ((i * (k + 11)) % 10007) / 7.0
        for k in range(NS): r[f"s{k}"] = f"s{k}-{(i * (k + 5)) % 1009}"
    else:
        r["grp"] = i % 1000; r["val"] = ((i * 37) % 10007) / 7.0; r["cat"] = f"c{i % 20}"
        if DIM[width]: r["vec"] = vec_slice(width, s, hi - lo)[i - lo]
    return r
