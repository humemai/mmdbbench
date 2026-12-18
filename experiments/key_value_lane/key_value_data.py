"""Data of the key-value lane: the YCSB 0.17.0 CoreWorkload rules (keys, request distributions, operation mixes, the data-integrity value template) written
in Python, the seeded request trace every engine replays, the oracle over it, and the data-integrity checker (stdlib only).

Why a trace: YCSB 0.17.0 has no seed property (its generators use `ThreadLocalRandom`), so two runs of YCSB do not repeat. The design (3.9) therefore records
the request stream once and has every engine replay that one file. The generators below follow the 0.17.0 sources (`CoreWorkload`, `ZipfianGenerator`,
`ScrambledZipfianGenerator`, `SkewedLatestGenerator`, `Utils.fnvhash64`, `AcknowledgedCounterGenerator`) line by line where the random draws allow it. The draws
themselves come from Python's `random.Random` seeded from (seed, workload), so a trace is not byte-equal to a YCSB run; its SHA-256 is recorded and the file
is the artifact (design 3.0: a seed alone can give a different result in another library version).

Values. Version 0 of a field is exactly the template of YCSB's `dataintegrity=true` (`buildDeterministicValue`): `<key>:<field>` then `:<String.hashCode>` repeated
up to the field length. YCSB writes that same text on an update, so a lost update cannot be seen. An update here writes version n instead: the same template
over the prefix `<key>:<field>:s<seed>v<n>`, n being the position of the operation in the trace plus one. A value is therefore a function of the seed, the key,
the field and the version, and the checker can tell which write it comes from.
"""

import array
import bisect
import copy
import functools
import gzip
import hashlib
import json
import math
import os
import random
import sys

SEED = 20261203
GENERATOR = "key_value_lane/1 (YCSB 0.17.0 CoreWorkload semantics)"
TABLE = "usertable"
FIELD_COUNT = 10
FIELD_LENGTH = 100
FIELDS = [f"field{i}" for i in range(FIELD_COUNT)]
KEY_COLUMN = "ycsb_key"
WARM_SHARE = 0.10
STATE_SAMPLE = (
    20000  # loaded records that the end-of-run state check verifies in full (all of them in the small test profiles)
)

# Sizes. `small` is the registered size of the design (3.9); `smoke` is the smoke and the tests, and its rows are never data of a study.
PROFILES = {
    "small": {"recordcount": 1_000_000, "operationcount": 1_000_000},
    "smoke": {"recordcount": 1000, "operationcount": 400},
    "micro": {"recordcount": 100, "operationcount": 40},
}

READ, UPDATE, INSERT, SCAN, RMW = 0, 1, 2, 3, 4
OP_NAMES = {READ: "read", UPDATE: "update", INSERT: "insert", SCAN: "scan", RMW: "rmw"}
OP_ORDER = [
    "read",
    "update",
    "insert",
    "scan",
    "rmw",
]  # the order of `CoreWorkload.createOperationGenerator`, which the chooser walks

# The workload files of 0.17.0 (workloads/workloada ... workloadf) as the design table of 3.9 states them. Stock `workloade` sets `maxscanlength=100`.
WORKLOADS = {
    "A": {"read": 0.5, "update": 0.5, "distribution": "zipfian"},
    "B": {"read": 0.95, "update": 0.05, "distribution": "zipfian"},
    "C": {"read": 1.0, "distribution": "zipfian"},
    "D": {"read": 0.95, "insert": 0.05, "distribution": "latest"},
    "E": {"scan": 0.95, "insert": 0.05, "distribution": "zipfian", "maxscanlength": 100},
    "F": {"read": 0.5, "rmw": 0.5, "distribution": "zipfian"},
}
RUN_ORDER = ["A", "B", "C", "F", "D", "E"]  # the order of the YCSB wiki (design 3.9, to verify before the run)
MIN_SCAN_LENGTH = 1


def warm_of(n):
    return max(1, int(n * WARM_SHARE))


def total_ops(profile):
    n = PROFILES[profile]["operationcount"]
    return n + warm_of(n)


# ---------------------------------------------------------------- Java semantics

