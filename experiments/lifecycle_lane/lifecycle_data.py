"""The data, the seeded churn schedule and the model of the lifecycle lane (design 3.11, with 3.0 and 3.6).

`kind: standin`. The real Caselaw vectors of the shared manifest (design 3.6) are not downloaded by this harness. `StandinSource` is a seeded synthetic set of the
same shape: a case id, the real attribute names (`court_full_name`, `court_jurisdiction`, `court_type`, `date_filed`) and a small-dimension vector. Every row,
every manifest and every file the lane writes carries `kind: standin` for as long as the source is this class. A row is a function of (seed, id, version), so the
engine, the model and the checks all derive the same bytes without a file.

The schedule is the churn of the ten growth steps as data: operation numbers 0 to M-1, each one transaction. The model replays it and knows the exact live set,
with the version of every row, after every operation number. Nothing here talks to an engine.
"""

import bisect
import datetime
import gzip
import hashlib
import json
import os
import random
import struct
import sys
from dataclasses import asdict, dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import table_core as core  # noqa: E402

KIND = "standin"
SOURCE = "caselaw-standin"
GENERATOR = "lifecycle_lane/1 splitmix64 standin"
SEED = core.SEED
M64 = (1 << 64) - 1
ATTRS = ("court_full_name", "court_jurisdiction", "court_type", "date_filed")
LEDGER_TOTAL = (
    1_000_000  # the two-row sum of INV4: every write transaction moves one unit from `a` to `b`, so a + b never changes
)
LEDGER_BASE = 500_000
FIRST_DAY = datetime.date(1800, 1, 1).toordinal()
LAST_DAY = datetime.date(2020, 12, 31).toordinal()

# Twelve synthetic courts with a skewed share (1/rank), three types, three jurisdictions. Names say `Standin`: nothing here is a real court.
COURTS = [
    (
        f"Standin Court {i + 1:02d}",
        "federal" if i < 4 else ("state" if i < 10 else "territorial"),
        ("supreme", "appellate", "trial")[i % 3],
    )
    for i in range(12)
]
_W = [1.0 / (i + 1) for i in range(len(COURTS))]
CUM = [sum(_W[: i + 1]) / sum(_W) for i in range(len(COURTS))]
COURT_TYPES = ("supreme", "appellate", "trial")


def mix64(x):
    x = (x + 0x9E3779B97F4A7C15) & M64
    z = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
    return z ^ (z >> 31)


def h3(seed, a, b, c):
    return mix64(mix64(mix64(seed & M64) ^ (a & M64)) ^ (b & M64) ^ ((c & M64) << 20))


def court_of(seed, cid, ver):
    return min(bisect.bisect_left(CUM, (h3(seed, cid, ver, 1) >> 11) * 2.0**-53), len(COURTS) - 1)


def date_of(seed, cid):
    """The date of a case never changes with its version: an update rewrites the court attributes and the vector, as the design says (attributes and vector)."""
    u = (h3(seed, cid, 0, 2) >> 11) * 2.0**-53
    return datetime.date.fromordinal(FIRST_DAY + int((LAST_DAY - FIRST_DAY) * (1.0 - u * u))).isoformat()


def vector_of(seed, cid, ver, dim):
    """`dim` float32 values in [-1, 1) (not normalised: a numpy twin, `vectors_np`, gives the same bytes)."""
    return struct.pack(f"<{dim}f", *[2.0 * ((h3(seed, cid, ver, 100 + k) >> 11) * 2.0**-53) - 1.0 for k in range(dim)])


def derive(seed, cid, ver, dim=0):
    """The row of case `cid` at version `ver`: (id, ver, court_full_name, court_jurisdiction, court_type, date_filed, vector bytes or None)."""
    name, jur, typ = COURTS[court_of(seed, cid, ver)]
    return (cid, ver, name, jur, typ, date_of(seed, cid), vector_of(seed, cid, ver, dim) if dim else None)


def check_row(seed, row, dim=0):
    """Names the parts of a stored row that differ from what its own version derives (a torn row mixes versions)."""
    want = derive(seed, row[0], row[1], dim)
    bad = []
    for n, a, b in zip(("id", "ver") + ATTRS + ("vector",), row, want):
        if n == "vector":
            if dim and (a is None or bytes(a) != b):
                bad.append(n)
        elif a != b:
            bad.append(n)
    return bad


