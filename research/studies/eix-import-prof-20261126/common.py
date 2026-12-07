"""Shared pieces of the export and import studies: the data generator, per-record digests, the schema reader, and process counters.

No arcadedb import here. The generator is a pure function of (seed, key), so the expected content of every record is known without the
engine. A digest keeps one 64-bit hash per (type, property, key) in an array indexed by the key, so a difference is counted per record at
any size.
"""
import array
import datetime as dt
import hashlib
import json
import os
import random
import struct
from decimal import Decimal

VPROPS = [("p_id", "LONG"), ("p_str", "STRING"), ("p_long", "LONG"), ("p_bool", "BOOLEAN"), ("p_float", "FLOAT"), ("p_double", "DOUBLE"),
          ("p_dec", "DECIMAL"), ("p_date", "DATE"), ("p_dtms", "DATETIME"), ("p_dtus", "DATETIME_MICROS"), ("p_list", "LIST"), ("p_map", "MAP")]
VEC = ("p_vec", "ARRAY_OF_FLOATS")
EPROPS = [("e_k", "LONG"), ("e_w", "DOUBLE")]
DIM = 768
DEGREE = 5
SHAPES = ("doc", "graph", "vec")
SPECIAL_F32 = [float("nan"), float("inf"), float("-inf"), -0.0, 3.4028234663852886e38, 1.401298464324817e-45]
SPECIAL_F64 = [float("nan"), float("inf"), float("-inf"), -0.0, 1.7976931348623157e308, 5e-324]
AWKWARD = ["", " ", 'quote " and back\\slash', "line1\nline2\ttab", "é 日本語 \U0001f642", "nul\u0000inside", "{\"json\": [1, 2]}"]
EPOCH = dt.datetime(1970, 1, 1)


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def main_type(shape):
    return "Doc" if shape == "doc" else "Item"


def vprops(shape):
    return VPROPS + ([VEC] if shape == "vec" else [])


def records_of(shape, n):
    """Records of a cell: documents, or vertices plus their edges."""
    return n if shape == "doc" else n * (1 + DEGREE)


def types_of(shape, n):
    """{type: (key slots, [property names])}: the key of a Doc or Item is p_id, the key of a Link is e_k."""
    out = {main_type(shape): (n, [p for p, _ in vprops(shape)])}
    if shape != "doc":
        out["Link"] = (n * DEGREE, ["e_out", "e_in"] + [p for p, _ in EPROPS])
    return out


