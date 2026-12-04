"""The key-value lane harness (experiments/kvlane): the cells against the design page, the YCSB 0.17.0 key and value rules against the Java reference, the seeded
trace, the data-integrity checker, one real engine (the SQLite of the Python build) end to end on a tiny load, the shared passes reused from the table lanes, and
the registration against the code.

Offline and fast: no docker, no server, no JVM. DuckDB runs only where the package is installed (CI has none; `kv_cli.py smoke` covers it), and Redis is an
adapter that is skipped when no server answers.
"""
import argparse
import json
import math
import os
import re
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KV = os.path.join(HERE, "kvlane")
TL = os.path.join(HERE, "tablelanes")
for p_ in (KV, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import kv_cells as kc  # noqa: E402
import kv_cli  # noqa: E402
import kv_data as data  # noqa: E402
import kv_engines as ke  # noqa: E402
import tl_analyze as analyze  # noqa: E402
import tl_core as core  # noqa: E402
import tl_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(KV, "PREREG-kvlane.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The key-value lane's settings for one test, then the table lanes' again (the module state is shared with the other lane tests)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    kv_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    """A tiny data root, its params, and a loaded SQLite store."""
    base = str(tmp_path_factory.mktemp("kv"))
    root, work = os.path.join(base, "data"), os.path.join(base, "work")
    data.write_inputs(root, "tiny", log=lambda *_: None)
    a = argparse.Namespace(data_root=root, work=work, cpus="0", mem_gb=1, clients="1,3", backend="sqlite", mode="bulk", durability="relaxed")
    assert kv_cli.cmd_prepare(a) == 0
    assert kv_cli.cmd_load(a) == 0
    params = json.load(open(os.path.join(work, "params.json")))
    return a, root, work, params, os.path.join(work, "store", "sqlite")


def _run(study, tmp_path, cell, eng=None, forms=None):
    a, root, work, params, store = study
    letter, _ = kc.split_workload(cell["workload"])
    tr = params["traces"][letter]
    trace = data.read_trace(os.path.join(root, tr["file"]))
    trace.header["sha256"] = tr["sha256"]
    oracle = data.Oracle(trace, params["seed"])
    eng = eng or ke.KVSQLite(cpus="0", mem_gb=1, durability="strict" if cell["durability_class"] == "strict" else "relaxed")
    rows = []
    kc.execute(cell, eng, store, str(tmp_path / ("r" + cell["workload"] + cell["durability_class"])), forms or all_forms(), trace, oracle, "0",
               lambda row, hard: rows.append(row))
    assert len(rows) == 1
    return rows[0]


def all_forms():
    return {k: {"form": k, "outcome": "answered", "tried": []} for k in ke.KINDS}


class FaultySession(ke.SQLSession):
    """A SQLite session with one injected defect. It is a module-level class so that a client process (started with `spawn`, which does not carry a monkeypatch)
    can open it by name."""
    fault = None

    def read(self, key):
        if self.fault == "read_neighbour":
            return {f: data.value("user1", f) for f in data.FIELDS}
        if self.fault == "read_error":
            raise RuntimeError("the engine failed")
        return super().read(key)

    def update(self, key, fields):
        if self.fault != "update_dropped":
            super().update(key, fields)

    def insert(self, key, fields):
        if self.fault == "insert_error":
            raise RuntimeError("insert refused")
        if self.fault != "insert_dropped":
            super().insert(key, fields)

    def scan(self, start, n):
        res = super().scan(start, n)
        if self.fault == "scan_short" and n > 1:
            return res[:-1]
        if self.fault == "scan_damaged" and res:
            k, rec = res[0]
            res[0] = (k, dict(rec, field7=rec["field7"][:-1] + "~"))
        return res


def faulty_sqlite_session(path, ro, strict, fault):
    s = ke.sqlite_session(path, ro, strict)
    s.__class__ = FaultySession
    s.fault = fault
    return s


class FaultySQLite(ke.KVSQLite):
    """KVSQLite whose clients open a session with the defect `fault`."""

    def __init__(self, fault, **kw):
        super().__init__(**kw)
        self.fault = fault

    def client_spec(self):
        fn, kw = super().client_spec()
        return faulty_sqlite_session, dict(kw, fault=self.fault)


def faulty_run(study, tmp_path, workload, durability, fault):
    return _run(study, tmp_path, {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": workload, "durability_class": durability},
                eng=FaultySQLite(fault, cpus="0", mem_gb=1, durability="relaxed"))


# ---------------------------------------------------------------- the cells are the design page's

def _design_rows():
    sec = DESIGN.split("### 3.9 Key-value lane")[1].split("**Data.**")[0]
    return {m.group(1): (m.group(2).strip(), m.group(3).strip()) for m in re.finditer(r"^\| ([A-F]) \| ([^|]+) \| ([^|]+) \|$", sec, flags=re.M)}


def test_workloads_match_the_design_table():
    design = _design_rows()
    assert sorted(design) == list("ABCDEF")
    for w, spec in data.WORKLOADS.items():
        mine = {("read-modify-write" if k == "rmw" else k): spec[k] for k in data.OP_ORDER if spec.get(k)}
        text, dist = design[w]
        theirs = {m.group(1): float(m.group(2)) for m in re.finditer(r"(read-modify-write|read|update|insert|scan) ([0-9.]+)", text)}
        assert dist == spec["distribution"] and theirs == mine, (w, text, mine)
    assert data.WORKLOADS["E"]["maxscanlength"] == 100 and "scans of up to 100 records, uniform length" in design["E"][0]
    assert [c[0] for c in kc.CELLS] == list("ABCDEF") and set(data.RUN_ORDER) == set("ABCDEF")
    assert "in the order A, B, C, F, D, E" in DESIGN and data.RUN_ORDER == list("ABCFDE")


def test_data_defaults_match_the_design():
    assert data.FIELD_COUNT == 10 and data.FIELD_LENGTH == 100 and data.PROFILES["small"]["recordcount"] == 1_000_000
    assert data.PROFILES["small"]["operationcount"] == 1_000_000
    assert "10 fields of 100 bytes each" in DESIGN and "`user<hash>` with `insertorder=hashed`" in DESIGN and "release 0.17.0" in DESIGN


def test_cell_list_classes():
    cells = kc.cell_list(["sqlite"], "s", (1, 8, 32))
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 3 * (1 + 5 * 2)
    assert all(c["durability_class"] == "-" for c in cells if kc.split_workload(c["workload"])[0] == "C")
    assert all(c["durability_class"] in ("relaxed", "strict") for c in cells if kc.is_write(c))
    assert not kc.is_write({"workload": "C.c8"}) and kc.is_write({"workload": "A.c1"})
    assert kc.split_workload("E.c32") == ("E", 32) and kc.workload_name("F", 4) == "F.c4"
    assert [c["workload"] for c in kc.cell_list(["x"], "s", (2,), ("relaxed",))] == ["A.c2", "B.c2", "C.c2", "F.c2", "D.c2", "E.c2"]


# ---------------------------------------------------------------- keys and values follow YCSB 0.17.0 (output of the JDK on a Java transcription of the 0.17.0 `Utils.fnvhash64` and
# `CoreWorkload.buildDeterministicValue`; the released jar was not run)

def test_key_names_equal_the_java_transcription():
    java = {0: "user6284781860667377211", 1: "user8517097267634966620", 2: "user1820151046732198393", 999999: "user2744965632448235251",
            123456789: "user2350796791908741607", 7: "user5465015992139406178"}
    for n, want in java.items():
        assert data.key_name(n) == want
    assert data.key_name(5, hashed=False, zeropadding=8) == "user00000005"


def test_templates_equal_the_java_transcription():
    assert data.template("user5465015992139406178:field3") == \
        "user5465015992139406178:field3:348052559:95313350:-2110475937:440141507:-129808001:-1252383681:37474"
    assert data.template("user1:field0") == "user1:field0:-1268391216:957204686:-1707619825:1341038322:1763193291:176294093:-265525702:-116279813"
    assert data.value("user5465015992139406178", "field3", 17) == \
        "user5465015992139406178:field3:s20261203v17:1978528648:-24304054:-844181251:-1059965778:1907600792:-"
    assert data.value("user1", "field0") == data.template("user1:field0") and all(len(data.value("user1", f, v)) == 100 for f in data.FIELDS for v in (0, 5))


def test_scrambled_zipfian_zeta_constant():
    """26.46902820178302 is zeta(10^10, 0.99): the exact head plus the Euler-Maclaurin tail agree to better than 1e-9."""
    th, n, m = data.Zipfian.THETA, 200_000, 1e10
    head = sum(1 / math.pow(i, th) for i in range(1, n + 1))
    f = lambda x: x ** -th
    fp = lambda x: -th * x ** (-th - 1)
    tail = (m ** (1 - th) - n ** (1 - th)) / (1 - th) + (f(m) - f(n)) / 2 + (fp(m) - fp(n)) / 12
    assert abs(head + tail - data.ScrambledZipfian.ZETAN) < 1e-9


# ---------------------------------------------------------------- the trace

def test_trace_is_seeded_and_the_file_is_the_same_bytes(tmp_path):
    t1 = data.generate_trace("A", 2000, 3000)
    t2 = data.generate_trace("A", 2000, 3000)
    t3 = data.generate_trace("A", 2000, 3000, seed=1)
    assert list(t1.keys) == list(t2.keys) and list(t1.keys) != list(t3.keys)
    p1, p2 = str(tmp_path / "a.gz"), str(tmp_path / "b.gz")
    data.write_trace(p1, t1)
    data.write_trace(p2, t2)
    assert data.sha256_file(p1) == data.sha256_file(p2)
    back = data.read_trace(p1)
    assert back.header == t1.header and list(back.ops) == list(t1.ops) and list(back.keys) == list(t1.keys) and list(back.args) == list(t1.args)
    assert list(back.vers) == list(t1.vers) and len(back) == 3000 + data.warm_of(3000)


@pytest.mark.parametrize("w", list("ABCDEF"))
def test_trace_mix_follows_the_workload(w):
    t = data.generate_trace(w, 5000, 20000)
    n = len(t)
    counts = data.op_counts(t)
    for k, share in data.WORKLOADS[w].items():
        if k in data.OP_ORDER:
            assert abs(counts.get(k, 0) / n - share) < 0.02, (w, k, counts)
    assert set(counts) == {k for k in data.OP_ORDER if data.WORKLOADS[w].get(k)}
    last = 4999
    for i in range(n):
        op, k, arg, ver = t.op(i)
        if op == data.INSERT:
            assert k == last + 1 and ver == 0
            last = k
        else:
            assert 0 <= k <= last                       # no operation names a key that is not inserted yet
        if op in (data.UPDATE, data.RMW):
            assert ver == i + 1 and 0 <= arg < data.FIELD_COUNT
        if op == data.SCAN:
            assert 1 <= arg <= 100


def _top_share(keys, frac):
    from collections import Counter
    c = sorted(Counter(keys).values(), reverse=True)
    return sum(c[:max(1, int(len(c) * frac))]) / len(keys)


def test_distributions_zipfian_latest_uniform():
    rc = 10000
    z = data.generate_trace("C", rc, 30000)
    assert _top_share(z.keys, 0.01) > 0.15                       # a few keys take a large share (the scrambled generator spreads the tail of 10^10 ranks over the keys)
    assert len(set(z.keys)) < rc                                  # and many keys are never asked for
    spec = dict(data.WORKLOADS["C"], distribution="uniform")
    old = data.WORKLOADS["C"]
    try:
        data.WORKLOADS["C"] = spec
        u = data.generate_trace("C", rc, 30000)
    finally:
        data.WORKLOADS["C"] = old
    assert _top_share(u.keys, 0.01) < 0.05 and max(u.keys) < rc and len(set(u.keys)) > rc * 0.9
    d = data.generate_trace("D", rc, 30000)
    last, dist = rc - 1, []
    for i in range(len(d)):
        op, k, _, _ = d.op(i)
        if op == data.INSERT:
            last = k
        else:
            dist.append(last - k)
    dist.sort()
    assert dist[len(dist) // 2] < rc * 0.05 and dist[0] == 0     # reads of recent keys, the newest one included


def test_unknown_distribution_is_refused():
    old = data.WORKLOADS["C"]
    try:
        data.WORKLOADS["C"] = dict(old, distribution="hotspot")
        with pytest.raises(ValueError):
            data.generate_trace("C", 100, 10)
    finally:
        data.WORKLOADS["C"] = old


def test_manifest_verifies_and_detects_change(study, tmp_path):
    a, root, work, params, store = study
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert core.verify_inputs(root, man) == [] and kv_cli.cmd_check_data(a) == 0
    other = str(tmp_path / "other")
    data.write_inputs(other, "tiny", log=lambda *_: None)
    assert json.load(open(os.path.join(other, "inputs.json"))) == man       # the same seed gives the same files
    f = data.trace_path(other, "A")
    open(f, "ab").write(b"x")
    assert core.verify_inputs(other, man)
    assert kv_cli.cmd_check_data(argparse.Namespace(data_root=other, work=work)) == 1
    assert kv_cli.cmd_prepare(argparse.Namespace(data_root=other, work=str(tmp_path / "w"))) == 1


# ---------------------------------------------------------------- the data-integrity checker

def _rec(key="user9", version=0):
    return {f: data.value(key, f, version) for f in data.FIELDS}


def test_integrity_accepts_right_records_and_names_each_defect():
    k = "user9"
    assert data.check_record(k, _rec(k)) == (True, "")
    assert data.check_record(k, _rec(k, 7))[0]
    assert not data.check_record(k, {})[0] and "no fields" in data.check_record(k, {})[1]
    r = _rec(k)
    del r["field4"]
    assert "missing" in data.check_record(k, r)[1]
    r = _rec(k)
    r["field2"], r["field3"] = r["field3"], r["field2"]
    assert not data.check_record(k, r)[0]                                        # swapped fields
    r = _rec(k)
    r["field1"] = r["field1"][:-1] + ("0" if r["field1"][-1] != "0" else "1")
    assert "differs from the template" in data.check_record(k, r)[1]            # one character
    r = _rec(k)
    r["field1"] = r["field1"][:99]
    assert not data.check_record(k, r)[0]                                        # truncated
    assert not data.check_record("user8", _rec(k))[0]                            # the record of another key
    r = _rec(k)
    r["field0"] = None
    assert "not text" in data.check_record(k, r)[1]
    # versions: a write that the trace never made, and a stale value for a single client
    r = _rec(k)
    r["field5"] = data.value(k, "field5", 42)
    assert data.check_record(k, r, allowed=lambda f: {0, 42} if f == "field5" else {0})[0]
    assert "never written" in data.check_record(k, r, allowed=lambda f: {0})[1]
    assert "last write" in data.check_record(k, _rec(k), last=lambda f: 42 if f == "field5" else 0)[1]


def test_digest_is_order_independent_and_sees_one_changed_character():
    rows = [(k, v) for _, k, v in data.iter_records(50)]
    a = data.table_digest(rows)
    assert a == data.table_digest(list(reversed(rows))) == data.expected_load_digest(50) and a["rows"] == 50
    k, v = rows[3]
    rows[3] = (k, v[:2] + [v[2][:-1] + "x"] + v[3:])
    assert data.table_digest(rows)["digest"] != a["digest"]


def test_oracle_state_check(study):
    a, root, work, params, store = study
    trace = data.read_trace(os.path.join(root, params["traces"]["A"]["file"]))
    o = data.Oracle(trace)
    rows = {k: _rec(k) for k in o.names}
    for (kn, f), vers in o.log.items():                              # the last write of the trace to each field
        rows[o.names[kn]][data.FIELDS[f]] = data.value(o.names[kn], data.FIELDS[f], vers[-1])
    assert o.check_state(list(rows.items()), True) == (True, "")
    kn, f = next(iter(o.log))
    k0 = o.names[kn]
    stale = dict(rows, **{k0: dict(rows[k0], **{data.FIELDS[f]: data.value(k0, data.FIELDS[f], 0)})})
    assert not o.check_state(list(stale.items()), True)[0]          # a lost update is seen by a single client
    assert not o.check_state(list(stale.items()), False)[0]         # nor by several clients: the load value cannot be left once a write was acknowledged
    twice = [(kf, v) for kf, v in o.log.items() if len(v) >= 2]
    assert twice                                                    # workload A writes some fields more than once
    (kn2, f2), v2 = twice[0]
    k2 = o.names[kn2]
    older = dict(rows, **{k2: dict(rows[k2], **{data.FIELDS[f2]: data.value(k2, data.FIELDS[f2], v2[0])})})
    assert not o.check_state(list(older.items()), True)[0] and o.check_state(list(older.items()), False)[0]    # the order of two writes to one field is open
    short = list(rows.items())[:-1]
    assert not o.check_state(short, True)[0] and "records" in o.check_state(short, True)[1]


def test_state_check_without_the_sample_still_sees_touched_fields(study, monkeypatch):
    a, root, work, params, store = study
    monkeypatch.setattr(data, "STATE_SAMPLE", 3)
    o = data.Oracle(data.read_trace(os.path.join(root, params["traces"]["A"]["file"])))
    assert len(o.sample) == 3
    rows = {k: _rec(k) for k in o.names}
    for (kn, f), vers in o.log.items():
        rows[o.names[kn]][data.FIELDS[f]] = data.value(o.names[kn], data.FIELDS[f], vers[-1])
    assert o.check_state(list(rows.items()), True) == (True, "")
    kn, f = next((kf for kf in o.log if kf[0] not in o.sample and kf[0] < o.recordcount))
    k0 = o.names[kn]
    rows[k0][data.FIELDS[f]] = data.value(k0, data.FIELDS[f], 0)
    ok, note = o.check_state(list(rows.items()), True)
    assert not ok and k0 in note
    # a record that nothing touched and the sample does not cover is not looked at again by a run (the load was checked in full)
    untouched = next(k for kk, k in enumerate(o.names[:o.recordcount]) if kk not in o.sample and kk not in o.written)
    rows[k0][data.FIELDS[f]] = data.value(k0, data.FIELDS[f], o.log[(kn, f)][-1])
    rows[untouched]["field0"] = "x"
    assert o.check_state(list(rows.items()), True)[0]


# ---------------------------------------------------------------- an engine end to end (SQLite of the Python build)

def test_load_modes_give_one_state(study, tmp_path):
    a, root, work, params, store = study
    infos = {}
    for mode, dur in (("bulk", "relaxed"), ("transactional", "relaxed"), ("transactional", "strict")):
        e = ke.KVSQLite(cpus="0", mem_gb=1, durability=dur, ingest=mode)
        infos[(mode, dur)] = e.load(root, str(tmp_path / f"{mode}-{dur}"))
    digs = {i["digest"] for i in infos.values()}
    assert digs == {params["load_digest"]["digest"]} and {i["digest_rows"] for i in infos.values()} == {1000}
    assert infos[("bulk", "relaxed")]["load_durability"]["synchronous"] == "OFF" and "bulk" in infos[("bulk", "relaxed")]["load_durability"]["requested"]
    assert infos[("transactional", "strict")]["load_durability"]["synchronous"] == "FULL"
    assert infos[("transactional", "relaxed")]["load_durability"]["synchronous"] == "NORMAL"
    assert infos[("transactional", "strict")]["ingest_mode"] == "transactional"
    e = ke.KVSQLite(cpus="0", mem_gb=1)
    e.open(store, str(tmp_path / "chk"), False)
    assert e.digest() == params["load_digest"] and e.count() == 1000
    e.close()


@pytest.mark.parametrize("clients", [1, 3])
def test_sqlite_runs_every_workload(study, tmp_path, lanes, clients):
    rows = []
    for w in data.RUN_ORDER:
        for d in (("-",) if w == "C" else ("relaxed", "strict")):
            c = {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": kc.workload_name(w, clients), "durability_class": d}
            rows.append(_run(study, tmp_path, c))
    assert len(rows) == 11 and all(r["outcome"] == "answered" for r in rows), [(r["workload"], r["outcome"], r.get("error"), r.get("answer_note")) for r in rows if r["outcome"] != "answered"]
    assert all(r["harness"] == "kvlane/1" and r["clients"] == clients and r["metrics"] and set(r["metrics"]) == {"median_ms", "ops_per_s"} for r in rows)
    assert all(r["ops"] == 400 and r["warm_ops"] == data.warm_of(400) and r["verified_records"] > 0 for r in rows)
    assert all(r["trace_sha256"] and r["ingest_mode"] == "bulk" for r in rows)
    by = {(r["workload"], r["durability_class"]): r for r in rows}
    w = kc.workload_name
    assert set(by[(w("A", clients), "relaxed")]["per_op"]) == {"read", "update"} and set(by[(w("E", clients), "strict")]["per_op"]) == {"scan", "insert"}
    assert set(by[(w("F", clients), "relaxed")]["per_op"]) == {"read", "rmw"} and set(by[(w("C", clients), "-")]["per_op"]) == {"read"}


def test_durability_class_is_read_back_onto_the_row(study, tmp_path, lanes):
    for d, want in (("relaxed", "NORMAL"), ("strict", "FULL")):
        r = _run(study, tmp_path, {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.c1", "durability_class": d})
        assert r["durability_class"] == d and r["settings"]["synchronous"] == want and r["settings_ok"] is True and r["engine_class"] == "in-process"


def test_a_setting_that_differs_is_not_run(study, tmp_path, lanes, monkeypatch):
    monkeypatch.setattr(ke.KVSQLite, "expected_settings", lambda self: {"synchronous": "EXTRA"})
    r = _run(study, tmp_path, {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.c1", "durability_class": "strict"})
    assert r["outcome"] == "not run" and "settings read back differ" in r["error"]


def test_a_wrong_answer_is_wrong_not_answered(study, tmp_path, lanes):
    # a read that returns the record of the neighbouring key
    r = faulty_run(study, tmp_path, "C.c1", "-", "read_neighbour")
    assert r["outcome"] == "wrong" and "field0" in r["answer_note"]
    # an update that is acknowledged and not applied
    for clients in (1, 2):
        assert faulty_run(study, tmp_path, f"A.c{clients}", "relaxed", "update_dropped")["outcome"] == "wrong", clients
    # a scan that stops one record short
    assert faulty_run(study, tmp_path, "E.c1", "relaxed", "scan_short")["outcome"] == "wrong"
    # an insert that is dropped: the count is wrong at the state check
    assert faulty_run(study, tmp_path, "D.c1", "relaxed", "insert_dropped")["outcome"] == "wrong"


def test_a_scan_with_a_damaged_edge_record_is_wrong(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "E.c1", "relaxed", "scan_damaged")
    assert r["outcome"] == "wrong" and "field7" in r["answer_note"]


def test_an_engine_error_is_a_result(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "C.c3", "-", "read_error")
    assert r["outcome"] == "error" and "the engine failed" in r["error"]


def test_a_failed_client_does_not_hang_the_others(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "D.c3", "relaxed", "insert_error")
    assert r["outcome"] == "error" and "insert refused" in r["error"]


def test_the_registered_mode_is_processes_and_each_client_has_its_own_session(study, tmp_path, lanes, monkeypatch):
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    assert kc.CLIENT_MODES[0] == "processes" and kc.client_mode() == "processes"
    for c in (1, 3):
        r = _run(study, tmp_path, {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": f"A.c{c}", "durability_class": "relaxed"})
        assert r["outcome"] == "answered" and r["client_mode"] == "processes" and r["children_cpu_s"] > 0, c
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")
    r = _run(study, tmp_path, {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.c3", "durability_class": "relaxed"})
    assert r["outcome"] == "answered" and r["client_mode"] == "threads"
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "fibers")
    with pytest.raises(ValueError):
        kc.client_mode()


def test_clients_hold_disjoint_slices_that_cover_the_trace(study):
    _, root, _, params, _ = study
    tr = params["traces"]["D"]
    trace = data.read_trace(os.path.join(root, tr["file"]))
    oracle = data.Oracle(trace, params["seed"])
    plans = kc.build_plans(trace, oracle, data.insert_positions(trace), 3)
    seen = sorted(x[0] for p_ in plans for ph in ("warm", "timed") for x in p_[ph])
    assert seen == list(range(len(trace))) and all(x[0] < trace.header["warm"] for p_ in plans for x in p_["warm"])
    assert all(x[0] >= trace.header["warm"] for p_ in plans for x in p_["timed"])
    assert kc.keys_hash(["a", "b"]) == kc.keys_hash(["a", "b"]) != kc.keys_hash(["ab"])


def test_an_engine_with_one_writer_process_cannot_run_writing_clients_as_processes(study, tmp_path, lanes, monkeypatch):
    class OneWriter(ke.KVSQLite):
        MULTI_PROCESS_WRITERS = False
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    cell = lambda w, d: {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": w, "durability_class": d}
    r = _run(study, tmp_path, cell("A.c3", "relaxed"), eng=OneWriter(cpus="0", mem_gb=1))
    assert r["outcome"] == "cannot express" and "one process to write" in r["error"] and r["metrics"] == {} and r["client_mode"] == "processes" and r["clients"] == 3
    assert _run(study, tmp_path, cell("C.c3", "-"), eng=OneWriter(cpus="0", mem_gb=1))["outcome"] == "answered"
    assert _run(study, tmp_path, cell("A.c1", "relaxed"), eng=OneWriter(cpus="0", mem_gb=1))["outcome"] == "answered"


# ---------------------------------------------------------------- qualify: forms and outcomes

def test_sqlite_qualifies_every_operation(study, tmp_path):
    a, root, work, params, store = study
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    forms = {k: kc.qualify_kind(eng, k, params["recordcount"], lambda e: "error") for k in ke.KINDS}
    eng.close()
    assert {k: f["outcome"] for k, f in forms.items()} == {k: "answered" for k in ke.KINDS}
    for letter in "ABCDEF":
        assert kc.workload_forms(forms, letter)["outcome"] == "answered"
    assert kc.workload_forms({"read": forms["read"]}, "A") == {}


def test_a_session_without_an_ordered_range_read_cannot_express_workload_e(study, tmp_path, monkeypatch):
    a, root, work, params, store = study

    def no_scan(self, start, n):
        raise NotImplementedError("the engine has no ordered range read")
    monkeypatch.setattr(ke.SQLSession, "scan", no_scan)
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    scan = kc.qualify_kind(eng, "scan", params["recordcount"], lambda e: "error")
    eng.close()
    assert scan["outcome"] == "cannot express" and "ordered range read" in scan["error"] and scan["tried"][0]["form"] == "scan"
    f = kc.workload_forms({"insert": {"form": "insert", "outcome": "answered"}, "scan": scan}, "E")
    assert not f.get("form") and f["outcome"] == "cannot express" and f["error"].startswith("scan:")


def test_a_second_form_is_a_rewrite_and_a_wrong_form_is_wrong(study, tmp_path, monkeypatch):
    a, root, work, params, store = study
    monkeypatch.setattr(ke.SQLSession, "rmw_bad", lambda self, key, f, v: self.read("nope-nope"), raising=False)
    monkeypatch.setattr(ke.SQLSession, "rmw_native", lambda self, key, f, v: (_ for _ in ()).throw(NotImplementedError("no such statement")), raising=False)
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    monkeypatch.setitem(ke.KVSQLite.FORMS, "rmw", ["rmw_native", "rmw"])
    f = kc.qualify_kind(eng, "rmw", params["recordcount"], lambda e: "error")
    assert f["outcome"] == "rewrite" and f["form"] == "rmw" and f["tried"][0]["status"] == "error"
    monkeypatch.setitem(ke.KVSQLite.FORMS, "rmw", ["rmw_bad"])
    assert kc.qualify_kind(eng, "rmw", params["recordcount"], lambda e: "error")["outcome"] == "wrong"
    eng.close()


# ---------------------------------------------------------------- engines that are not run are rows, never gaps

def test_stub_and_unavailable_cells_are_not_run_rows(tmp_path, lanes, monkeypatch):
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")          # nothing listens there
    assert "redis" in ke.ENGINES and ke.KVRedis.unavailable_reason()
    assert ke.KVSQLite.unavailable_reason() is None
    a = argparse.Namespace(backends="mongodb,redis,sqlite", only="", work=str(tmp_path), clients="1,8")
    cs = kv_cli.study_cells(a)
    for b in ("mongodb", "redis"):
        mine = [(c, f) for c, f in cs if c["backend"] == b]
        assert len(mine) == 2 * (1 + 5 * 2) and all(f["outcome"] == "not run" and f["error"] for _, f in mine)
    assert all(not f.get("form") for c, f in cs if c["backend"] == "sqlite")        # no forms file yet
    stub = [(c, f) for c, f in cs if c["backend"] == "mongodb"]
    ctx = {"work": str(tmp_path), "run_name": "t"}
    driver.static_rows(ctx, stub)
    rows = core.read_rows(os.path.join(str(tmp_path), "rows.jsonl"))
    assert len(rows) == 22 and {r["outcome"] for r in rows} == {"not run"} and all(r["harness"] == "kvlane/1" for r in rows)
    for name, cls in ke.STUBS.items():
        assert cls.STUB and name in kv_cli.BACKENDS
    assert not ke.KVDuckDB.unavailable_reason() or "duckdb" in ke.KVDuckDB.unavailable_reason()


def test_redis_adapter_settings_follow_the_classes():
    r, s = ke.KVRedis(durability="relaxed"), ke.KVRedis(durability="strict")
    assert r.expected_settings() == {"appendonly": "no"} and s.expected_settings() == {"appendonly": "yes", "appendfsync": "always"}
    assert r.klass == "served" and "ZRANGEBYLEX" in " ".join(r.index_plan())


def test_duckdb_is_flagged_stricter_in_the_relaxed_class():
    assert ke.KVDuckDB(durability="relaxed").class_flag() == "stricter" and ke.KVDuckDB(durability="strict").class_flag() is None
    assert ke.KVSQLite(durability="relaxed").class_flag() is None


def test_duckdb_runs_when_installed(study, tmp_path, lanes):
    pytest.importorskip("duckdb")
    a, root, work, params, _ = study
    e = ke.KVDuckDB(cpus="0", mem_gb=1, ingest="transactional")
    info = e.load(root, str(tmp_path / "duck"))
    assert info["digest"] == params["load_digest"]["digest"]
    forms = {k: {"form": k, "outcome": "answered"} for k in ke.KINDS}
    st = (a, root, work, params, str(tmp_path / "duck"))
    cell = lambda b, w, d: {"backend": b, "lane": kc.LANE, "scale": "s", "workload": w, "durability_class": d}
    # the registered mode: processes. One writer process per file: writing clients cannot run, one client and the read-only workload do
    r = _run(st, tmp_path, cell("duckdb", "F.c3", "relaxed"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "cannot express" and "duckdb_threads" in r["error"] and r["metrics"] == {}
    r = _run(st, tmp_path, cell("duckdb", "F.c1", "relaxed"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "answered" and r["class_flag"] == "stricter" and r["client_mode"] == "processes"
    r = _run(st, tmp_path, cell("duckdb", "C.c3", "-"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "answered" and r["client_mode"] == "processes"
    # the DuckDB-only row set: threads of one process, with writing clients
    for w, d in (("F.c3", "relaxed"), ("A.c3", "strict"), ("E.c3", "relaxed"), ("C.c3", "-")):
        r = _run(st, tmp_path, cell("duckdb_threads", w, d), eng=ke.KVDuckDBThreads(cpus="0", mem_gb=1, durability="strict" if d == "strict" else "relaxed"), forms=forms)
        assert r["outcome"] == "answered" and r["client_mode"] == "threads" and r["clients"] == 3, (w, r.get("error"), r.get("answer_note"))


def test_the_duckdb_thread_row_set_is_its_own_engine(monkeypatch):
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    t, d = ke.KVDuckDBThreads(), ke.KVDuckDB()
    assert ke.ENGINES["duckdb_threads"] is ke.KVDuckDBThreads and t.name == "duckdb_threads" != d.name
    assert kc.mode_of(t) == "threads" and kc.mode_of(d) == "processes" and kc.mode_of(ke.KVSQLite()) == "processes"
    assert d.MULTI_PROCESS_WRITERS is False and t.class_flag() == ke.KVDuckDB(durability="relaxed").class_flag()
    assert t.FILE == d.FILE and t.unavailable_reason() == d.unavailable_reason()
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")           # the global opt-in does not turn the process row sets into the thread row set, or the reverse
    assert kc.mode_of(t) == "threads" and kc.mode_of(d) == "threads"
    cells = kc.cell_list(["duckdb", "duckdb_threads"], "s", (1, 8))
    assert len({core.cell_id(c) for c in cells}) == len(cells)


# ---------------------------------------------------------------- the command line steps

def test_cli_steps_on_a_tiny_root(study, tmp_path, capsys):
    a0, root, work0, params, _ = study
    work = str(tmp_path / "work")
    shutil.copytree(work0, work)                      # this test damages its store: it works on a copy
    a = argparse.Namespace(**dict(vars(a0), work=work))
    store = os.path.join(work, "store", "sqlite")
    assert kv_cli.cmd_integrity(a) == 0 and "0 wrong, digest equal" in capsys.readouterr().out
    assert kv_cli.cmd_qualify(a) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert set(forms) == set(ke.KINDS) and all(f["outcome"] == "answered" for f in forms.values())
    load = json.load(open(os.path.join(store, "load.json")))
    assert load["digest_ok"] and load["ingest_mode"] == "bulk" and load["rows"] == {"usertable": 1000}
    b = argparse.Namespace(**dict(vars(a), mode="transactional", durability="strict"))
    assert kv_cli.cmd_load(b) == 0 and os.path.isdir(os.path.join(work, "store", "sqlite.transactional.strict"))
    assert json.load(open(os.path.join(work, "store", "sqlite.transactional.strict", "load.json")))["load_durability"]["synchronous"] == "FULL"
    # a table with one changed character fails the integrity step
    import sqlite3
    cx = sqlite3.connect(os.path.join(store, "usertable.sqlite"))
    cx.execute("UPDATE usertable SET field2 = substr(field2, 1, 50) || 'x' || substr(field2, 52) WHERE ycsb_key = (SELECT min(ycsb_key) FROM usertable)")
    cx.commit()
    cx.close()
    assert kv_cli.cmd_integrity(a) == 1 and "1 wrong, digest DIFFERS" in capsys.readouterr().out


# ---------------------------------------------------------------- the passes are the table lanes' own

def test_no_pass_logic_is_copied():
    names = ("def build_schedule", "def schedule_check", "def parallel_pass", "def solo_pass", "def run_unit", "def verdicts", "def aa_control", "def welch",
             "def verdict(", "def verdict_oltp", "def class_verdict", "def anchor_drift", "def filler_gap_gate")
    for f in os.listdir(KV):
        if f.endswith(".py"):
            assert not any(n in open(os.path.join(KV, f), encoding="utf-8").read() for n in names), f
    assert kv_cli.driver is driver and kv_cli.analyze is analyze and kv_cli.core is core


def _fake_rows(cells, anchors=6):
    rows, t = [], 0.0
    for c in cells:
        for mode, n in (("solo", 5), ("anchor", anchors), ("parallel", 5)):
            for i in range(n):
                t += 1
                rows.append(dict(c, mode=mode, role="data", valid=True, outcome="answered", metrics={"median_ms": 0.1 + 0.0001 * i, "ops_per_s": 1000.0 - i},
                                 t0=t, t1=t + 0.5, wall_s=1.0, engine_version="v", exec_t0=t, exec_t1=t + .5))
    return rows


def test_schedule_and_verdicts_over_key_value_cells(lanes):
    cells = kc.cell_list(["sqlite", "duckdb"], "s", (1, 8))
    stats = [{"id": core.cell_id(c), "rss": float(i % 7), "io_rate": float(i % 5), "cores": float(i % 3), "heat": float(i % 4), "wall": 1.0 + i % 5} for i, c in enumerate(cells)]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    rounds = {}
    for u in sched["units"]:
        if u["kind"] == "pair":
            for s in "AB":
                if u[s]["data"]:
                    rounds.setdefault(u[s]["cell"], set()).add(u["round"])
    assert all(len(rounds[core.cell_id(c)]) == core.N_RUNS_OLTP for c in cells)
    v = analyze.verdicts(_fake_rows(cells), sched["classes"])
    assert set(v["aa"]["anchors"]) == {"all", kc.LANE} and len(v["cells"]) == len(cells)
    assert "/kv/" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["tables_olap", "tables_oltp"] and not core.is_oltp("x/kv/s/A.c1@relaxed")
    assert core.runs_per_side("x/tables_oltp/s/insert@relaxed") == core.N_RUNS_OLTP


def test_setup_names_the_lane_and_the_driver(lanes):
    assert core.HARNESS == "kvlane/1" and core.LANES == [kc.LANE] and core.is_oltp("x/kv/s/A.c1@relaxed")
    assert driver.CLI.endswith("kv_cli.py") and core.runs_per_side("x/kv/s/A.c1@relaxed") == core.N_RUNS_OLTP


# ---------------------------------------------------------------- the registration and the code agree

def test_prereg_states_the_constants():
    assert data.PROFILES["small"] == {"recordcount": 1_000_000, "operationcount": 1_000_000} and data.WARM_SHARE == 0.10 and data.SEED == core.SEED == 20261203
    for needle in ("`W=3`", "cap 300 s", "`K_BOUND` 3.2", "bound floor 0.03", "NOT-DECIDABLE limit 0.10", "`AA_BAND` 0.03", "10000 bootstrap", "filler gap gate of 15 ms",
                   "1,000,000 records", "10 fields of 100 bytes", "10 percent of the number of operations", "A, B, C, F, D, E", "dataintegrity", "`relaxed`", "`strict`",
                   "`bulk`", "`transactional`", "PLACEHOLDER"):
        assert needle in PREREG, needle
    assert (core.W_TIMED, core.CAP_S, core.K_BOUND, core.BOUND_MIN, core.BOUND_MAX, core.AA_BAND, core.BOOT, core.FILLER_GAP_MAX_S) == (3, 300, 3.2, 0.03, 0.10, 0.03, 10000, 0.015)
    assert kc.CLIENT_COUNTS == (1, 8, 32) and "1, 8 and 32" in PREREG
    assert "client mode is processes" in PREREG and "not used for registered numbers" in PREREG and "n=20 per side" in PREREG
    assert "`duckdb_threads`" in PREREG and "never merged with the process-mode rows" in PREREG and "| DuckDB threads |" in PREREG
    for w, c in kc.BY_ID.items():
        assert f"| {w} |" in PREREG


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(r"\d+(\.\d+)? ?(ms|percent faster|x faster|ops/s)\b", PREREG.replace("15 ms", "").replace("10 percent of", ""))
    assert "—" not in PREREG and "ArcadeDB's gaps" not in PREREG
    for name in ("SQLite", "DuckDB", "Redis", "PostgreSQL", "MongoDB", "SurrealDB", "ArangoDB", "CrateDB", "ArcadeDB"):
        assert name in PREREG, name
    for name in ("mongodb", "surrealdb", "arangodb", "cratedb", "postgresql", "arcadedb_embedded"):
        assert name in ke.STUBS


def test_run_script_parses():
    import subprocess
    assert subprocess.run(["bash", "-n", os.path.join(KV, "run_ab.sh")]).returncode == 0