def vectors_np(seed, ids, vers, dim):
    """Vectorised `vector_of` for arrays of ids and versions (float32, shape (n, dim)); equal to the scalar form bit for bit."""
    import numpy as np

    ids, vers = np.asarray(ids, dtype=np.uint64), np.asarray(vers, dtype=np.uint64)
    out = np.empty((len(ids), dim), dtype=np.float32)
    with np.errstate(over="ignore"):

        def m(x):
            x = x + np.uint64(0x9E3779B97F4A7C15)
            z = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            return z ^ (z >> np.uint64(31))

        base = m(m(np.full(len(ids), seed & M64, dtype=np.uint64)) ^ ids)
        for k in range(dim):
            z = m(base ^ vers ^ (np.uint64(100 + k) << np.uint64(20)))
            out[:, k] = (2.0 * ((z >> np.uint64(11)).astype(np.float64) * 2.0**-53) - 1.0).astype(np.float32)
    return out


def query_vectors(seed, count, dim):
    """The held-out queries: a stream of ids that no row has, version 0. Each query carries a `court_type` filter drawn by the same seed."""
    qs = [struct.unpack(f"<{dim}f", vector_of(seed, (1 << 40) + q, 0, dim)) for q in range(count)]
    return qs, [COURT_TYPES[h3(seed, (1 << 40) + q, 0, 3) % 3] for q in range(count)]


# ---------------------------------------------------------------- the source (the shared Caselaw manifest, design 3.6)


class StandinSource:
    """Rows of the shared manifest in manifest order. The real source is read from the files of design 3.6; it is not written here (PLACEHOLDER, PREREG 11)."""

    kind = KIND

    def __init__(self, n, dim, seed=SEED):
        self.n, self.dim, self.seed = n, dim, seed

    def manifest(self):
        return {
            "kind": KIND,
            "source": SOURCE,
            "generator": GENERATOR,
            "seed": self.seed,
            "rows": self.n,
            "dim": self.dim,
            "attributes": list(ATTRS),
            "courts": len(COURTS),
            "note": "synthetic stand-in of the shape of the Caselaw single-vector set; not the data of the vector lane",
        }

    def rows(self, lo, hi, with_vector=True):
        for i in range(lo, min(hi, self.n)):
            yield derive(self.seed, i, 0, self.dim if with_vector else 0)


# ---------------------------------------------------------------- parameters and the schedule


@dataclass(frozen=True)
class Params:
    n: int
    dim: int = 16
    seed: int = SEED
    batch: int = 100  # rows per insert transaction (part of the registration)
    steps: int = 10
    mix: tuple = (
        10,
        2,
        1,
    )  # insert percent of N, update percent of live rows, delete percent of live rows, per step (10 : 2 : 1, a designed mix, evidence designed)
    expire_share: int = 1  # percent of live rows an expiry removes
    expire_steps: tuple = (3, 6, 9)
    maintain_steps: tuple = (5, 10)
    checkpoint_steps: tuple = ()  # only the kill life has these (window 5 of the kill windows)
    restart_steps: tuple = (5, 10)
    timed_per_kind: int = (
        1000  # single-row operations timed per kind per step; the rest are applied untimed in the same order
    )
    queries: int = 100  # held-out vector queries
    point_gets: int = 200  # ids of the point get probe
    k: int = 10

    def as_dict(self):
        return {k: (list(v) if isinstance(v, tuple) else v) for k, v in asdict(self).items()}

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items()})


PROFILES = {  # n, batch and dim of the profiles. smoke and micro exist for tests and the smoke; small and large are the sizes of design 3.11 (1,000,000 and 3,000,000)
    "smoke": dict(n=1_000, batch=10, dim=8, timed_per_kind=20, queries=10, point_gets=20),
    "micro": dict(n=20_000, batch=100, dim=16, timed_per_kind=200, queries=20, point_gets=100),
    "small": dict(n=1_000_000, batch=100, dim=16),
    "large": dict(n=3_000_000, batch=100, dim=16),
}


def params_of(profile, **over):
    return Params(**{**PROFILES[profile], **over})


def kill_life(p, kill_steps=3):
    """The life that is killed: the first three growth steps, with the maintenance command and a checkpoint after every step so that all five windows exist."""
    steps = tuple(range(1, kill_steps + 1))
    return Params(
        **{
            **p.as_dict(),
            "steps": kill_steps,
            "maintain_steps": steps,
            "checkpoint_steps": steps,
            "restart_steps": (),
            "expire_steps": tuple(s for s in p.expire_steps if s <= kill_steps),
            "mix": tuple(p.mix),
        }
    )