def vrow(seed, i, vec):
    """Vertex (or document) i: special values (NaN, infinities, -0.0, DECIMAL scales, a NUL, nested list and map) sit in fixed slots."""
    r = random.Random(seed * 1000003 + i)
    s_null, s_len, s_tail = r.random(), r.randrange(0, 24), "".join(r.choice("abcdefghij") for _ in range(24))
    k, sc = r.randrange(1, 25), r.randrange(0, 13)
    unscaled = r.randrange(-(10 ** k), 10 ** k)
    row = {"p_id": i}
    row["p_str"] = None if s_null < 0.1 else (AWKWARD[(i // 50) % len(AWKWARD)] if i % 50 == 7 else "name-%d-%s" % (i, s_tail[:s_len]))
    row["p_long"] = -(2 ** 63) if i % 997 == 5 else (2 ** 63 - 1 if i % 997 == 6 else r.randrange(-(2 ** 40), 2 ** 40))
    row["p_bool"] = r.choice([True, False, None])
    fv, dv = f32((r.random() - 0.5) * 1e6), (r.random() - 0.5) * 1e9
    row["p_float"] = f32(SPECIAL_F32[(i // 41) % 6]) if i % 41 == 3 else fv
    row["p_double"] = SPECIAL_F64[(i // 43) % 6] if i % 43 == 5 else dv
    if i % 53 == 11:
        row["p_dec"] = Decimal("12345678901234567890123456789012345678E-%d" % r.randrange(0, 38))
    elif i % 59 == 13:
        row["p_dec"] = Decimal("1.50")
    else:
        row["p_dec"] = Decimal("%dE-%d" % (unscaled, sc))
    row["p_date"] = (EPOCH + dt.timedelta(days=r.randrange(-20000, 30000))).date()
    row["p_dtms"] = EPOCH + dt.timedelta(milliseconds=r.randrange(-10 ** 12, 4 * 10 ** 12))
    row["p_dtus"] = EPOCH + dt.timedelta(microseconds=r.randrange(-10 ** 15, 4 * 10 ** 15))
    row["p_list"] = [i, "x%d" % (i % 10), r.random(), [1, 2, i % 3], True]
    row["p_map"] = {"a": i, "b": "v%d" % (i % 7), "c": r.random(), "d": {"e": [1, 2.5, "z"]}}
    if vec:
        row["p_vec"] = array.array("f", [r.random() * 2 - 1 for _ in range(DIM)]).tolist()
    return row


def erows(i, n):
    """The edges of vertex i: (source id, destination id, properties)."""
    for j in range(DEGREE):
        yield i, (i * 7919 + (j + 1) * 104729 + 13) % n, {"e_k": i * DEGREE + j, "e_w": float((i * 31 + j) % 1000) / 8.0}


def canon(v):
    if v is None:
        return "N"
    if isinstance(v, bool):
        return "b1" if v else "b0"
    if isinstance(v, int):
        return "i%d" % v
    if isinstance(v, float):
        return "fnan" if v != v else "f" + v.hex()
    if isinstance(v, Decimal):
        s, d, e = v.as_tuple()
        return "D%d:%s:%s" % (s, "".join(map(str, d)), e)
    if isinstance(v, dt.datetime):
        if v.tzinfo is not None:
            v = v.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return "t" + v.isoformat()
    if isinstance(v, dt.date):
        return "d" + v.isoformat()
    if isinstance(v, str):
        return "s" + json.dumps(v)
    if isinstance(v, (bytes, bytearray)):
        return "x" + bytes(v).hex()
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(str(k)) + ":" + canon(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(canon(x) for x in v) + "]"
    if hasattr(v, "tolist"):
        return canon(v.tolist())
    return "?" + type(v).__name__ + ":" + str(v)


def payload(prop, v):
    if prop == "p_vec" and v is not None:
        return b"v" + array.array("f", v).tobytes()
    return canon(v).encode("utf-8", "surrogatepass")


class Digest:
    """One 64-bit hash per (type, property, key). A slot of 0 means the record was not seen. Also counts records, keys out of range or
    seen twice, and properties that the schema does not declare."""

    def __init__(self, shape, n):
        self.types = types_of(shape, n)
        self.counts = {t: 0 for t in self.types}
        self.bad_keys = 0
        self.extra = {}
        self.cols = {(t, p): array.array("Q", bytes(8 * slots)) for t, (slots, props) in self.types.items() for p in props}

    def add(self, typ, key, d):
        slots, props = self.types[typ]
        self.counts[typ] += 1
        key = int(key) if hasattr(key, "__int__") and not isinstance(key, float) else None
        if key is None or not 0 <= key < slots or self.cols[(typ, props[0])][key]:
            self.bad_keys += 1
            return
        for p in props:
            h = hashlib.blake2b(("%s\x1f%s\x1f%d\x1f" % (typ, p, key)).encode() + payload(p, d.get(p)), digest_size=8).digest()
            self.cols[(typ, p)][key] = int.from_bytes(h, "little") or 1
        for p in d:
            if p not in props and not p.startswith("@"):
                self.extra[typ + "." + p] = self.extra.get(typ + "." + p, 0) + 1

    def save(self, folder, **meta):
        os.makedirs(folder, exist_ok=True)
        for (t, p), col in self.cols.items():
            with open(os.path.join(folder, "%s.%s.u64" % (t, p)), "wb") as f:
                col.tofile(f)
        meta.update(counts=self.counts, bad_keys=self.bad_keys, extra=self.extra)
        with open(os.path.join(folder, "meta.json"), "w") as f:
            json.dump(meta, f)


def compare(a_dir, b_dir):
    """Differences of two saved digests: {"props": {type.prop: records that differ}, "counts": {type: [a, b]}} (only what differs)."""
    import numpy as np
    a, b = (json.load(open(os.path.join(d, "meta.json"))) for d in (a_dir, b_dir))
    props = {}
    names = sorted({f for d in (a_dir, b_dir) for f in os.listdir(d) if f.endswith(".u64")})
    for name in names:
        pa, pb = os.path.join(a_dir, name), os.path.join(b_dir, name)
        if not (os.path.exists(pa) and os.path.exists(pb)) or os.path.getsize(pa) != os.path.getsize(pb):
            props[name[:-4]] = -1
            continue
        k = int(np.count_nonzero(np.fromfile(pa, dtype=np.uint64) != np.fromfile(pb, dtype=np.uint64)))
        if k:
            props[name[:-4]] = k
    counts = {t: [a["counts"].get(t), b["counts"].get(t)] for t in sorted(set(a["counts"]) | set(b["counts"])) if a["counts"].get(t) != b["counts"].get(t)}
    return {"props": props, "counts": counts, "bad_keys": [a["bad_keys"], b["bad_keys"]], "extra": [a["extra"], b["extra"]]}


def same(diff):
    return not diff["props"] and not diff["counts"] and diff["bad_keys"] == [0, 0] and diff["extra"] == [{}, {}]


def declared_schema(shape):
    """What make_schema declares: {type: [kind, [[property, TYPE]], [[index properties, unique, index type]]]}."""
    m = main_type(shape)
    out = {m: ["document" if shape == "doc" else "vertex", sorted([n, t] for n, t in vprops(shape)), [[["p_id"], True, "LSM_TREE"]]]}
    if shape != "doc":
        out["Link"] = ["edge", sorted([n, t] for n, t in EPROPS), []]
    return json.loads(json.dumps(out))


SCHEMA_Q = ("SELECT name AS tname, properties.name AS pnames, properties.type AS ptypes, indexes.type AS itypes, "
            "indexes.`unique` AS iuniq, indexes.properties AS iprops FROM schema:types")


def read_schema(db):
    """The schema as flat lists projected by the engine (no nested element reaches Python, which differs between the two wheels)."""
    kinds = {str(d.get("name")): str(d.get("type")) for d in (r.to_dict() for r in db.query("sql", "SELECT FROM schema:types"))}
    out = {}
    for r in db.query("sql", SCHEMA_Q):
        d = r.to_dict()
        name = str(d.get("tname"))
        pn, pt = list(d.get("pnames") or []), list(d.get("ptypes") or [])
        it, iu, ip = (list(d.get(k) or []) for k in ("itypes", "iuniq", "iprops"))
        if len(pn) != len(pt) or not len(it) == len(iu) == len(ip):
            raise RuntimeError("schema lists of unequal length for %s" % name)
        idx = {json.dumps([[str(x) for x in ip[i]], bool(iu[i]), str(it[i])]) for i in range(len(it))}
        out[name] = [kinds.get(name), sorted([str(a), str(b)] for a, b in zip(pn, pt)), sorted((json.loads(x) for x in idx), key=json.dumps)]
    return out


def proc_status_mib(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0
    return -1.0


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def usage():
    """CPU seconds (user and system, all threads) and the bytes read and written by this process."""
    t = os.times()
    io = {}
    try:
        for line in open("/proc/self/io"):
            k, v = line.split(":")
            io[k] = int(v)
    except OSError:
        pass
    return t.user + t.system, io.get("read_bytes", 0), io.get("write_bytes", 0)


def du(path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            total += os.path.getsize(os.path.join(root, name))
    return total