_M64 = (1 << 64) - 1
FNV_OFFSET_BASIS_64 = 0xCBF29CE484222325
FNV_PRIME_64 = 1099511628211


def _signed64(x):
    x &= _M64
    return x - (1 << 64) if x >> 63 else x


def fnvhash64(val):
    """`Utils.fnvhash64`: FNV-1a over the 8 low bytes of `val`, then `Math.abs` of the signed 64 bit result (Long.MIN_VALUE stays negative)."""
    h = FNV_OFFSET_BASIS_64
    for octet in (val & _M64).to_bytes(8, "little"):
        h = ((h ^ octet) * FNV_PRIME_64) & _M64
    s = _signed64(h)
    return s if s == -(1 << 63) else abs(s)


def java_mod(a, n):
    """Java `%` : the sign follows the dividend."""
    return a % n if a >= 0 else -((-a) % n)


def key_name(keynum, hashed=True, zeropadding=1):
    """`CoreWorkload.buildKeyName` with `insertorder=hashed` (the default) and `zeropadding=1`."""
    v = str(fnvhash64(keynum) if hashed else keynum)
    return "user" + "0" * (zeropadding - len(v)) + v


def java_hash32(s):
    """`String.hashCode` of an ASCII string as a signed 32 bit int."""
    h = 0
    for c in s.encode("ascii"):
        h = (h * 31 + c) & 0xFFFFFFFF
    return h - (1 << 32) if h >> 31 else h


_POW31 = [pow(31, i, 1 << 32) for i in range(64)]


def template(prefix, size=FIELD_LENGTH):
    """`CoreWorkload.buildDeterministicValue` after its prefix `key:field`: append ':' and the hash of the whole text so far (the ':' included) until `size`
    characters, then cut. The running hash is carried from one step to the next, so the cost is the length of what is appended, not of the text."""
    parts, length, h = [prefix], len(prefix), java_hash32(prefix)
    while length < size:
        h = (h * 31 + 58) & 0xFFFFFFFF  # append ':'
        digits = str(h - (1 << 32) if h >> 31 else h)  # `sb.append(int)` of the signed hash
        parts.append(":" + digits)
        length += 1 + len(digits)
        h = (h * _POW31[len(digits)] + java_hash32(digits)) & 0xFFFFFFFF
    return "".join(parts)[:size]


@functools.lru_cache(maxsize=1 << 18)
def value(key, field, version=0, seed=SEED):
    """Field `field` of record `key` at `version`: 0 is the load value (YCSB's template exactly), n > 0 is the update at trace position n - 1."""
    if version == 0:
        return template(f"{key}:{field}")
    return template(f"{key}:{field}:s{seed}v{version}")


def record_values(key):
    """The ten load values of a record in field order."""
    return [template(f"{key}:{f}") for f in FIELDS]


def iter_records(recordcount):
    """(keynum, key, values) for the load, in key number order as YCSB's load phase does (the hashed names make the insertion order unordered)."""
    for n in range(recordcount):
        k = key_name(n)
        yield n, k, record_values(k)


# ---------------------------------------------------------------- generators (0.17.0)


class Zipfian:
    """`ZipfianGenerator(min, max, 0.99[, zetan])`: the next number in [base, base + itemcount) by the rejection-free inversion of Gray et al. `next_long`
    takes the current item count and extends zeta term by term when it has grown, as the Java class does (eta keeps the item count of the constructor)."""

    THETA = 0.99

    def __init__(self, items, rng, base=0, zetan=None):
        self.rng, self.items, self.base, self.theta = rng, items, base, self.THETA
        self.zeta2theta = self.zeta(0, 2, 0.0)
        self.alpha = 1.0 / (1.0 - self.theta)
        self.zetan = zetan if zetan is not None else self.zeta(0, items, 0.0)
        self.countforzeta = items
        self.eta = (1 - math.pow(2.0 / items, 1 - self.theta)) / (1 - self.zeta2theta / self.zetan)

    def zeta(self, st, n, initialsum):
        s, th = initialsum, self.theta
        for i in range(st, n):
            s += 1 / math.pow(i + 1, th)
        return s

    def next_long(self, itemcount=None):
        itemcount = self.items if itemcount is None else itemcount
        if itemcount > self.countforzeta:
            self.zetan = self.zeta(self.countforzeta, itemcount, self.zetan)
            self.countforzeta = itemcount
            self.eta = (1 - math.pow(2.0 / self.items, 1 - self.theta)) / (1 - self.zeta2theta / self.zetan)
        u = self.rng.random()
        uz = u * self.zetan
        if uz < 1.0:
            return self.base
        if uz < 1.0 + math.pow(0.5, self.theta):
            return self.base + 1
        return self.base + int(itemcount * math.pow(self.eta * u - self.eta + 1, self.alpha))