KINDS_TIMED = ("insert", "update", "delete")
WRITE_KINDS = ("insert", "update", "delete", "expire")  # a write op is one transaction and moves one unit of the ledger
WINDOW_OF = {
    "insert": "batch insert",
    "update": "update",
    "delete": "delete batch",
    "maintain": "maintenance",
    "checkpoint": "index build or checkpoint",
}
WINDOWS = ("batch insert", "update", "delete batch", "maintenance", "index build or checkpoint")


class Schedule:
    def __init__(self, params, ops):
        self.params, self.ops = params, ops

    def __len__(self):
        return len(self.ops)

    def step_ops(self, s):
        return [o for o in self.ops if o["s"] == s]

    def write(self, path):
        """Deterministic bytes (gzip with a zero timestamp, sorted keys): the file is the artifact, its SHA-256 is recorded, a seed alone is not trusted."""
        with open(path, "wb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=6) as gz:
                gz.write(
                    (
                        json.dumps(
                            {"header": self.params.as_dict(), "kind": KIND, "ops": len(self.ops)}, sort_keys=True
                        )
                        + "\n"
                    ).encode()
                )
                for o in self.ops:
                    gz.write((json.dumps(o, sort_keys=True, separators=(",", ":")) + "\n").encode())

    @classmethod
    def read(cls, path):
        with gzip.open(path, "rt") as fh:
            head = json.loads(fh.readline())
            ops = [json.loads(x) for x in fh]
        assert head["ops"] == len(ops), "the schedule file is cut short"
        return cls(Params.from_dict(head["header"]), ops)


def generate(p):
    """The seeded schedule. Step s: insert the next `mix[0]` percent of N in manifest order in batches, update `mix[1]` percent of the live rows (a new version each),
    delete `mix[2]` percent of them by id, expire by `date_filed` cutoff at the expire steps, then maintain and checkpoint where registered. Ids of updates and deletes
    are drawn by `random.Random` from the sorted live ids, so the schedule does not depend on dict order."""
    rng = random.Random(f"{p.seed}/lifecycle_lane/schedule")
    live, ops, dates = {}, [], {}
    per_step = max(1, round(p.n * p.mix[0] / 100))

    def add(step, kind, **kw):
        ops.append({"n": len(ops), "s": step, "k": kind, "t": 0, **kw})
        return ops[-1]

    for s in range(1, p.steps + 1):
        first = len(ops)
        lo, hi = min(p.n, (s - 1) * per_step), min(p.n, s * per_step)
        for b in range(lo, hi, p.batch):
            add(s, "insert", lo=b, hi=min(b + p.batch, hi))
            live.update({i: 0 for i in range(b, min(b + p.batch, hi))})
        for kind, pct in (("update", p.mix[1]), ("delete", p.mix[2])):
            ids = rng.sample(sorted(live), min(len(live), round(len(live) * pct / 100)))
            for i in ids:
                if kind == "update":
                    live[i] += 1
                    add(s, "update", id=i, ver=live[i])
                else:
                    del live[i]
                    add(s, "delete", id=i)
        if s in p.expire_steps and live:
            for i in live:
                if i not in dates:
                    dates[i] = date_of(p.seed, i)
            ranked = sorted((dates[i], i) for i in live)
            cutoff = ranked[min(len(ranked) - 1, round(len(live) * p.expire_share / 100))][0]
            add(s, "expire", cutoff=cutoff)
            for i in [i for i in live if dates[i] < cutoff]:
                del live[i]
        if s in p.maintain_steps:
            add(s, "maintain")
        if s in p.checkpoint_steps:
            add(s, "checkpoint")
        for kind in KINDS_TIMED:  # the timed sample: `timed_per_kind` single operations per kind and step, drawn by seed; one-off operations are always timed
            idx = [o for o in ops[first:] if o["k"] == kind]
            for o in rng.sample(idx, min(len(idx), p.timed_per_kind)) if idx else []:
                o["t"] = 1
        for o in ops[first:]:
            if o["k"] in ("expire", "maintain", "checkpoint"):
                o["t"] = 1
    return Schedule(p, ops)


# ---------------------------------------------------------------- the model


def entry(i, v):
    return mix64((i << 24) ^ v ^ 0x5DEECE66D)


class Model:
    """The exact live set and version of every live row after every operation number. `after(k)` is the state after the first k operations (k = 0 is empty); the
    operation with number j produces `after(j + 1)`. One forward pass at construction records an order-independent digest and the count of write transactions
    after every k, so a state read back from an engine is matched to a prefix by its digest and then compared exactly. `after` moves one cursor, so the state
    it returns is shared and must be read, not edited."""

    def __init__(self, sched):
        self.sched, self.p, self.ops = sched, sched.params, sched.ops
        self.live, self.k, self.dig = {}, 0, 0
        self.digest_after, self.writes_after, self.hi_after = [0], [0], [0]
        self.removed = {}
        self.by_digest = {0: [0]}
        for j in range(len(self.ops)):
            self._step()
            self.digest_after.append(self.dig)
            self.by_digest.setdefault(self.dig, []).append(j + 1)
        self._reset()

    def _reset(self):
        self.live, self.k, self.dig = {}, 0, 0

    def _step(self):
        o = self.ops[self.k]
        kind = o["k"]
        w = self.writes_after[-1] + (kind in WRITE_KINDS) if len(self.writes_after) == self.k + 1 else None
        hi = self.hi_after[-1] if len(self.hi_after) == self.k + 1 else None
        if kind == "insert":
            for i in range(o["lo"], o["hi"]):
                self.live[i] = 0
                self.dig = (self.dig + entry(i, 0)) & M64
            hi = max(hi, o["hi"]) if hi is not None else None
        elif kind == "update":
            i = o["id"]
            self.dig = (self.dig - entry(i, self.live[i]) + entry(i, o["ver"])) & M64
            self.live[i] = o["ver"]
        elif kind == "delete":
            i = o["id"]
            self.dig = (self.dig - entry(i, self.live.pop(i))) & M64
        elif kind == "expire":
            gone = self.removed.get(o["n"])
            if gone is None:
                gone = tuple(sorted(i for i in self.live if date_of(self.p.seed, i) < o["cutoff"]))
                self.removed[o["n"]] = gone
            for i in gone:
                self.dig = (self.dig - entry(i, self.live.pop(i))) & M64
        self.k += 1
        if w is not None:
            self.writes_after.append(w)
            self.hi_after.append(hi)

    def after(self, k):
        if k < self.k:
            self._reset()
        while self.k < k:
            self._step()
        return self.live

    def effect(self, j):
        """What operation j does, as {id: new version, or None for a removal}."""
        o = self.ops[j]
        kind = o["k"]
        if kind == "insert":
            return {i: 0 for i in range(o["lo"], o["hi"])}
        if kind == "update":
            return {o["id"]: o["ver"]}
        if kind == "delete":
            return {o["id"]: None}
        if kind == "expire":
            return {i: None for i in self.removed[o["n"]]}
        return {}

    def ledger_a(self, k):
        return LEDGER_BASE + self.writes_after[k]

    def inserted_hi(self, k):
        return self.hi_after[k]

    def digest_of(self, state):
        d = 0
        for i, v in state.items():
            d = (d + entry(i, v)) & M64
        return d

    def count_by_court(self, state, court_name):
        return sum(1 for i, v in state.items() if COURTS[court_of(self.p.seed, i, v)][0] == court_name)

    def probe_ids(self, step, state):
        """The point get ids of a step: a seeded draw from the live set at the end of that step, by the same function every step."""
        rng = random.Random(f"{self.p.seed}/lifecycle_lane/probe/{step}")
        ids = sorted(state)
        return rng.sample(ids, min(len(ids), self.p.point_gets))


def probe_courts(p):
    """The courts of the count probe: fixed for the whole lane (the five of the largest share)."""
    return [c[0] for c in COURTS[:5]]


def file_record(path, root):
    return {"bytes": os.path.getsize(path), "sha256": core.sha256_file(path)}


def write_inputs(root, profile, seed=SEED, log=print, **over):
    """The schedules of a profile into a data root with `inputs.json`: the growth life (ten steps) and the kill life (three steps), both with their bytes and SHA-256."""
    os.makedirs(root, exist_ok=True)
    p = params_of(profile, seed=seed, **over)
    files, scheds = {}, {"growth": p, "kill": kill_life(p)}
    for name, q in scheds.items():
        s = generate(q)
        path = os.path.join(root, f"schedule-{name}.jsonl.gz")
        s.write(path)
        files[os.path.relpath(path, root)] = {**file_record(path, root), "ops": len(s)}
        log(f"schedule {name}: {len(s)} operations, {files[os.path.relpath(path, root)]['bytes']} bytes")
    man = {
        "dataset": SOURCE,
        "kind": KIND,
        "generator": GENERATOR,
        "profile": profile,
        "seed": seed,
        "params": p.as_dict(),
        "source": StandinSource(p.n, p.dim, seed).manifest(),
        "files": files,
    }
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def read_schedule(root, name):
    return Schedule.read(os.path.join(root, f"schedule-{name}.jsonl.gz"))


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()
