"""Shared harness for the six agent-memory tasks (not counted in any task's lines).

Holds: the deterministic data, a python model of what every task must leave in the
database, a counting wrapper for library calls, a line counter for task functions, and
the state comparison used after every task. Each <library>_tasks.py defines schema
setup, the six task functions and a dump() that reads the whole state back.
"""

import inspect
import json
import os
import shutil
import sys
import time

import numpy as np

WORK = "$BUILD_SCRATCH/audit-20261124-tasks"
OUT_JSONL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.jsonl")

ENTITIES = {"alice": "person", "bob": "person", "carol": "person", "acme": "org", "paris": "place"}


def build_data():
    """20 memories in insertion order. The LAST one is the measured T1 call: an existing
    owner (alice), one existing mention (bob) and one new mention (dora)."""
    rng = np.random.default_rng(7)
    imp = [0.9, 0.2, 0.7, 0.4, 0.6, 0.1, 0.8, 0.5]
    out = []

    def add(key, owner, text, ts, importance, mentions):
        out.append(dict(key=key, text=text, ts=ts, importance=float(importance),
                        emb=rng.standard_normal(8).astype(np.float32),
                        owner=(owner, ENTITIES[owner]),
                        mentions=[(n, ENTITIES.get(n, "person")) for n in mentions]))

    men = {"a0": ["bob"], "a1": ["acme"], "a2": ["bob", "paris"]}
    for i in range(8):
        add(f"a{i}", "alice", f"alice note {i}", 1000 + 10 * i, imp[i], men.get(f"a{i}", []))
    men = {"b1": ["alice"], "b2": ["acme"]}
    for i in range(4):
        add(f"b{i}", "bob", f"bob note {i}", 2000 + 10 * i, rng.random(), men.get(f"b{i}", []))
    men = {"c0": ["alice"]}
    for i in range(3):
        add(f"c{i}", "carol", f"carol note {i}", 3000 + 10 * i, rng.random(), men.get(f"c{i}", []))
    # duplicates: the earliest ts of each text must survive (d2 and e2)
    add("d1", "carol", "same text", 500, rng.random(), ["alice"])
    add("d2", "carol", "same text", 300, rng.random(), [])
    add("d3", "carol", "same text", 700, rng.random(), ["alice"])
    add("e1", "bob", "other same", 900, rng.random(), ["alice"])
    add("e2", "bob", "other same", 800, rng.random(), [])
    add("a8", "alice", "alice note 8", 1080, 0.65, ["bob", "dora"])  # measured T1 call
    return out


class Model:
    """What the database must contain, maintained by plain python."""

    def __init__(self):
        self.ent = {}
        self.mem = {}

    def t1(self, m):
        for n, k in [m["owner"], *m["mentions"]]:
            self.ent.setdefault(n, k)
        self.mem[m["key"]] = dict(text=m["text"], ts=m["ts"], importance=m["importance"],
                                  emb=m["emb"], owner=m["owner"][0],
                                  mentions={n for n, _ in m["mentions"]})

    def t2(self, m):
        if m["key"] in self.mem:
            self.mem[m["key"]]["text"] = m["text"]
            self.mem[m["key"]]["ts"] = m["ts"]
        else:
            self.t1(m)

    def latest(self, name, n=5):
        rows = [(v["ts"], v["text"]) for v in self.mem.values() if v["owner"] == name]
        return [{"text": t, "ts": ts} for ts, t in sorted(rows, reverse=True)[:n]]

    def knn(self, q, k=3, min_imp=0.5):
        keys = [key for key, v in self.mem.items() if v["importance"] >= min_imp]
        E = np.stack([self.mem[key]["emb"] for key in keys]).astype(np.float64)
        s = E @ q.astype(np.float64) / (np.linalg.norm(E, axis=1) * np.linalg.norm(q.astype(np.float64)))
        return [keys[i] for i in np.argsort(-s)[:k]]

    def t5(self, name):
        gone = [k for k, v in self.mem.items() if v["owner"] == name]
        for k in gone:
            del self.mem[k]
        for v in self.mem.values():
            v["mentions"].discard(name)
        del self.ent[name]

    def t6(self):
        first = {}
        for k, v in sorted(self.mem.items(), key=lambda kv: (kv[1]["ts"], kv[0])):
            first.setdefault(v["text"], k)
        keep = set(first.values())
        for k in [k for k in self.mem if k not in keep]:
            del self.mem[k]


def check_state(model, entities, mems, label):
    """entities: {name: kind}; mems: {key: dict(text, ts, importance, emb, owner, mentions)}.
    Asserts equality with the model, including no orphan link (every owner and every
    mention names a stored entity)."""
    assert entities == model.ent, (label, "entities", entities, model.ent)
    assert set(mems) == set(model.mem), (label, "keys", sorted(set(mems) ^ set(model.mem)))
    for k, v in model.mem.items():
        g = mems[k]
        assert g["text"] == v["text"] and g["ts"] == v["ts"], (label, k, g, v)
        assert abs(g["importance"] - v["importance"]) < 1e-12, (label, k)
        assert np.array_equal(np.asarray(g["emb"], dtype=np.float32), v["emb"]), (label, k, "emb")
        assert g["owner"] == v["owner"], (label, k, g["owner"], v["owner"])
        assert set(g["mentions"]) == v["mentions"], (label, k, g["mentions"], v["mentions"])
        assert g["owner"] in entities and set(g["mentions"]) <= set(entities), (label, k, "orphan")