class ScrambledZipfian:
    """`ScrambledZipfianGenerator(min, max)`: a Zipfian over 10,000,000,000 items (zeta precomputed, as in the source) spread over [min, max] by FNV hashing."""

    ZETAN = 26.46902820178302
    ITEM_COUNT = 10_000_000_000

    def __init__(self, lo, hi, rng):
        self.lo, self.itemcount = lo, hi - lo + 1
        self.gen = Zipfian(
            self.ITEM_COUNT + 1, rng, 0, self.ZETAN
        )  # ZipfianGenerator(0, ITEM_COUNT, ...) holds ITEM_COUNT + 1 items

    def next_value(self):
        return self.lo + java_mod(fnvhash64(self.gen.next_long()), self.itemcount)


class SkewedLatest:
    """`SkewedLatestGenerator(basis)`: the last acknowledged key number minus a Zipfian offset over the keys so far."""

    def __init__(self, last_value, rng):
        self.zipf = Zipfian(last_value, rng)

    def next_value(self, last_value):
        return last_value - self.zipf.next_long(last_value)


class Uniform:
    """`UniformLongGenerator(lb, ub)`."""

    def __init__(self, lb, ub, rng):
        self.lb, self.interval, self.rng = lb, ub - lb + 1, rng

    def next_value(self):
        return self.lb + int(self.interval * self.rng.random())


def mix_of(workload):
    return [(k, WORKLOADS[workload][k]) for k in OP_ORDER if WORKLOADS[workload].get(k, 0) > 0]


def choose_op(mix, total, rng):
    """`DiscreteGenerator.nextString`."""
    r = rng.random()
    for name, w in mix:
        p = w / total
        if r < p:
            return name
        r -= p
    return mix[-1][0]


# ---------------------------------------------------------------- the trace


class Trace:
    """Parallel arrays: the operation, the key number (the start key of a scan), the argument (field index of an update or read-modify-write, length of a
    scan), and the version an update or read-modify-write writes (its position + 1; 0 for the others)."""

    def __init__(self, header, ops=None, keys=None, args=None, vers=None):
        self.header = header
        self.ops = ops if ops is not None else array.array("b")
        self.keys = keys if keys is not None else array.array("q")
        self.args = args if args is not None else array.array("i")
        self.vers = vers if vers is not None else array.array("q")

    def __len__(self):
        return len(self.ops)

    def op(self, i):
        return self.ops[i], self.keys[i], self.args[i], self.vers[i]

    def append(self, op, keynum, arg=0, ver=0):
        self.ops.append(op)
        self.keys.append(keynum)
        self.args.append(arg)
        self.vers.append(ver)


