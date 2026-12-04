"""The time-series lane harness (experiments/tslane): cells against the design page, the stand-in generator and the call of the real one, the oracle and the
comparison rules, one real engine (the SQLite of the Python build) end to end on stand-in data, the shared passes reused from the table lanes, and the
registration against the code.

No docker, no JVM, no DuckDB and no server here: DuckDB is exercised by `ts_cli.py smoke`, not by CI (its pure logic is tested with a fake connection).
"""
import argparse
import json
import os
import re
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TS = os.path.join(HERE, "tslane")
TL = os.path.join(HERE, "tablelanes")
for p_ in (TS, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import tl_analyze as analyze  # noqa: E402
import tl_core as core  # noqa: E402
import tl_driver as driver  # noqa: E402
import ts_cells as tc  # noqa: E402
import ts_cli  # noqa: E402
import ts_data as data  # noqa: E402
import ts_engines as te  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(TS, "PREREG-tslane.md"), encoding="utf-8").read()
SMALL_IDS = ["single-groupby-1-1-1", "single-groupby-1-1-12", "single-groupby-1-8-1", "single-groupby-5-1-1", "single-groupby-5-1-12", "single-groupby-5-8-1",
             "cpu-max-all-1", "cpu-max-all-8", "double-groupby-1", "double-groupby-5", "double-groupby-all", "high-cpu-all", "high-cpu-1", "lastpoint",
             "groupby-orderby-limit"]