class Counted:
    """Thin counting wrapper: methods in `calls` count as library calls, methods in `tx`
    count as transaction/commit calls. Everything else passes through uncounted."""

    def __init__(self, obj, calls, tx):
        object.__setattr__(self, "_o", obj)
        object.__setattr__(self, "_calls", set(calls))
        object.__setattr__(self, "_tx", set(tx))
        object.__setattr__(self, "n_calls", 0)
        object.__setattr__(self, "n_tx", 0)
        object.__setattr__(self, "log", [])

    def reset(self):
        object.__setattr__(self, "n_calls", 0)
        object.__setattr__(self, "n_tx", 0)
        object.__setattr__(self, "log", [])

    def __getattr__(self, name):
        attr = getattr(self._o, name)
        if callable(attr) and name in self._calls:
            def f(*a, **kw):
                object.__setattr__(self, "n_calls", self.n_calls + 1)
                self.log.append(name)
                return attr(*a, **kw)
            return f
        if callable(attr) and name in self._tx:
            def g(*a, **kw):
                object.__setattr__(self, "n_tx", self.n_tx + 1)
                self.log.append(name)
                return attr(*a, **kw)
            return g
        return attr

    def __enter__(self):  # `with con:` counts as one tx call
        object.__setattr__(self, "n_tx", self.n_tx + 1)
        self.log.append("__enter__")
        return self._o.__enter__()

    def __exit__(self, *a):
        return self._o.__exit__(*a)


def loc(fn):
    """Non-blank, non-comment lines of the function body (def line and docstring excluded)."""
    lines = (getattr(fn, "_src", None) or inspect.getsource(fn)).splitlines()[1:]
    body, in_doc = 0, False
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith('"""') and not in_doc and fn.__doc__ and s.count('"""') < 2:
            in_doc = True
            continue
        if in_doc:
            in_doc = '"""' not in s
            continue
        body += 1
    return body


def measure(db, fn, *args):
    db.reset()
    t0 = time.perf_counter()
    res = fn(db, *args)
    return res, dict(loc=loc(fn), calls=db.n_calls, tx=db.n_tx, log=list(db.log),
                     ms=round((time.perf_counter() - t0) * 1000, 2))


def emit(lib, task, info, ok):
    row = dict(lib=lib, task=task, ok=ok, **info)
    print("RESULT " + json.dumps(row), flush=True)
    with open(OUT_JSONL, "a") as f:
        f.write(json.dumps(row) + "\n")


def fresh_dir(name):
    d = os.path.join(WORK, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    return d


def run_all(lib, db, t1, t2, t3, t4, t5, t6, dump, tag=""):
    """Populate through T1, then run each task once, measure it, and assert the state."""
    lib = lib + tag
    data = build_data()
    model = Model()
    for m in data[:-1]:
        t1(db, m)
        model.t1(m)
    check_state(model, *dump(db), "populate")

    m = data[-1]
    _, info = measure(db, t1, m)
    model.t1(m)
    check_state(model, *dump(db), "T1")
    emit(lib, "T1", info, True)

    rng = np.random.default_rng(5)
    upd = dict(key="b1", text="bob note 1 (edited)", ts=2999, importance=0.01,
               emb=rng.standard_normal(8).astype(np.float32), owner=("bob", "person"), mentions=[])
    ins = dict(key="u1", text="fresh upsert", ts=2500, importance=0.95,
               emb=rng.standard_normal(8).astype(np.float32), owner=("bob", "person"), mentions=[])
    for name, mm in (("T2-update", upd), ("T2-insert", ins)):
        _, info = measure(db, t2, mm)
        model.t2(mm)
        check_state(model, *dump(db), name)
        emit(lib, name, info, True)

    got, info = measure(db, t3, "alice")
    want = model.latest("alice")
    assert got == want and len(got) == 5 and all(type(r) is dict for r in got), ("T3", got, want)
    emit(lib, "T3", info, True)

    q = np.random.default_rng(99).standard_normal(8).astype(np.float32)
    got, info = measure(db, t4, q)
    want = model.knn(q)
    assert list(got) == want, ("T4", got, want)
    assert model.knn(q, min_imp=0.0) != want, "filter does not change the answer: pick another query"
    emit(lib, "T4", info, True)

    _, info = measure(db, t5, "alice")
    model.t5("alice")
    check_state(model, *dump(db), "T5")
    emit(lib, "T5", info, True)

    _, info = measure(db, t6)
    model.t6()
    check_state(model, *dump(db), "T6")
    assert set(model.mem) >= {"d2", "e2"} and not ({"d1", "d3", "e1"} & set(model.mem))
    emit(lib, "T6", info, True)
    print("ALL OK", lib)