def generate_trace(workload, recordcount, operations, seed=SEED, warm=None):
    """The request stream of one workload: `warm` + `operations` operations, drawn by the 0.17.0 rules from `random.Random(f"{seed}/{workload}")`."""
    spec = WORKLOADS[workload]
    warm = warm_of(operations) if warm is None else warm
    total = operations + warm
    rng = random.Random(f"{seed}/{workload}")
    mix = mix_of(workload)
    wsum = sum(w for _, w in mix)
    insert_p = spec.get("insert", 0.0)
    dist = spec["distribution"]
    maxscan = spec.get("maxscanlength", 1000)
    if dist == "zipfian":
        expectednew = int(total * insert_p * 2.0)  # CoreWorkload: 2 is the fudge factor
        chooser = ScrambledZipfian(
            0, recordcount + expectednew, rng
        )  # insertstart + insertcount + expectednewkeys, as in 0.17.0

        def pick(last):
            return chooser.next_value()
    elif dist == "latest":
        chooser = SkewedLatest(recordcount - 1, rng)

        def pick(last):
            return chooser.next_value(last)
    elif dist == "uniform":
        chooser = Uniform(0, recordcount - 1, rng)

        def pick(last):
            return chooser.next_value()
    else:
        raise ValueError(f"unknown request distribution {dist!r}")
    fields, scanlen = Uniform(0, FIELD_COUNT - 1, rng), Uniform(MIN_SCAN_LENGTH, maxscan, rng)
    hdr = {
        "format": "kvtrace/1",
        "generator": GENERATOR,
        "workload": workload,
        "seed": seed,
        "recordcount": recordcount,
        "operationcount": operations,
        "warm": warm,
        "length": total,
        "distribution": dist,
        "mix": {k: w for k, w in mix},
        "maxscanlength": maxscan if "scan" in spec else None,
        "fieldcount": FIELD_COUNT,
        "fieldlength": FIELD_LENGTH,
        "insertorder": "hashed",
    }
    t = Trace(hdr)
    last, nxt = (
        recordcount - 1,
        recordcount,
    )  # the last acknowledged key number; the next insert key (inserts are acknowledged at once in one thread)
    for i in range(total):
        name = choose_op(mix, wsum, rng)
        if name == "insert":
            t.append(INSERT, nxt)
            last, nxt = nxt, nxt + 1
            continue
        k = pick(last)
        while k > last:
            k = pick(last)
        if name == "read":
            t.append(READ, k)
        elif name == "update":
            t.append(UPDATE, k, fields.next_value(), i + 1)
        elif name == "rmw":
            t.append(RMW, k, fields.next_value(), i + 1)
        else:
            t.append(SCAN, k, scanlen.next_value())
    return t


def write_trace(path, trace):
    """One header line of JSON, then the four arrays as little-endian binary, gzip with mtime 0: the same trace is the same bytes."""
    if sys.byteorder != "little":
        raise RuntimeError("the trace format is little-endian; this host is not")
    head = json.dumps(trace.header, sort_keys=True).encode() + b"\n"
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as g:
        g.write(head)
        for a in (trace.ops, trace.keys, trace.args, trace.vers):
            g.write(a.tobytes())


def read_trace(path):
    with gzip.open(path, "rb") as g:
        hdr = json.loads(g.readline())
        n = hdr["length"]
        arrays = []
        for code in ("b", "q", "i", "q"):
            a = array.array(code)
            a.frombytes(g.read(n * a.itemsize))
            if len(a) != n:
                raise ValueError(f"{path}: the trace holds {len(a)} entries of {n}")
            arrays.append(a)
    return Trace(hdr, *arrays)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def trace_path(root, workload):
    return os.path.join(root, "traces", f"{workload}.kvt.gz")


def write_inputs(root, profile, seed=SEED, workloads=RUN_ORDER, log=print):
    """Generate the traces of `profile` into a data root and write `inputs.json` (bytes and SHA-256 of every file, and the parameters they were drawn with)."""
    p = PROFILES[profile]
    os.makedirs(os.path.join(root, "traces"), exist_ok=True)
    files = {}
    for w in workloads:
        path = trace_path(root, w)
        write_trace(path, generate_trace(w, p["recordcount"], p["operationcount"], seed))
        files[os.path.relpath(path, root)] = {"bytes": os.path.getsize(path), "sha256": sha256_file(path)}
        log(f"trace {w}: {files[os.path.relpath(path, root)]['bytes']} bytes")
    man = {
        "dataset": "ycsb-0.17.0-core",
        "generator": GENERATOR,
        "profile": profile,
        "seed": seed,
        "recordcount": p["recordcount"],
        "operationcount": p["operationcount"],
        "warm": warm_of(p["operationcount"]),
        "fieldcount": FIELD_COUNT,
        "fieldlength": FIELD_LENGTH,
        "workloads": list(workloads),
        "files": files,
    }
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