@pytest.fixture
def lanes():
    """The time-series lane's settings for one test, then the table lanes' again (the module state is shared with test_tablelanes.py)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    ts_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("tsroot"))
    p = data.PROFILES["tiny"]
    data.generate(r, p["scale"], interval=p["interval"], standin=True)
    return r


@pytest.fixture(scope="module")
def prepared(root):
    params, golden = data.draw_params(data.files_of(root), "tiny", data.PROFILES["tiny"]["interval"], log=lambda *_: None)
    man = json.load(open(os.path.join(root, "inputs.json")))
    params["tables"] = man["tables"]
    params["generator"] = {"kind": man["generator"]["kind"]}
    return params, golden


# ---------------------------------------------------------------- the cells are the design page's

def test_the_15_query_types_are_the_design_pages_in_its_order():
    m = re.search(r"All 15 `devops` query types[^:]*: (`[^.]+`)\.", DESIGN)
    assert m
    assert re.findall(r"`([^`]+)`", m.group(1)) == SMALL_IDS == data.QUERY_IDS == tc.QUERIES
    for q in SMALL_IDS:
        assert q in tc.BY_ID and tc.BY_ID[q]["lane"] == tc.LANE_QUERY and q in tc.LOGICAL


def test_every_type_is_in_a_row_of_the_designs_table():
    rows = re.findall(r"^\| (\d) \| ([^|]+) \| ([^|]+) \|", DESIGN.split("### 3.8 Time series lane")[1].split("### 3.9")[0], flags=re.M)
    by_group = {int(n): ids for n, _, ids in rows}
    assert sorted(by_group) == [1, 2, 3, 4, 5, 6]
    for q, spec in data.QUERIES.items():
        ids = by_group[spec["group"]]
        assert q in ids or re.sub(r"-[\d]+(-[\d]+)*$", "-*", q) in ids, (q, spec["group"], ids)


def test_cell_list_classes():
    cells = tc.cell_list(["sqlite"], "s")
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 18
    assert sum(1 for c in cells if c["durability_class"] == "-") == 16
    assert [c["durability_class"] for c in cells if c["workload"] == tc.TXN] == ["relaxed", "strict"]
    assert [c["durability_class"] for c in cells if c["workload"] == tc.BULK] == ["-"]
    assert {c["lane"] for c in cells if c["workload"] in tc.WRITES} == {tc.LANE_INGEST}


def test_small_size_is_the_designs_and_point_counts_follow():
    small = data.PROFILES["small"]
    assert small["scale"] == 100 and small["interval"] == "10s" and data.START == "2026-01-01T00:00:00Z" and data.END == "2026-01-02T00:00:00Z"
    assert data.GEN_SEED == 123
    intervals = (data.parse_iso(data.END) - data.parse_iso(data.START)) // data.parse_interval(small["interval"])
    assert intervals * small["scale"] == 864_000 and intervals * small["scale"] * len(data.MEASUREMENTS) == 7_776_000
    for needle in ("7,776,000 points", "864,000 of them `cpu` points"):
        assert needle in DESIGN


# ---------------------------------------------------------------- the generator: the stand-in, and the real binary when it is there

def test_standin_has_the_shape_of_the_devops_data(root):
    man = json.load(open(os.path.join(root, "inputs.json")))
    p = data.PROFILES["tiny"]
    n = (86400 // data.parse_interval(p["interval"])) * p["scale"]
    assert sorted(man["tables"]) == sorted(data.MEASUREMENTS) and len(man["tables"]) == 9
    assert all(t["rows"] == n for t in man["tables"].values())
    assert man["generator"]["kind"] == "standin" and "NOT the TSBS generator" in man["generator"]["note"]
    assert man["schema"]["cpu"]["tags"] == data.HOST_TAGS and [f for f, _ in man["schema"]["cpu"]["fields"]] == data.CPU_FIELDS
    assert len(man["schema"]["cpu"]["tags"]) == 10 and len(man["schema"]["cpu"]["fields"]) == 10
    first = next(data.iter_lines(data.files_of(root)))
    assert first.startswith("cpu,hostname=host_0,region=") and first.rstrip().endswith(" " + str(data.parse_iso(data.START) * 1_000_000_000))
    assert data.shape_report(data.files_of(root))["differences"] == []


def test_standin_is_deterministic_and_a_larger_scale_only_adds_hosts(tmp_path):
    def lines(scale, seed=123):
        return list(data.standin_lines(scale, seed, "2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z", "600s", "cpu-only"))
    a, b = lines(4), lines(4)
    assert a == b and a != lines(4, seed=124)
    big = [ln for ln in lines(6) if any(ln.startswith(f"cpu,hostname=host_{i},") for i in range(4))]
    assert big == a
    r1, r2 = str(tmp_path / "a"), str(tmp_path / "b")
    m1 = data.generate(r1, 3, interval="3600s", standin=True)
    m2 = data.generate(r2, 3, interval="3600s", standin=True)
    assert m1 == m2     # the files, their hashes and the row hashes: the same for the same seed


def _fake_binary(tmp_path):
    exe = tmp_path / "tsbs_generate_data"
    exe.write_text("#!/usr/bin/env bash\necho \"$@\" > \"$(dirname \"$0\")/args.txt\"\n"
                   "for i in 0 1; do echo \"cpu,hostname=host_$i,region=eu usage_user=5${i}i,usage_system=1.5 1767225600000000000\"; done\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return str(exe)


def test_the_real_binary_is_called_when_it_is_on_path_and_its_command_is_recorded(tmp_path, monkeypatch):
    exe = _fake_binary(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.delenv("TSBS_GEN", raising=False)
    assert data.tsbs_binary() == exe
    with pytest.raises(SystemExit, match="--tsbs-commit"):
        data.generate(str(tmp_path / "r0"), 2)
    man = data.generate(str(tmp_path / "r1"), 2, tsbs_commit="abc123")
    g = man["generator"]
    assert g["kind"] == "tsbs" and g["commit"] == "abc123" and g["seed"] == 123 and man["tables"]["cpu"]["rows"] == 2
    for flag in ("--use-case=devops", "--seed=123", "--scale=2", "--timestamp-start=2026-01-01T00:00:00Z", "--timestamp-end=2026-01-02T00:00:00Z", "--log-interval=10s", "--format=influx"):
        assert flag in g["command"], flag
    assert open(tmp_path / "args.txt").read().split() == g["command"].split()[1:]
    assert data.generate(str(tmp_path / "r2"), 2, standin=True)["generator"]["kind"] == "standin"      # the stand-in on request, even with the binary there
    monkeypatch.setenv("PATH", "/nonexistent")
    assert data.tsbs_binary() is None and data.generate(str(tmp_path / "r3"), 2, interval="3600s")["generator"]["kind"] == "standin"


def test_a_real_output_with_another_shape_is_reported_not_coerced(tmp_path):
    f = str(tmp_path / "x.lp.gz")
    data.write_gz_lines(f, ["cpu,hostname=h1,region=eu usage_user=1i 1767225600000000000", "cpu,hostname=h2,region=eu,extra=1 usage_user=1i 1767225600000000000"])
    with pytest.raises(ValueError, match="other tags or fields"):
        data.shape_report([f])
    g = str(tmp_path / "y.lp.gz")
    data.write_gz_lines(g, ["cpu,hostname=h1 usage_user=1i,zzz=2.5 1767225600000000000"])
    d = data.shape_report([g])["differences"]
    assert any("cpu: tags differ" in x for x in d) and any("fields differ" in x for x in d) and any("diskio: in the stand-in only" in x for x in d)


def test_line_protocol_parser_rules():
    assert data.parse_line("cpu,hostname=h1,region=eu usage_user=58i,usage_idle=2.5 1767225610000000000\n") == (
        "cpu", [("hostname", "h1"), ("region", "eu")], [("usage_user", 58), ("usage_idle", 2.5)], 1767225610)
    with pytest.raises(ValueError, match="whole second"):
        data.parse_line("cpu,hostname=h1 usage_user=1i 1767225610000000001")
    with pytest.raises(ValueError, match="escapes or string fields"):
        data.parse_line('cpu,hostname=h1 note="x" 1767225610000000000')


def test_manifest_verifies_and_detects_change(root, tmp_path):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert core.verify_inputs(root, man) == []
    assert data.table_digests(data.files_of(root)) == man["tables"]
    f = os.path.join(root, "load", os.listdir(os.path.join(root, "load"))[0])
    bad = str(tmp_path / "bad")
    os.makedirs(os.path.join(bad, "load"))
    with open(f, "rb") as src, open(os.path.join(bad, "load", os.path.basename(f)), "wb") as dst:
        dst.write(src.read() + b"x")
    assert core.verify_inputs(bad, man)


def test_row_hash_is_independent_of_row_order():
    rows = [("h1", 1, 5, 2.5), ("h2", 2, 6, 3.0), ("h3", 3, 7, 0.1)]
    assert data.rows_digest(rows) == data.rows_digest(list(reversed(rows)))
    assert data.rows_digest(rows) != data.rows_digest(rows[:2] + [("h3", 3, 7, 0.2)])
    assert data.canon(("a", 3.0, 3)) == data.canon(("a", 3, 3))      # a whole float and an integer are one spelling


# ---------------------------------------------------------------- bindings and the oracle

def test_bindings_are_seeded_inside_the_data_and_of_the_stated_shape(prepared):
    params, golden = prepared
    t0, t1, step = params["t0"], params["t1"], params["step"]
    for q, spec in data.QUERIES.items():
        bs = params[q]
        assert len(bs) == (1 if q == "lastpoint" else data.PROFILES["tiny"]["K"]), q
        for b in bs:
            if q == "lastpoint":
                assert b == {}
                continue
            assert len(b["metrics"]) == (len(data.CPU_FIELDS) if spec["metrics"] == "all" else spec["metrics"])
            assert set(b["metrics"]) <= set(data.CPU_FIELDS) and b["metrics"] == sorted(b["metrics"], key=data.CPU_FIELDS.index)
            assert len(b["hosts"]) == (params["scale"] if spec["hosts"] == "all" else spec["hosts"])
            if spec["kind"] == "toplimit":
                assert t0 <= b["end"] <= t1 + step
            else:
                assert b["end"] - b["start"] == spec["hours"] * 3600 and b["start"] >= t0 and b["end"] <= t1 + step and (b["start"] - t0) % step == 0


def test_params_are_reproducible(root):
    a = data.draw_params(data.files_of(root), "tiny", "600s", log=lambda *_: None)
    b = data.draw_params(data.files_of(root), "tiny", "600s", log=lambda *_: None)
    assert json.dumps(a[0], sort_keys=True) == json.dumps(b[0], sort_keys=True) and a[0]["answers_sha256"] == data.answers_sha256(a[1])


def test_oracle_matches_a_brute_force_reading(root, prepared):
    params, golden = prepared
    rows = {}
    for m, r in data.read_points(data.files_of(root)):
        if m == "cpu":
            rows.setdefault(r[0], []).append(r)
    cols = {f: 11 + i for i, f in enumerate(data.CPU_FIELDS)}     # 10 tags, then time at index 10
    b = params["single-groupby-1-1-1"][0]
    pts = [r for r in rows[b["hosts"][0]] if b["start"] <= r[10] < b["end"]]
    want = {}
    for r in pts:
        k = r[10] - r[10] % 60
        want[k] = max(want.get(k, -1), r[cols[b["metrics"][0]]])
    assert golden["single-groupby-1-1-1"][0] == [[k, want[k]] for k in sorted(want)]
    b = params["double-groupby-1"][0]
    acc = {}
    for h, rs in rows.items():
        for r in rs:
            if b["start"] <= r[10] < b["end"]:
                acc.setdefault((r[10] - r[10] % 3600, h), []).append(r[cols[b["metrics"][0]]])
    exp = {tuple(x[:2]): x[2] for x in golden["double-groupby-1"][0]}
    assert set(exp) == set(acc) and all(abs(exp[k] - sum(v) / len(v)) < 1e-9 for k, v in acc.items())
    last = {x[0]: x for x in golden["lastpoint"][0]}
    assert set(last) == set(rows) and all(last[h][1] == rows[h][-1][10] for h in rows)
    hi = golden["high-cpu-all"][0]
    b = params["high-cpu-all"][0]
    assert len(hi) == sum(1 for rs in rows.values() for r in rs if b["start"] <= r[10] < b["end"] and r[cols["usage_user"]] > 90)
    top = golden["groupby-orderby-limit"][0]
    assert len(top) == 5 and [x[0] for x in top] == sorted((x[0] for x in top), reverse=True)


# ---------------------------------------------------------------- comparison rules (design 3.8)

def test_numbers():
    assert data.same(3, 3.0) and data.same(1.0000000001, 1.0) and data.same(5, 5)
    assert not data.same(3, 4) and not data.same(1.001, 1.0) and not data.same(True, 1) and not data.same("1", 1) and not data.same(float("nan"), float("nan"))
    assert data.REL_TOL == 1e-8


def test_ordered_and_set_comparison():
    a = [(1, 2.0), (2, 3.0)]
    assert data.equal(a, [[1, 2], [2, 3]], "ordered") and not data.equal(a, list(reversed(a)), "ordered")
    assert data.equal(a, list(reversed(a)), "set", 1) and not data.equal(a, [(1, 2.0)], "set", 1)
    assert not data.equal(a, [(1, 2.0), (2, 3.1)], "set", 1) and data.equal([("h", 1, 0.5)], [("h", 1, 0.5 + 1e-10)], "set", 2)
    assert not data.equal([(1, 2, 3)], [(1, 2)], "ordered")


# ---------------------------------------------------------------- an engine end to end (SQLite of the Python build)

def _engine(durability="relaxed"):
    return te.TsSQLite(cpus="0", mem_gb=1, durability=durability)


def _load(root, tmp_path):
    eng = _engine()
    store = str(tmp_path / "store")
    info = eng.load(root, store)
    return store, info


def test_sqlite_qualifies_and_runs_every_cell(root, prepared, tmp_path, lanes):
    params, golden = prepared
    store, info = _load(root, tmp_path)
    assert info["load_mode"] == "bulk" and info["rows"] == {m: t["rows"] for m, t in params["tables"].items()} and "executemany" in info["bulk_path"]
    eng = _engine()
    eng.open(store, str(tmp_path / "q"), False)
    eng.fields = params["cpu_fields"]
    forms = {q: tc.qualify_query(eng, q, params, golden, lambda e: "error") for q in tc.QUERIES}
    eng.close()
    assert {q: f["outcome"] for q, f in forms.items()} == {q: "answered" for q in tc.QUERIES}
    rows = []
    for c in tc.cell_list(["sqlite"], "s"):
        e = _engine("strict" if c["durability_class"] == "strict" else "relaxed")
        tc.execute(c, e, store, str(tmp_path / ("r" + c["workload"] + c["durability_class"])), forms, params, golden, data.files_of(root), "tiny", "0",
                   lambda row, hard: rows.append(row))
    assert len(rows) == 18 and all(r["outcome"] == "answered" for r in rows), [(r["workload"], r["outcome"], r.get("error"), r.get("answer_note")) for r in rows if r["outcome"] != "answered"]
    assert all(r["harness"] == "tslane/1" and r["metrics"] and r["generator_kind"] == "standin" for r in rows)
    q = [r for r in rows if r["lane"] == tc.LANE_QUERY]
    assert all(set(r["metrics"]) == {"median_ms"} and r["load_mode"] == "bulk" and r["bindings"] == len(params[r["workload"]]) for r in q)
    ing = {(r["workload"], r["durability_class"]): r for r in rows if r["lane"] == tc.LANE_INGEST}
    assert set(ing) == {(tc.BULK, "-"), (tc.TXN, "relaxed"), (tc.TXN, "strict")}
    assert all(set(r["metrics"]) == {"ingest_s"} and r["points"] == sum(t["rows"] for t in params["tables"].values()) for r in ing.values())
    # the class is read back from the engine onto the row, not the one asked for
    assert ing[(tc.TXN, "relaxed")]["durability_readback"]["synchronous"] == "NORMAL" and ing[(tc.TXN, "strict")]["durability_readback"]["synchronous"] == "FULL"
    assert ing[(tc.BULK, "-")]["durability_readback"]["synchronous"] == "NORMAL" and "takes no durability class" in ing[(tc.BULK, "-")]["durability_note"]
    assert ing[(tc.TXN, "strict")]["ingest_mode"] == "transactional" and ing[(tc.BULK, "-")]["ingest_mode"] == "bulk"
    assert ing[(tc.TXN, "strict")]["batches"] == -(-ing[(tc.TXN, "strict")]["points"] // data.PROFILES["tiny"]["batch_points"])
    assert ing[(tc.BULK, "-")]["index_build_s"] > 0 and ing[(tc.TXN, "relaxed")]["index_build_s"] == 0 and ing[(tc.BULK, "-")]["ingest_path"] != ing[(tc.TXN, "relaxed")]["ingest_path"]
    assert all(r["durability_flag"] is None for r in ing.values())         # SQLite reaches both classes, nothing to flag


def test_the_two_ingest_modes_give_the_same_state(root, prepared, tmp_path):
    params, _ = prepared
    m = tc.qualify_modes(lambda d: _engine(d), data.files_of(root), "tiny", params["tables"], str(tmp_path))
    assert m["modes_equal"] and m["bulk"]["equal_to_manifest"] and m["transactional"]["equal_to_manifest"]


def test_a_state_that_differs_is_wrong_not_answered(root, prepared, tmp_path, lanes, monkeypatch):
    params, golden = prepared
    store, _ = _load(root, tmp_path)
    monkeypatch.setattr(te.TsSQLite, "sql", lambda self, qid, b: [], raising=False)
    rows = []
    cell = [c for c in tc.cell_list(["sqlite"], "s") if c["workload"] == "lastpoint"][0]
    tc.execute(cell, _engine(), store, str(tmp_path / "w1"), {"lastpoint": {"form": "sql", "outcome": "answered"}}, params, golden, data.files_of(root), "tiny", "0",
               lambda row, hard: rows.append(row))
    assert rows[0]["outcome"] == "wrong" and rows[0]["answer_ok"] is False
    e = _engine()
    e.open(store, str(tmp_path / "w2"), False)
    assert tc.qualify_query(e, "lastpoint", params, golden, lambda x: "error")["outcome"] == "wrong"
    e.close()
    monkeypatch.undo()
    # a load whose table counts differ from the manifest's
    monkeypatch.setattr(te.TsSQLite, "counts", lambda self: {"cpu": 1})
    rows = []
    cell = [c for c in tc.cell_list(["sqlite"], "s") if c["workload"] == tc.BULK][0]
    tc.execute(cell, _engine(), store, str(tmp_path / "w3"), {}, params, golden, data.files_of(root), "tiny", "0", lambda row, hard: rows.append(row))
    assert rows[0]["outcome"] == "wrong" and "differ from the manifest" in rows[0]["answer_note"]


def test_a_form_that_does_not_parse_is_cannot_express_and_a_second_form_is_a_rewrite(root, prepared, tmp_path, monkeypatch):
    params, golden = prepared
    store, _ = _load(root, tmp_path)
    eng = _engine()
    eng.open(store, str(tmp_path / "q"), False)
    eng.fields = params["cpu_fields"]
    classify = lambda e: "syntax" if eng.is_syntax_error(e) else "error"
    monkeypatch.setattr(te.TsSQLite, "sql_bad", lambda self, qid, b: self.cx.execute("SELEC 1").fetchall(), raising=False)
    monkeypatch.setitem(te.TsSQLite.FORMS, "lastpoint", ["sql_bad"])
    f = tc.qualify_query(eng, "lastpoint", params, golden, classify)
    assert f["outcome"] == "cannot express" and "syntax error" in f["error"] and f["tried"][0]["form"] == "sql_bad"
    monkeypatch.setitem(te.TsSQLite.FORMS, "lastpoint", ["sql_bad", "sql"])
    f = tc.qualify_query(eng, "lastpoint", params, golden, classify)
    assert f["outcome"] == "rewrite" and f["form"] == "sql"
    eng.close()


def test_sql_names_are_checked_before_they_reach_a_statement():
    with pytest.raises(ValueError, match="unsafe"):
        te.sql_text("single-groupby-1-1-1", {"hosts": ["h'; DROP TABLE cpu; --"], "metrics": ["usage_user"], "start": 0, "end": 60}, data.CPU_FIELDS)
    with pytest.raises(ValueError, match="unsafe"):
        te.sql_text("single-groupby-1-1-1", {"hosts": ["host_1"], "metrics": ["usage_user) FROM x --"], "start": 0, "end": 60}, data.CPU_FIELDS)


def test_cli_steps_on_a_data_root(root, tmp_path):
    a = argparse.Namespace(data_root=root, work=str(tmp_path / "w"), cpus="0", mem_gb=1, profile="tiny", backend="sqlite", deep=True, durability="relaxed")
    assert ts_cli.cmd_check_data(a) == 0 and ts_cli.cmd_prepare(a) == 0 and ts_cli.cmd_load(a) == 0 and ts_cli.cmd_qualify(a) == 0
    w = a.work
    forms = json.load(open(os.path.join(w, "forms_sqlite.json")))
    assert set(forms) == set(tc.QUERIES) and all(f["outcome"] == "answered" for f in forms.values())
    modes = json.load(open(os.path.join(w, "modes_sqlite.json")))
    assert modes["modes_equal"] and "executemany" in modes["bulk_path"]
    dur = json.load(open(os.path.join(w, "durability_sqlite.json")))
    assert dur["relaxed"]["readback"]["synchronous"] == "NORMAL" and dur["strict"]["readback"]["synchronous"] == "FULL" and dur["fsync_count_check"]["status"] == "not run"
    params = json.load(open(os.path.join(w, "params.json")))
    assert params["generator"]["kind"] == "standin" and params["inputs_sha256"] == core.sha256_file(os.path.join(root, "inputs.json"))
    out = str(tmp_path / "q.md")
    assert ts_cli.cmd_print_queries(argparse.Namespace(work=w, out=out)) == 0
    text = open(out).read()
    assert all(f"## {q}" in text for q in SMALL_IDS) and "```sql" in text and "time_bucket" not in text.replace("`time_bucket`", "")


def test_check_data_stops_on_a_difference(root, tmp_path):
    import shutil
    r = str(tmp_path / "r")
    shutil.copytree(root, r)
    f = os.path.join(r, "load", os.listdir(os.path.join(r, "load"))[0])
    open(f, "ab").write(b"x")
    a = argparse.Namespace(data_root=r, work=str(tmp_path / "w"), profile="tiny", deep=False)
    assert ts_cli.cmd_check_data(a) == 1 and ts_cli.cmd_prepare(a) == 1


# ---------------------------------------------------------------- DuckDB: the logic that does not need the package

def test_duckdb_class_flag_and_multi_row_insert_without_the_package():
    assert te.TsDuckDB(cpus="0", mem_gb=1, durability="relaxed").class_flag() == "stricter"
    assert te.TsDuckDB(cpus="0", mem_gb=1, durability="strict").class_flag() is None
    assert te.TsSQLite(cpus="0", mem_gb=1, durability="relaxed").class_flag() is None
    e = te.TsDuckDB(cpus="0", mem_gb=1)
    calls = []
    e.cx = type("Cx", (), {"execute": lambda self, sql, params=None: calls.append((sql, list(params)))})()
    e.many("INSERT INTO cpu VALUES (?, ?, ?)", [(i, i, i) for i in range(1100)])
    assert [len(c[1]) for c in calls] == [1500, 1500, 300] and calls[2][0].count("(?,?,?)") == 100 and calls[0][0].startswith("INSERT INTO cpu VALUES (?,?,?),")


# ---------------------------------------------------------------- stubs are rows, never gaps

def test_stub_cells_are_not_run_rows_and_cratedb_cannot_three(tmp_path, lanes):
    a = type("A", (), {"backends": "mongodb,cratedb,sqlite", "only": "", "work": str(tmp_path), "profile": "small"})()
    cs = ts_cli.study_cells(a)
    mongo = [(c, f) for c, f in cs if c["backend"] == "mongodb"]
    assert len(mongo) == 18 and all(f["outcome"] == "not run" and "stub" in f["error"] for _, f in mongo)
    crate = {c["workload"]: f for c, f in cs if c["backend"] == "cratedb"}
    assert {w for w, f in crate.items() if f["outcome"] == "cannot express"} == {"cpu-max-all-1", "cpu-max-all-8", "high-cpu-all"}
    ctx = {"work": str(tmp_path), "run_name": "t"}
    driver.static_rows(ctx, mongo + [(c, f) for c, f in cs if c["backend"] == "cratedb"])
    rows = core.read_rows(os.path.join(str(tmp_path), "rows.jsonl"))
    assert len(rows) == 36 and all(r["harness"] == "tslane/1" for r in rows)
    for name, cls in te.STUBS.items():
        assert cls.STUB and name in ts_cli.BACKENDS
    assert "reference text for PostgreSQL" in te.STUBS["postgresql"].reason


# ---------------------------------------------------------------- the passes are the table lanes' own

def test_no_pass_logic_is_copied():
    names = ("def build_schedule", "def schedule_check", "def parallel_pass", "def solo_pass", "def run_unit", "def verdicts", "def aa_control", "def welch",
             "def verdict(", "def verdict_oltp", "def class_verdict", "def anchor_drift", "def filler_gap_gate")
    for f in os.listdir(TS):
        if f.endswith(".py"):
            src = open(os.path.join(TS, f), encoding="utf-8").read()
            assert not any(n in src for n in names), f
    assert ts_cli.driver is driver and ts_cli.analyze is analyze and ts_cli.core is core


def _fake_rows(cells, anchors=6):
    rows = []
    t = 0.0
    for c in cells:
        key = "ingest_s" if c["lane"] == tc.LANE_INGEST else "median_ms"
        for mode, n in (("solo", 5), ("anchor", anchors), ("parallel", 5)):
            for i in range(n):
                t += 1
                rows.append(dict(c, mode=mode, role="data", valid=True, outcome="answered", metrics={key: 10.0 + 0.01 * i}, t0=t, t1=t + 0.5, wall_s=1.0,
                                 engine_version="v", exec_t0=t, exec_t1=t + .5))
    return rows


def test_schedule_and_verdicts_over_time_series_cells(lanes):
    cells = tc.cell_list(["sqlite", "duckdb"], "s")
    stats = [{"id": core.cell_id(c), "rss": float(i % 7), "io_rate": float(i % 5), "cores": float(i % 3), "heat": float(i % 4), "wall": 1.0 + i % 5} for i, c in enumerate(cells)]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    rounds = {}
    for u in sched["units"]:
        if u["kind"] == "pair":
            for s in "AB":
                if u[s]["data"]:
                    rounds.setdefault(u[s]["cell"], set()).add(u["round"])
    assert len(rounds) == len(cells) and all(len(r) == 5 for r in rounds.values())      # n=5 per side for every cell, loads included
    assert not any(core.is_oltp(core.cell_id(c)) for c in cells) and all(core.runs_per_side(core.cell_id(c)) == core.N_RUNS for c in cells)
    v = analyze.verdicts(_fake_rows(cells), sched["classes"])
    assert set(v["aa"]["anchors"]) == {"all", tc.LANE_QUERY, tc.LANE_INGEST}       # the A/A control gate: pooled, over the queries and over the loads
    assert len(v["cells"]) == len(cells) and all(c["verdict"] in ("PASS", "FAIL", "UNDECIDED", "NOT-DECIDABLE") for c in v["cells"].values())
    assert "ts_ingest" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["tables_olap", "tables_oltp"] and core.is_oltp("x/tables_oltp/s/point_read@-") and not core.is_oltp("x/ts_ingest/s/ingest-bulk@-")


# ---------------------------------------------------------------- the registration and the code agree

def test_prereg_states_the_profile_and_constants():
    p = data.PROFILES["small"]
    assert p == {"scale": 100, "interval": "10s", "K": 5, "batch_points": 10_000}
    assert "transactions of 10,000 points" in PREREG and "5 bindings" in PREREG and "seed 123" in PREREG and "--scale=100" in PREREG and "--log-interval=10s" in PREREG
    assert "relative 1e-8" in PREREG and data.REL_TOL == 1e-8 and data.SEED == core.SEED == 20261203
    assert "cap of 3600 s" in PREREG and tc.INGEST_CAP_S == 3600
    for needle in ("`W=3`", "cap 300 s", "`K_BOUND` 3.2", "bound floor 0.03", "NOT-DECIDABLE limit 0.10", "`AA_BAND` 0.03", "10000 bootstrap", "filler gap gate of 15 ms", "n=5 per side"):
        assert needle in PREREG, needle
    assert (core.W_TIMED, core.CAP_S, core.K_BOUND, core.BOUND_MIN, core.BOUND_MAX, core.AA_BAND, core.BOOT, core.FILLER_GAP_MAX_S) == (3, 300, 3.2, 0.03, 0.10, 0.03, 10000, 0.015)
    assert core.N_RUNS == 5


def test_prereg_names_every_cell_class_and_says_what_is_a_stand_in():
    for q in SMALL_IDS + ["ingest-bulk", "ingest-txn"]:
        assert f"`{q}`" in PREREG, q
    for needle in ("STAND-IN", "It is not the TSBS generator", "`kind: standin`", "`relaxed`", "`strict`", "`stricter`", "`class unreachable`", "`durability_readback`", "`ingest_path`",
                   "`fsync_count_check: not run`", "`generator_kind`", "never merged", "`--tsbs-commit`", "gob files", "SQLite and DuckDB"):
        assert needle in PREREG, needle


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(r"\d+(\.\d+)? ?(ms|percent faster|x faster)\b", PREREG.replace("15 ms", "").replace("10 percent of", ""))
    assert "—" not in PREREG and "pip install" not in PREREG
    assert "ArcadeDB's gaps" not in PREREG and "fastest" not in PREREG.lower() and "best engine" not in PREREG.lower()


def test_every_engine_of_the_registration_exists():
    for name in ("sqlite", "duckdb"):
        assert name in te.ENGINES and not getattr(te.ENGINES[name], "STUB", False)
    for name in ("PostgreSQL", "ArangoDB", "ArcadeDB", "CrateDB", "MongoDB", "QuestDB", "Redis", "SurrealDB", "TimescaleDB"):
        assert name in PREREG and any(n.startswith(name.lower()) for n in te.STUBS), name