# ---------------------------------------------------------------- the oracle


def insert_positions(trace):
    """{key number: trace position of its insert}: an operation on such a key has to wait until that insert is acknowledged."""
    return {trace.keys[i]: i for i in range(len(trace)) if trace.ops[i] == INSERT}


def write_log(trace, done=None):
    """{(key number, field index): [versions written, in trace order]} over updates and read-modify-writes. `done`: a byte per position, 1 for an operation
    that was acknowledged (None: all of them, as when a run is not stopped by its time limit)."""
    out = {}
    for i in range(len(trace)):
        if done is not None and not done[i]:
            continue
        if trace.ops[i] in (UPDATE, RMW):
            out.setdefault((trace.keys[i], trace.args[i]), []).append(trace.vers[i])
    return out


def expected_count(trace):
    return trace.header["recordcount"] + sum(1 for o in trace.ops if o == INSERT)


def op_counts(trace, start=0, stop=None):
    c = {}
    for o in trace.ops[start:stop]:
        c[OP_NAMES[o]] = c.get(OP_NAMES[o], 0) + 1
    return c


# ---------------------------------------------------------------- the data-integrity checker


def parse_version(key, field, v, seed=SEED):
    """The version a returned value claims to be: 0 for the load template, n for the update `n`, None when it carries neither prefix."""
    pre = f"{key}:{field}:s{seed}v"
    if v.startswith(pre):
        digits = v[len(pre) :].split(":", 1)[0]
        return int(digits) if digits.isdigit() else None
    if v.startswith(f"{key}:{field}:"):
        return 0
    return None


def check_field(key, field, v, seed=SEED, allowed=None):
    """(ok, version, reason): `v` equals the template of the version it claims, and that version is in `allowed` when given (a set that holds 0 and the
    versions the trace wrote to this field). YCSB's `verifyRow` does the first part; the second is what the versioned updates add."""
    if not isinstance(v, str):
        return False, None, f"{field}: {type(v).__name__}, not text"
    ver = parse_version(key, field, v, seed)
    if ver is None:
        return False, None, f"{field}: no key and field prefix"
    if v != value(key, field, ver, seed):
        return False, ver, f"{field}: differs from the template of version {ver}"
    if allowed is not None and ver not in allowed:
        return False, ver, f"{field}: version {ver} was never written to this field"
    return True, ver, ""


def check_record(key, fields, seed=SEED, allowed=None, last=None):
    """The integrity check of one record. `fields` is {field name: text}; every one of the ten must be present and right. `allowed(field)` returns the
    accepted versions of a field (or None for any); `last(field)` returns the one version a single client must find (or None). Returns (ok, reason)."""
    if not fields:
        return False, "no fields returned (YCSB: null data where some was expected)"
    missing = [f for f in FIELDS if f not in fields]
    if missing:
        return False, f"missing fields {missing[:3]}"
    for f in FIELDS:
        ok, ver, why = check_field(key, f, fields[f], seed, allowed(f) if allowed else None)
        if not ok:
            return False, why
        want = last(f) if last else None
        if want is not None and ver != want:
            return False, f"{f}: version {ver}, the last write of the trace is {want}"
    return True, ""


def table_digest(rows):
    """An order-independent digest of (key, ten values) rows: the sum of the first 16 bytes of SHA-256 of each row, as 32 hex digits. Two loads of one
    state have one digest whatever the insertion order or the thread count (design 3.0: a row hash per table)."""
    total, n = 0, 0
    for key, vals in rows:
        total = (total + int.from_bytes(hashlib.sha256("\x1f".join((key, *vals)).encode()).digest()[:16], "big")) % (
            1 << 128
        )
        n += 1
    return {"rows": n, "digest": f"{total:032x}"}


def expected_load_digest(recordcount):
    return table_digest((k, v) for _, k, v in iter_records(recordcount))


class Oracle:
    """What the table must hold after a trace has run. `names` are the key names of the loaded and the inserted keys, in key number order."""

    def __init__(self, trace, seed=SEED):
        self.trace, self.seed = trace, seed
        rc = trace.header["recordcount"]
        self.recordcount = rc
        self.names = [key_name(n) for n in range(rc)]
        for i in range(len(trace)):
            if trace.ops[i] == INSERT:
                self.names.append(key_name(trace.keys[i]))
        self.full_index = {k: n for n, k in enumerate(self.names)}
        self._apply(None)
        self.sample = set(random.Random(f"{seed}/state").sample(range(rc), min(STATE_SAMPLE, rc)))
        self.sorted_initial = sorted(self.names[:rc])

    def _apply(self, done):
        """The writes and the record count of the operations in `done` (None: the whole trace)."""
        self.log = write_log(self.trace, done)
        if done is None:
            self.index = self.full_index
        else:  # a key of an insert that was not acknowledged is no key of the run: a row that holds it fails the lookup
            rc, j = self.recordcount, 0
            self.index = {k: n for k, n in self.full_index.items() if n < rc}
            for i in range(len(self.trace)):
                if self.trace.ops[i] == INSERT:
                    if done[i]:
                        self.index[self.names[rc + j]] = rc + j
                    j += 1
        self.written = {}
        for kn, f in self.log:
            self.written.setdefault(kn, []).append(f)
        self.expected = len(self.names) - sum(
            1 for i in range(len(self.trace)) if done is not None and not done[i] and self.trace.ops[i] == INSERT
        )

    def restricted(self, done):
        """The oracle of a run that stopped before the end of its trace: the same keys, but only the acknowledged operations (`done`, a byte per position)
        count as writes and inserts. The state check then expects the loaded records plus the acknowledged inserts."""
        o = copy.copy(self)
        o._apply(done)
        return o

    def allowed(self, keynum, f):
        return {0, *self.log.get((keynum, f), ())}

    def final_allowed(self, keynum, f):
        """After the run: a field that the trace wrote holds one of the versions written to it (the load value cannot be left once a write was acknowledged)."""
        v = self.log.get((keynum, f))
        return set(v) if v else {0}

    def last(self, keynum, f):
        v = self.log.get((keynum, f))
        return v[-1] if v else 0

    def check_state(self, rows, single_client):
        """`rows`: (key, {field: text}) of the whole table. Returns (ok, note). The count is the loaded plus the inserted. Every inserted record, every record
        of a seeded sample of the loaded ones (`STATE_SAMPLE`, all of them when there are fewer) and every field that the trace wrote is checked against its
        template; a field that the trace wrote must hold a version written to it (exactly the last one for a single client; with several clients the order of
        two writes to one field is not fixed by the trace, so a lost write is seen only when it is the only one to that field). The load itself is checked in
        full once, at `load` and `integrity`, so a run does not repeat that cost for the records it never touched."""
        n, bad = 0, []
        rc = self.recordcount
        for key, fields in rows:
            n += 1
            kn = self.index.get(key)
            if kn is None:
                bad.append(f"{key}: not a key of the trace")
            elif kn >= rc or kn in self.sample:
                ok, why = check_record(
                    key,
                    fields,
                    self.seed,
                    lambda f, kn=kn: self.final_allowed(kn, FIELDS.index(f)),
                    (lambda f, kn=kn: self.last(kn, FIELDS.index(f))) if single_client else None,
                )
                if not ok:
                    bad.append(f"{key}: {why}")
            elif kn in self.written:
                for fi in self.written[kn]:
                    f = FIELDS[fi]
                    ok, ver, why = check_field(key, f, fields.get(f), self.seed, self.final_allowed(kn, fi))
                    if not ok or (single_client and ver != self.last(kn, fi)):
                        bad.append(
                            f"{key}: {why or f'{f}: version {ver}, the last write of the trace is {self.last(kn, fi)}'}"
                        )
                        break
            if len(bad) >= 5:
                break
        want = self.expected
        if not bad and n != want:
            bad.append(f"{n} records, expected {want}")
        return not bad, "; ".join(bad[:3])

    def scan_expected(self, live_sorted, start, length):
        i = bisect.bisect_left(live_sorted, start)
        return live_sorted[i : i + length]
