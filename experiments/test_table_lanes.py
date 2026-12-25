"""The table-lane harness (experiments/table_lanes): its rules against PREREG-pass-1.md, its statistics, its schedule, its rewrites and its OLTP state checks.

No docker, no JVM and no DuckDB here: the engine tests use the SQLite of the Python build on a few rows written by the test itself.
"""

import glob
import json
import math
import os
import random
import re
import sys
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(HERE, "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import bounded_class as bc  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_cells as cells  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import table_engines as engines  # noqa: E402
import table_tpch as tpch  # noqa: E402
import test_worker_sets  # noqa: E402


@pytest.fixture(autouse=True)
def _host(monkeypatch, tmp_path_factory):
    """A fake machine of 6 cores with two threads each, so the workers of a pass do not depend on the machine of the test. A test that wants
    fewer than 6 workers narrows HUMEM_HOST_CPUS."""
    test_worker_sets.fake_host(monkeypatch, tmp_path_factory.mktemp("sys"), [(c, c + 1) for c in range(0, 12, 2)])


PREREG = open(os.path.join(TL, "PREREG-pass-1.md"), encoding="utf-8").read()


# ---------------------------------------------------------------- the registration and the code agree


def test_constants_are_the_registered_ones():
    assert (core.CAP_S, core.COLD_REDUCE_S, core.W_TIMED) == (300, 60, 3)
    assert (core.BOUND_MIN, core.BOUND_MAX, core.K_BOUND, core.AA_BAND) == (0.03, 0.10, 3.2, 0.03)
    assert (core.BOOT, core.BOOT_SEED, core.N_RUNS, core.MAX_TOPUP) == (10000, 1, 5, 2)
    assert core.SEED == 20261203 and core.FOREIGN_CORES == 0.5 and core.OVERLAP_MIN == 0.9 and core.START_GAP_S == 5.0
    for text in (
        "W=3",
        "cap of 300 s",
        "60 s",
        "exp(3.2 s) - 1",
        "10000 resamples",
        "20261203",
        "0.5 core",
        "90 percent",
        "0.97 to 1.03",
        "0.0051",
        "at most twice",
    ):
        assert text in PREREG, text
    assert core.OPS == {"point_read": 1000, "insert": 1000, "update": 1000, "delete": 1000, "read_modify_write": 500}
    assert list(core.CLASSES) == ["memory", "disk", "compute", "heat", "light"]


def test_every_rule_named_in_the_registration_exists_and_no_other():
    named = set(re.findall(r"`([a-z]+-[a-z-]+)`", PREREG.split("## 4.")[1].split("## 5.")[0]))
    assert named == set(tpch.RULES)
    for engine, rules in engines.RULES.items():
        assert set(rules) <= set(tpch.RULES), engine
    assert engines.RULES["arcadedb_embedded"] == ["interval-precision", "fold-date-arith", "fold-literal-arith"]


def test_the_registered_cells_are_the_cells_of_the_code():
    for w in cells.OLTP_READ + cells.OLTP_WRITE:
        assert f"`{w}`" in PREREG, w
    assert len(cells.OLAP) == 22 and cells.OLAP[0] == "q01"
    allc = cells.cell_list(["sqlite"], "tpch_small")
    assert (
        len(allc) == 22 + 1 + 6 + 1 + 2
    )  # the check cell is the seventh write cell's twin; two cells run again with 8 clients
    assert {c["durability_class"] for c in allc if c["lane"] == cells.LANE_OLAP} == {"-"}
    assert {c["durability_class"] for c in allc if c["workload"] == "update"} == {"bounded"}


def test_the_input_manifest_lists_the_kit_files_and_nothing_else():
    m = json.load(open(os.path.join(TL, "inputs_small.json")))
    files = m["files"]
    assert len(files) == 52
    assert (
        sum(k.startswith("data/") for k in files) == 8
        and sum(k.startswith("queries-validation/") for k in files) == 22
        and sum(k.startswith("answers/") for k in files) == 22
    )
    assert all(re.fullmatch(r"[0-9a-f]{64}", v["sha256"]) for v in files.values())
    assert m["kit_zip_sha256"] == "97ccb34cd122d78c2e06e2419e50957f934256868b37c02d0b88aefd9d13a84a"


def test_no_private_path_and_no_em_dash_in_public_files():
    for name in os.listdir(TL):
        if name.endswith((".md", ".py", ".sh", ".json")):
            text = open(os.path.join(TL, name), encoding="utf-8").read()
            assert "—" not in text, name
            assert "/home/" not in text and ".notes" not in text, name


# ---------------------------------------------------------------- inputs, answers


def test_verify_inputs_finds_a_changed_missing_and_resized_file(tmp_path):
    (tmp_path / "a.tbl").write_text("1|x|\n")
    (tmp_path / "b.tbl").write_text("2|y|\n")
    m = core.make_manifest(str(tmp_path), ["a.tbl", "b.tbl"])
    assert core.verify_inputs(str(tmp_path), m) == []
    (tmp_path / "a.tbl").write_text("1|z|\n")
    (tmp_path / "b.tbl").write_text("22|y|\n")
    m["files"]["c.tbl"] = {"bytes": 1, "sha256": "0" * 64}
    probs = core.verify_inputs(str(tmp_path), m)
    assert (
        any("a.tbl" in p and "SHA-256" in p for p in probs)
        and any("b.tbl" in p and "bytes" in p for p in probs)
        and any("missing c.tbl" in p for p in probs)
    )


def test_answer_file_and_tolerance_rules():
    text = "l|l|sum_qty|count_order\nA|F|37734107.00|  1478493\nN|O|74476040.00|3004998\n"
    ref = core.parse_answer_file(text)
    assert ref == [["A", "F", "37734107.00", "1478493"], ["N", "O", "74476040.00", "3004998"]]
    ok = [("A", "F", 37734107.004, 1478493), ("N", "O", 74476040.0, 3004998)]
    assert core.rows_equal(ok, ref) == (True, "")
    assert core.rows_equal([("A", "F", 37734107.06, 1478493), ("N", "O", 74476040.0, 3004998)], ref)[0] is False
    assert core.rows_equal([("A", "F", 37734107.0, 1478494), ("N", "O", 74476040.0, 3004998)], ref)[0] is False
    assert core.rows_equal(list(reversed(ok)), ref) == (True, "order_tied")
    assert core.rows_equal(ok[:1], ref)[0] is False
    assert (
        core.cell_equal(3.0, "3")
        and core.cell_equal("13", 13)
        and core.cell_equal("1996-01-01", __import__("datetime").date(1996, 1, 1))
    )
    assert not core.cell_equal(None, "0") and core.cell_equal(None, None)


def test_q17_takes_the_specification_value_while_the_kit_file_is_off(tmp_path):
    for n in range(1, 23):
        (tmp_path / f"q{n}.out").write_text("c\n1\n")
    (tmp_path / "q17.out").write_text("avg_yearly                               \n348406.02\n")
    ans = tpch.answers(str(tmp_path))
    assert ans[17] == [["348406.05"]] and ans[1] == [["1"]]
    exact = 2438842.38 / 7  # the exact result on the SF1 data: 348406.0542857...
    assert core.rows_equal([(exact,)], ans[17])[0] is True
    assert (
        core.rows_equal([(exact,)], [["348406.02"]])[0] is False
    )  # the old comparison: the three engines were all `wrong`
    (tmp_path / "q17.out").write_text("avg_yearly\n348406.05\n")
    assert tpch.answers(str(tmp_path))[17] == [["348406.05"]]
    (tmp_path / "q17.out").write_text("avg_yearly\n1.00\n")
    with pytest.raises(ValueError):
        tpch.answers(str(tmp_path))


def test_the_reference_of_a_cell_takes_the_q17_override_from_the_kit_file_as_shipped(tmp_path):
    """#300: `cells.reference()` read the kit file directly, so q17 was compared with 348406.02 and ended `wrong` on three engines."""
    (tmp_path / "q17.out").write_text("avg_yearly                               \n348406.02\n")
    (tmp_path / "q6.out").write_text("revenue\n123141078.2283\n")
    ref, src = cells.reference(17, str(tmp_path), None)
    assert ref == [["348406.05"]] and src == "kit"
    assert core.rows_equal([(2438842.38 / 7,)], ref)[0] is True
    assert cells.reference(6, str(tmp_path), None)[0] == tpch.parse_answer_file("revenue\n123141078.2283\n")
    (tmp_path / "q17.out").write_text("avg_yearly\n1.00\n")
    with pytest.raises(ValueError):
        cells.reference(17, str(tmp_path), None)


# ---------------------------------------------------------------- statistics and verdicts


def test_bootstrap_is_seeded_and_stable():
    a = core.bootstrap_median([10, 11, 12, 13, 14, 15, 16])
    assert a == core.bootstrap_median([10, 11, 12, 13, 14, 15, 16]) and a[0] == 13 and a[1] <= 13 <= a[2]
    assert core.bootstrap_median([])[0] is None


def test_t_quantile_matches_tables():
    assert core.t_quantile(0.975, 4) == pytest.approx(2.7764, abs=1e-3)
    assert core.t_quantile(0.95, 10) == pytest.approx(1.8125, abs=1e-3)
    assert core.t_quantile(0.975, 1000) == pytest.approx(1.9623, abs=1e-3)


def _runs(values, metric="median_ms"):
    return [{"metrics": {metric: v}} for v in values]


def test_verdicts_follow_the_registered_order():
    rng = random.Random(5)
    solo = [100 * math.exp(rng.gauss(0, 0.005)) for _ in range(5)]
    cellmap = {"c": {"family": "f", "solo": _runs(solo)}}
    b = core.bounds(cellmap)["c"]
    assert b["index"] == core.BOUND_MIN  # a quiet cell sits on the 3 percent floor
    s_idx = [core.run_index(r["metrics"]) for r in _runs(solo)]
    same = [core.run_index(r["metrics"]) for r in _runs([x * 1.0 for x in solo])]
    assert core.verdict(same, s_idx, b["index"], 0, {})[0] == "PASS"
    slow = [core.run_index(r["metrics"]) for r in _runs([x * 1.2 for x in solo])]
    assert core.verdict(slow, s_idx, b["index"], 0, {})[0] == "FAIL"
    assert core.verdict(same, s_idx, 0.2, 0, {})[0] == "NOT-DECIDABLE"
    assert core.verdict(same[:3], s_idx, b["index"], 0, {})[0] == "UNDECIDED"
    assert core.verdict(same, s_idx, b["index"], 2, {})[0] == "FAIL"
    assert core.verdict(same, s_idx, b["index"], 1, {})[0] == "UNDECIDED"
    assert core.verdict(same, s_idx[:1], b["index"], 0, {})[0] == "UNDECIDED"


def test_a_throughput_index_has_its_sign_turned():
    assert core.run_index({"ops_per_s": 100.0}) == pytest.approx(-math.log(100.0))
    assert core.run_index({"median_ms": 5.0, "ops_per_s": 200.0}) == pytest.approx(
        (math.log(5.0) - math.log(200.0)) / 2
    )
    assert core.run_index({"median_ms": 0.0}) is None


def test_class_verdict_and_the_a_a_control():
    assert core.class_verdict(["PASS"] * 8 + ["UNDECIDED"] * 2) == "PASS"
    assert core.class_verdict(["PASS"] * 7 + ["FAIL"] * 3) == "FAIL"
    assert core.class_verdict(["PASS"] * 7 + ["UNDECIDED"] * 3) == "UNDECIDED"
    assert core.aa_control([1.0, 1.01, 0.99, 1.0, 1.005])["clean"]
    assert not core.aa_control([1.2, 1.25, 1.22, 1.3, 1.21])["clean"]
    assert not core.aa_control([1.0])["clean"]


# ---------------------------------------------------------------- the schedule


def _stats(n, seed=1, oltp_every=3):
    r = random.Random(seed)

    def cid(i):
        e = ("sqlite", "duckdb")[i % 2]
        return (
            f"{e}/table_oltp/tpch_small/w{i:02d}@bounded"
            if i % oltp_every == 0
            else f"{e}/table_olap/tpch_small/q{i:02d}@-"
        )

    return [
        {
            "id": cid(i),
            "rss": 100.0 + r.random(),
            "io_rate": r.random(),
            "cores": r.random(),
            "heat": r.random(),
            "wall": 0.2 + i * 0.1,
        }
        for i in range(n)
    ]


@pytest.mark.parametrize("n,seed", [(87, 1), (87, core.SEED), (50, 3), (25, 4)])
def test_schedule_holds_what_the_shared_queue_is_built_from(n, seed):
    s = core.build_schedule(_stats(n), seed)
    assert core.schedule_check(s) == []
    assert s == core.build_schedule(_stats(n), seed)  # the same seed gives the same schedule
    assert (
        "units" not in s and "drift_cells" not in s
    )  # no anchors, no drift checks: the pass is the queue (PREREG-vector-lane.md section 12)
    aa = s["aa"]
    assert aa["copy"] == aa["cell"] + core.AA_SUFFIX and aa["cell"] in s["needed"] and aa["copy"] in s["needed"]
    assert (
        set(s["needed"].values()) == {3} and len(s["needed"]) == n + 1
    )  # every cell needs 3 valid runs (5 for a cell whose first 3 spread, #689), the control cell is queued twice
    assert s["cells"][aa["cell"]]["wall"] == min(
        c["wall"] for k, c in s["cells"].items() if not k.endswith(core.AA_SUFFIX)
    )  # the cheapest cell


def _mixed(shift_copy=1.0, n=5, trend=1.0):
    rng = random.Random(4)
    rows = []
    t = 0.0
    for i in range(6):
        w = f"q{i:02d}"
        for j in range(n + 1):
            t += 1.0
            rows.append(
                _row(
                    w,
                    "parallel",
                    50.0 * (1 + i) * math.exp(rng.gauss(0, 0.004)) * trend**j,
                    t0=t,
                    engine_version="sqlite 3",
                )
            )
    for j in range(n):
        t += 1.0
        rows.append(
            dict(
                _row(
                    "q00",
                    "parallel",
                    50.0 * shift_copy * math.exp(rng.gauss(0, 0.004)),
                    t0=t,
                    engine_version="sqlite 3",
                ),
                aa_copy=True,
            )
        )
    return rows


def test_a_cell_is_read_by_its_first_five_valid_runs_and_has_no_verdict():
    v = analyze.verdicts(_mixed())
    assert set(v["cells"]) == {f"sqlite/table_olap/tpch_small/q{i:02d}@-" for i in range(6)}  # the copy is not a cell
    c = v["cells"]["sqlite/table_olap/tpch_small/q00@-"]
    assert (
        c["n"] == 5
        and c["n_valid"] == 6
        and not c["short"]
        and "verdict" not in c
        and c["median_ms"]["geomean"] == pytest.approx(50.0, rel=0.02)
    )
    q03 = sorted((r for r in _mixed() if r["workload"] == "q03"), key=lambda r: r["t0"])
    few = [r for r in _mixed() if r["workload"] != "q03"] + q03[
        :2
    ]  # q03 keeps 2 of its 6 runs: fewer than the 3 it owes
    assert analyze.verdicts(few)["cells"]["sqlite/table_olap/tpch_small/q03@-"]["short"]


def test_the_a_a_control_passes_for_equal_copies_and_fails_for_a_shifted_copy():
    v = analyze.verdicts(_mixed())
    assert (
        v["aa"]["cell"] == "sqlite/table_olap/tpch_small/q00@-"
        and v["aa"]["copy"].endswith(core.AA_SUFFIX)
        and v["aa"]["verdict"] == "PASS"
    )
    assert "A/A control of the pass" in analyze.table(v) and "PASS" in analyze.table(v)
    v = analyze.verdicts(_mixed(shift_copy=1.4))
    assert v["aa"]["verdict"] == "FAIL" and v["aa"]["ratio"] == pytest.approx(1.4, rel=0.05)
    assert analyze.verdicts([r for r in _mixed() if not r.get("aa_copy")])["aa"] is None


def test_invalid_filler_and_solo_runs_are_not_read():
    rows = _mixed()
    rows.append(_row("q00", "parallel", 9999.0, valid=False))
    rows.append(_row("q00", "parallel", 9999.0, role="filler"))
    rows.append(_row("q00", "solo", 9999.0))
    v = analyze.verdicts(rows)
    assert v["cells"]["sqlite/table_olap/tpch_small/q00@-"]["median_ms"]["geomean"] == pytest.approx(50.0, rel=0.02)


def test_a_cell_without_a_measured_peak_stays_solo():
    st = _stats(10)
    st[4]["rss"] = 0.0
    s = core.build_schedule(st, 7)
    assert (
        list(s["solo_only"]) == [st[4]["id"]] and st[4]["id"] not in s["needed"] and len(s["needed"]) == 10
    )  # nine cells and the A/A copy
    assert core.schedule_check(s) == []


def test_a_fallback_cap_queues_cells_without_a_peak_and_says_so():
    st = _stats(6)
    st[2]["rss"] = 0.0
    ids = [x["id"] for x in st] + ["x/lane/s/w@bounded", "y/lane/s/w@strict"]
    plain = core.plan_stats(st, ids, None)
    assert {x["id"] for x in plain} == {x["id"] for x in st} and all(x["peak_source"] == "solo" for x in plain)
    s0 = core.build_schedule(plain, 7)
    assert list(s0["solo_only"]) == [st[2]["id"]]
    capped = core.plan_stats(st, ids, 24)
    s = core.build_schedule(capped, 7)
    assert (
        s["solo_only"] == {}
        and s["peaks_mb"][st[2]["id"]] == 24 * 1024
        and s["peaks_mb"]["x/lane/s/w@bounded"] == 24 * 1024
    )
    assert "y/lane/s/w@strict" in s["needed"]  # a check cell goes into the pass like the others (#878)
    assert (
        s["peak_source"][st[2]["id"]] == "cap"
        and s["peak_source"]["x/lane/s/w@bounded"] == "cap"
        and s["peak_source"][st[0]["id"]] == "solo"
    )
    assert s["aa"]["copy"] in s["needed"] and s["aa"]["cell"] not in (
        "x/lane/s/w@bounded",
    )  # a cell with no solo wall time is never the control
    assert core.schedule_check(s) == []


def test_solo_stats_peak_is_the_largest_run_not_the_median():
    rows = [
        {
            "mode": "solo",
            "role": "data",
            "valid": True,
            "backend": "b",
            "lane": "table_olap",
            "scale": "s",
            "workload": "w",
            "durability_class": None,
            "outcome": "answered",
            "metrics": {"median_ms": 1.0},
            "wall_s": 1.0,
            "maxrss_mib": m,
            "server_mem_peak_mib": sv,
            "cpu_s": 1.0,
        }
        for m, sv in ((100.0, 50.0), (110.0, 40.0), (90.0, 300.0))
    ]
    assert analyze.solo_stats(rows)[0]["rss"] == 390.0


def test_classes_take_the_top_fifth_in_the_registered_order():
    st = [{"id": f"c{i}", "rss": 100 - i, "io_rate": i, "cores": 0.0, "heat": 0.0, "wall": 1.0} for i in range(10)]
    cls = core.assign_classes(st)
    assert cls["c0"] == "memory" and cls["c1"] == "memory" and cls["c9"] == "disk" and cls["c8"] == "disk"


# ---------------------------------------------------------------- query texts

Q1 = "select l_returnflag from lineitem where l_shipdate <= date '1998-12-01' - interval '90' day (3);\n"
Q10 = "select 1 from orders where o_orderdate >= date '1993-10-01' and o_orderdate < date '1993-10-01' + interval '3' month;"
Q6 = "select 1 from lineitem where l_discount between .06 - 0.01 and .06 + 0.01 and l_quantity < 24;"


def test_rewrites_are_mechanical_and_named():
    one = tpch.apply_form([Q1], "interval-precision")[0]
    assert "(3)" not in one and "interval '90' day" in one
    folded = tpch.apply_form([Q1], "interval-precision+fold-date-arith")[0]
    assert "'1998-09-02'" in folded and "interval" not in folded and "date '" not in folded
    assert "o_orderdate < '1994-01-01'" in tpch.apply_form([Q10], "fold-date-arith")[0]
    lit = tpch.apply_form([Q6], "fold-literal-arith")[0]
    assert "between 0.05 and 0.07" in lit
    assert tpch.apply_form([Q6], "suite") == [Q6]
    assert tpch.chain(["a", "b"]) == ["suite", "a", "a+b"]
    sub = tpch.apply_form(
        ["select substring(c_phone from 1 for 2), extract(year from o_orderdate) from t"], "extract-substring"
    )[0]
    assert "substr(c_phone, 1, 2)" in sub and "strftime('%Y', o_orderdate)" in sub


Q13 = (
    "select c_count, count(*) as custdist from (select c_custkey, count(o_orderkey) from customer left outer join orders on "
    "c_custkey = o_custkey and o_comment not like '%special%requests%' group by c_custkey) as c_orders (c_custkey, c_count) "
    "group by c_count order by custdist desc, c_count desc;"
)


def test_derived_column_names_move_inside_and_run_on_sqlite():
    import sqlite3

    out = tpch.apply_form([Q13], "derived-column-names")[0]
    assert "as c_orders (" not in out and "c_custkey as c_custkey, count(o_orderkey) as c_count from customer" in out
    assert tpch.apply_form([Q13], "suite") == [Q13]
    assert tpch.apply_form(["select 1 from (select 2 as a) as t"], "derived-column-names") == [
        "select 1 from (select 2 as a) as t"
    ]
    con = sqlite3.connect(":memory:")
    con.executescript(
        "create table customer(c_custkey int); create table orders(o_orderkey int, o_custkey int, o_comment text);"
        "insert into customer values (1),(2),(3);"
        "insert into orders values (10,1,'a'),(11,1,'b'),(12,2,'special requests'),(13,2,'c');"
    )
    with __import__("pytest").raises(sqlite3.OperationalError):
        con.execute(Q13.rstrip(";"))
    assert sorted(con.execute(out.rstrip(";")).fetchall()) == [(0, 1), (1, 1), (2, 1)]
    nested = "select * from (select a, max(b) from (select x as a, y as b from t) as u (a, b) group by a) as v (p, q)"
    assert tpch.apply_form([nested], "derived-column-names")[0] == (
        "select * from (select a as p, max(b) as q from (select x as a, y as b from t) as u group by a) as v"
    )


def test_add_interval_clamps_nothing_and_crosses_years():
    import datetime

    assert tpch._add_interval(datetime.date(1993, 10, 1), 3, "month", 1) == datetime.date(1994, 1, 1)
    assert tpch._add_interval(datetime.date(1998, 12, 1), 90, "day", -1) == datetime.date(1998, 9, 2)
    assert tpch._add_interval(datetime.date(1994, 1, 1), 1, "year", 1) == datetime.date(1995, 1, 1)


def test_qgen_files_become_statements_with_the_limit_step(tmp_path):
    for n in range(1, 23):
        body = "-- using default substitutions\n\nselect 1\nfrom t\norder by 1;\n"
        tail = "where rownum <= 100;\n" if n == 2 else "where rownum <= -1;\n"
        if n == 15:
            body = "create view v as select 1;\nselect * from v;\ndrop view v;\n"
        (tmp_path / f"q{n}.sql").write_text(body + tail)
    qs = tpch.load_queries(str(tmp_path))
    assert qs[2]["stmts"][-1].endswith("limit 100") and qs[2]["limit"] == 100
    assert qs[1]["limit"] is None and "rownum" not in qs[1]["stmts"][0]
    assert len(qs[15]["stmts"]) == 3 and qs[15]["stmts"][0].startswith("create view")


def test_tables_have_the_standard_column_counts_and_indexes_name_real_columns():
    assert {t: len(c) for t, c in tpch.TABLES.items()} == {
        "region": 3,
        "nation": 4,
        "supplier": 7,
        "customer": 8,
        "part": 9,
        "partsupp": 5,
        "orders": 9,
        "lineitem": 16,
    }
    for t, cols, _ in tpch.INDEXES:
        names = {c for c, _ in tpch.TABLES[t]}
        assert set(cols) <= names
    assert len({tpch.index_name(*i) for i in tpch.INDEXES}) == len(tpch.INDEXES)


# ---------------------------------------------------------------- driver judgement


def test_overlap_and_validity_rules():
    ctx = {}
    base = {
        "outcome": "answered",
        "settings_ok": True,
        "foreign_cores_mean": 0.1,
        "foreign_containers": 0,
        "t0": 100.0,
        "t1": 200.0,
    }
    assert driver.judge(dict(base), ctx) is None
    assert "foreign CPU" in driver.judge(dict(base, foreign_cores_mean=0.7), ctx)
    assert driver.judge(dict(base, foreign_containers=1), ctx) == "foreign container"
    assert driver.judge(dict(base, settings_ok=False), ctx) == "settings differ"
    assert driver.judge(dict(base, outcome="error"), ctx) == "errored"
    assert driver.judge(dict(base, invalid_reason="no row"), ctx) == "no row"
    assert driver.judge(dict(base, outcome="over cap"), ctx) is None  # a run at the cap is a result
    # an OLTP run with no throughput (non-positive wall) is invalid, so the run-count rule reads the next valid run (#737)
    assert driver.judge(dict(base, metrics={"median_ms": 1.0, "ops_per_s": None}), ctx) == "no ops_per_s"
    assert driver.judge(dict(base, metrics={"median_ms": 1.0, "ops_per_s": 5.0}), ctx) is None
    assert (
        driver.judge(dict(base, metrics={"median_ms": 1.0}), ctx) is None
    )  # a cell with no throughput metric is unaffected


# ---------------------------------------------------------------- analysis


def _row(cell, mode, value, role="data", **kw):
    r = {
        "backend": "sqlite",
        "lane": "table_olap",
        "scale": "tpch_small",
        "workload": cell,
        "durability_class": "-",
        "mode": mode,
        "role": role,
        "valid": True,
        "outcome": "answered",
        "metrics": {"median_ms": value},
    }
    r.update(kw)
    return r


def test_an_oltp_cell_is_decided_by_the_interval_of_its_ratio():
    rng = random.Random(2)

    def idx(mu, sd, n):
        return [mu + rng.gauss(0, sd) for _ in range(n)]

    assert (
        core.verdict_oltp(idx(0.0, 0.05, 20), idx(0.0, 0.05, 20), 0)[0] == "PASS"
    )  # noisy, but 20 runs narrow the interval
    assert (
        core.verdict_oltp(idx(0.0, 0.05, 5), idx(0.0, 0.05, 5), 0)[0] == "NOT-DECIDABLE"
    )  # the same noise at n=5 does not
    assert core.verdict_oltp(idx(0.3, 0.05, 20), idx(0.0, 0.05, 20), 0)[0] == "FAIL"
    assert (
        core.verdict_oltp(idx(0.3, 0.05, 5), idx(0.0, 0.05, 5), 0)[0] == "FAIL"
    )  # wholly outside decides even a wide interval
    assert core.verdict_oltp(idx(0.0, 0.05, 20), idx(0.0, 0.05, 20), 2)[0] == "FAIL"
    assert core.verdict_oltp(idx(0.0, 0.05, 3), idx(0.0, 0.05, 20), 0)[0] == "UNDECIDED"


def test_foreign_top_names_the_processes_outside_the_claim_only():
    before = {1: ("dockerd", 100, 15), 2: ("python", 100, 3), 3: ("sshd", 10, 14)}
    after = {1: ("dockerd", 180, 15), 2: ("python", 900, 3), 3: ("sshd", 40, 14), 4: ("docker", 20, 16)}
    top = cells.top_foreign(before, after, {0, 1, 2, 3, 4, 5}, 100, 1.0)
    assert top == [
        ["dockerd", 0.8],
        ["sshd", 0.3],
        ["docker", 0.2],
    ]  # python ran on a claimed cpu: not foreign; a new process counts from zero
    assert cells.top_foreign(before, before, {0}, 100, 1.0) == []
    got = cells._proc_busy()
    assert os.getpid() in got and got[os.getpid()][1] >= 0


# ---------------------------------------------------------------- SQLite end to end (tiny data, no docker)


def _tiny_data(root):
    os.makedirs(root, exist_ok=True)
    gen = {
        "region": [(0, "AFRICA", "c")],
        "nation": [(0, "ALGERIA", 0, "c")],
        "supplier": [(1, "S1", "a", 0, "p", "10.00", "c")],
        "customer": [(c, f"C{c}", "a", 0, "p", "100.00", "BUILDING", "c") for c in range(1, 6)],
        "part": [(1, "n", "m", "b", "t", 1, "c", "1.00", "c")],
        "partsupp": [(1, 1, 5, "1.00", "c")],
        "orders": [
            (o, (o % 5) + 1, "O", "10.00", "1996-01-01", "1-URGENT", "k", 0, "c")
            for o in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
        ],
        "lineitem": [
            (
                o,
                1,
                1,
                1,
                "1.00",
                "10.00",
                "0.05",
                "0.01",
                "N",
                "O",
                "1996-01-02",
                "1996-01-03",
                "1996-01-04",
                "x",
                "AIR",
                "c",
            )
            for o in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
        ],
    }
    for t, rows in gen.items():
        with open(os.path.join(root, f"{t}.tbl"), "w") as fh:
            for r in rows:
                fh.write("|".join(str(x) for x in r) + "|\n")


def _ws():
    def ordr(k):
        return [str(k), "1", "O", "10.00", "1997-01-01", "1-URGENT", "k", "0", "c"]

    def line(k, n=1):
        return [
            str(k),
            "1",
            "1",
            str(n),
            "1.00",
            "10.00",
            "0.05",
            "0.01",
            "N",
            "O",
            "1997-01-02",
            "1997-01-03",
            "1997-01-04",
            "x",
            "AIR",
            "c",
        ]

    return {
        "point_read": ([1], [2, 3, 4]),
        "update": ([1], [2, 3]),
        "read_modify_write": ([5], [6, 7]),
        "insert": ([ordr(100)], [ordr(101), ordr(102)]),
        "delete": ([8], [9, 10]),
        "tpch_rf1": [(ordr(200), [line(200), line(200, 2)]), (ordr(201), [line(201)])],
        "tpch_rf2": [1, 2],
    }


@pytest.fixture()
def sqlite_engine(tmp_path):
    _tiny_data(str(tmp_path / "d"))
    eng = engines.SQLiteEngine()
    info = eng.load(str(tmp_path / "d"), str(tmp_path / "store"))
    assert info["rows"]["lineitem"] == 10 and info["rows"]["customer"] == 5
    assert "executemany" in info["ingest_path"]
    return eng, str(tmp_path / "store"), str(tmp_path / "run")


@pytest.mark.parametrize(
    "workload", ["point_read", "insert", "update", "delete", "read_modify_write", "tpch_rf1", "tpch_rf2"]
)
def test_every_oltp_cell_checks_its_own_state_on_sqlite(sqlite_engine, workload):
    eng, store, run = sqlite_engine
    cell = {
        "backend": "sqlite",
        "lane": cells.LANE_OLTP,
        "scale": "t",
        "workload": workload,
        "durability_class": "bounded",
    }
    eng.open(store, run, cells.is_write(cell))
    row = cells.run_oltp(eng, cell, _ws(), dict(cell))
    eng.close()
    assert row["answer_ok"] is True, row
    assert row["metrics"]
    if workload not in ("tpch_rf1", "tpch_rf2"):
        assert row["ops_per_s"] > 0 and row["ops"] == len(_ws()[workload][1])


def test_a_failure_in_the_middle_of_read_modify_write_leaves_no_partial_write_on_sqlite(sqlite_engine):
    """#547: the check the adapter jobs run (`table_cli.py txncheck`) on an engine whose transaction is known to work. The first write has been sent when the second fails."""
    eng, store, run = sqlite_engine
    eng.open(store, run, True)
    got = cells.rollback_check(eng, _ws())
    eng.close()
    assert got["status"] == "ok" and got["writes_sent"] == 2 and got["before"] == got["after"], got


def test_the_rollback_check_sees_a_class_that_does_not_roll_back(sqlite_engine):
    """The control of the check: the same engine with a rollback that does nothing leaves the first write behind, and the check says so."""
    eng, store, run = sqlite_engine
    eng.open(store, run, True)
    eng.rollback = lambda: eng.commit()  # a class that keeps what was written
    got = cells.rollback_check(eng, _ws())
    eng.close()
    assert got["status"] == "error" and "partial write" in got["error"], got


def test_the_rollback_check_fails_when_the_rollback_request_fails(sqlite_engine):
    """A rollback that raises must not pass the check: the state reads after it may not see the open transaction's write (#547 review)."""
    eng, store, run = sqlite_engine
    eng.open(store, run, True)
    real = eng.rollback

    def broken():
        real()
        raise RuntimeError("abort request failed")

    eng.rollback = broken
    got = cells.rollback_check(eng, _ws())
    eng.close()
    assert (
        got["status"] == "error"
        and "rollback request failed" in got["error"]
        and "abort request failed" in got["error"]
    ), got


def test_a_class_without_a_transaction_is_not_rolled_back():
    """CrateDB and Elasticsearch say `has_txn = False`: a failure goes on as it is, and `rollback` is not called on an engine that has none."""
    calls = []

    class NoTxn(engines.Engine):
        name = "notxn"
        has_txn = False

        def begin(self):
            calls.append("begin")

        def commit(self):
            calls.append("commit")

        def rollback(self):
            calls.append("rollback")

    with pytest.raises(RuntimeError):
        with cells.transaction(NoTxn()):
            raise RuntimeError("boom")
    assert calls == ["begin"]


def test_a_wrong_state_is_reported_wrong(sqlite_engine):
    eng, store, run = sqlite_engine
    cell = {
        "backend": "sqlite",
        "lane": cells.LANE_OLTP,
        "scale": "t",
        "workload": "update",
        "durability_class": "bounded",
    }
    eng.open(store, run, True)
    real = eng.exec
    eng.exec = lambda sql, params=(): (
        None if sql.startswith("UPDATE customer") else real(sql, params)
    )  # a write that does nothing
    row = cells.run_oltp(eng, cell, _ws(), dict(cell))
    eng.close()
    assert row["answer_ok"] is False


def test_read_runs_leave_the_store_untouched_and_write_runs_work_on_a_copy(sqlite_engine, tmp_path):
    eng, store, run = sqlite_engine
    before = core.sha256_file(os.path.join(store, "tpch.sqlite"))
    cell = {
        "backend": "sqlite",
        "lane": cells.LANE_OLTP,
        "scale": "t",
        "workload": "delete",
        "durability_class": "bounded",
    }
    eng2 = engines.SQLiteEngine(durability="bounded")
    eng2.open(store, run, True)
    assert eng2.settings()["synchronous"] == "NORMAL" and eng2.settings_ok()[0]
    cells.run_oltp(eng2, cell, _ws(), dict(cell))
    eng2.close()
    assert core.sha256_file(os.path.join(store, "tpch.sqlite")) == before


def test_execute_writes_one_row_with_the_covariates(sqlite_engine):
    eng, store, run = sqlite_engine
    cell = {"backend": "sqlite", "lane": cells.LANE_OLAP, "scale": "t", "workload": "q06", "durability_class": "-"}
    queries = {
        6: {
            "stmts": [
                "select sum(l_extendedprice * l_discount) as revenue from lineitem where l_shipdate >= date '1994-01-01' and l_discount between .06 - 0.01 and .06 + 0.01"
            ],
            "limit": None,
        }
    }
    forms = {"q06": {"form": "interval-precision+fold-date-arith+fold-literal-arith", "outcome": "rewrite"}}
    got = []
    cells.execute(cell, eng, store, run, forms, queries, {}, None, None, "0", lambda row, hard: got.append(row))
    row = got[0]
    assert row["outcome"] == "rewrite" or row["outcome"] == "wrong"  # no reference at all here: answer_ok is None
    assert (
        row["engine_version"].startswith("sqlite ") and row["iters"] == core.W_TIMED and row["metrics"]["median_ms"] > 0
    )
    assert {"wall_s", "cpu_s", "maxrss_mib", "foreign_cores_mean", "claim_cpus", "harness", "cold_ms"} <= set(row)


def test_a_form_that_errors_is_a_result_with_its_error_text(sqlite_engine):
    eng, store, run = sqlite_engine
    cell = {"backend": "sqlite", "lane": cells.LANE_OLAP, "scale": "t", "workload": "q01", "durability_class": "-"}
    queries = {1: {"stmts": ["select from from lineitem"], "limit": None}}
    got = []
    cells.execute(
        cell,
        eng,
        store,
        run,
        {"q01": {"form": "suite", "outcome": "answered"}},
        queries,
        {},
        None,
        None,
        "0",
        lambda row, hard: got.append(row),
    )
    assert got[0]["outcome"] == "cannot express" and "syntax" in got[0]["error"].lower() and got[0]["metrics"] == {}


def test_a_cell_without_a_form_is_a_row_with_what_was_tried(sqlite_engine):
    eng, store, run = sqlite_engine
    cell = {"backend": "sqlite", "lane": cells.LANE_OLAP, "scale": "t", "workload": "q02", "durability_class": "-"}
    got = []
    forms = {"q02": {"outcome": "cannot express", "error": "no JOIN", "tried": [{"form": "suite", "status": "error"}]}}
    cells.execute(cell, eng, store, run, forms, {}, {}, None, None, "0", lambda row, hard: got.append(row))
    assert got[0]["outcome"] == "cannot express" and got[0]["tried"] and got[0]["error"] == "no JOIN"


def test_workset_is_seeded_and_shaped(tmp_path):
    d, u = tmp_path / "data", tmp_path / "updates"
    d.mkdir()
    u.mkdir()
    (d / "orders.tbl").write_text("".join(f"{k}|1|O|1.00|1996-01-01|x|y|0|c|\n" for k in range(1, 3001, 2)))
    (d / "customer.tbl").write_text("".join(f"{k}|n|a|0|p|1.00|b|c|\n" for k in range(1, 1501)))
    for n in (1, 2):
        (u / f"orders.tbl.u{n}").write_text(
            "".join(f"{100000 + n * 10 + k}|1|O|1.00|1997-01-01|x|y|0|c|\n" for k in range(30))
        )
        (u / f"lineitem.tbl.u{n}").write_text(
            "".join(
                f"{100000 + n * 10 + k}|1|1|1|1.00|1.00|0.05|0.01|N|O|1997-01-01|1997-01-01|1997-01-01|x|AIR|c|\n"
                for k in range(30)
            )
        )
        (u / f"delete.{n}").write_text("".join(f"{k}|\n" for k in range(1, 41, 2)))
    a, b = tpch.workset(str(d), str(u)), tpch.workset(str(d), str(u))
    assert a == b
    for k in ("point_read", "update", "read_modify_write", "insert", "delete"):
        warm, timed = a[k]
        assert warm and timed and not set(map(str, warm)) & set(map(str, timed))
    assert len(a["point_read"][1]) == 1000 and len(a["point_read"][0]) == 100
    assert len(a["tpch_rf1"]) == 30 and a["tpch_rf1"][0][1] and len(a["tpch_rf2"]) == 20


# ---------------------------------------------------------------- the guide's commands parse


def _cli():
    import importlib.util

    spec = importlib.util.spec_from_file_location("tl_cli", os.path.join(TL, "table_cli.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_command_of_the_guide_section_parses_with_the_real_parser():
    import shlex

    guide = open(os.path.join(HERE, "..", "docs", "reproduce-next.md"), encoding="utf-8").read()
    sec = guide.split("### table_lanes: the table lanes")[1].split("\n### ")[0]
    study = re.search(r'^STUDY="([^"]+)"', sec, re.M).group(1)
    cmds = [ln for ln in sec.splitlines() if "$TL " in ln]
    assert len(cmds) >= 6
    cli = _cli()
    seen = set()
    for ln in cmds:
        for part in re.findall(r"\$TL (.+?)(?:;|\s+#|$)", ln):
            text = part.replace("$ARGS", "--data-root /d --work /w").replace("$STUDY", study).replace("$b", "sqlite")
            a = cli.parser().parse_args(shlex.split(text))
            seen.add(a.cmd)
    assert {"check-data", "prepare", "load", "qualify", "solo", "plan", "parallel", "analyze"} <= seen
    assert "smoke.sh" in sec and os.path.isfile(os.path.join(TL, "smoke.sh"))


def test_smoke_script_parses_and_stays_on_the_cpus_it_is_given():
    import subprocess

    path = os.path.join(TL, "smoke.sh")
    assert subprocess.run(["bash", "-n", path]).returncode == 0
    text = open(path).read()
    assert 'taskset -c "$CPUS"' in text and "nice -n 19" in text and "--allow-foreign" in text


def test_arcadedb_runs_a_bare_statement_in_its_own_transaction():
    class Db:
        def __init__(self):
            self.calls = []

        def begin(self):
            self.calls.append("begin")

        def commit(self):
            self.calls.append("commit")

        def rollback(self):
            self.calls.append("rollback")

        def command(self, lang, sql, *p):
            self.calls.append(sql)
            if sql == "BOOM":
                raise RuntimeError("x")

    e = engines.ArcadeEngine()
    e.db = Db()
    e.exec("UPDATE t SET a = 1")
    assert e.db.calls == ["begin", "UPDATE t SET a = 1", "commit"]
    e.db.calls.clear()
    e.exec("BEGIN")
    e.exec("UPDATE t SET a = 2")
    e.exec("COMMIT")
    assert e.db.calls == ["begin", "UPDATE t SET a = 2", "commit"]
    e.db.calls.clear()
    with pytest.raises(RuntimeError):
        e.exec("BOOM")
    assert e.db.calls == ["begin", "BOOM", "rollback"]


def test_the_claim_script_has_the_phases_the_guide_and_the_queue_use():
    import subprocess

    path = os.path.join(TL, "run_ab.sh")
    assert subprocess.run(["bash", "-n", path]).returncode == 0 and os.access(path, os.X_OK)
    text = open(path).read()
    for phase in ("check)", "load)", "qualify)", "solo)", "reuse)", "par)"):
        assert phase in text, phase
    assert "psycopg[binary]==" in text and "HUMEM_HOST_CPUS" in text and "--run-name" in text


def _run_qualify(tmp_path, exits):
    """`run_ab.sh` OUT=qualify for one engine, with a `uv` that ends with the given codes one after the other; (exit code, starts)."""
    import subprocess

    uv = tmp_path / "bin" / "uv"
    uv.parent.mkdir()
    log = tmp_path / "starts"
    log.write_text("")
    uv.write_text(
        f'#!/usr/bin/env bash\necho x >> "{log}"\nn=$(wc -l < "{log}")\ncodes=({" ".join(map(str, exits))})\nexit "${{codes[$((n - 1))]:-{exits[-1]}}}"\n'
    )
    uv.chmod(0o755)
    env = dict(
        os.environ,
        PATH=f"{uv.parent}:{os.environ['PATH']}",
        OUT="qualify",
        TL_DATA=str(tmp_path),
        TL_WORK=str(tmp_path / "work"),
        TL_RUN="26.12",
        TL_BACKENDS="surrealdb_embedded",
    )
    r = subprocess.run(["bash", os.path.join(TL, "run_ab.sh")], env=env, capture_output=True, text=True)
    return r.returncode, len(log.read_text().split())


def _qualify(tmp_path, monkeypatch, cap_s, script, want=0, cname=None, backend="fake", right=lambda n, full: True):
    """`cmd_qualify` with an engine whose queries are `script(n)`; every other query is on file already. Returns the forms file after the call."""
    import types

    import table_cli

    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    fpath = work / f"forms_{backend}.json"
    fpath.write_text(json.dumps({f"q{n:02d}": {"outcome": "answered"} for n in range(1, 23) if n not in (9, 10)}))

    class Eng:
        query_no = None

        def open(self, *a):
            pass

        close = open

        def forms(self):
            return ["f"]

        def script(self, stmts):
            return script(self.query_no)

        def is_syntax_error(self, e):
            return False

    Eng.cname = cname
    monkeypatch.setattr(table_cli, "manifest_for", lambda a: (None, None))
    monkeypatch.setattr(table_cli, "make_engine", lambda *a, **k: Eng())
    monkeypatch.setattr(table_cli.tpch, "load_queries", lambda d: {n: {"stmts": []} for n in range(1, 23)})
    monkeypatch.setattr(table_cli.tpch, "apply_form", lambda stmts, form: stmts)
    monkeypatch.setattr(table_cli.cells, "reference", lambda n, a, r: ([], "kit"))
    monkeypatch.setattr(table_cli.cells, "check_answer", lambda rows, ref, n=None, full=None: (right(n, full), ""))
    monkeypatch.setattr(table_cli.core, "CAP_S", cap_s)
    a = types.SimpleNamespace(backend=backend, data_root=str(tmp_path), work=str(work))
    assert table_cli.cmd_qualify(a) == want
    assert sorted(x.name for x in work.iterdir() if "cap" in x.name or x.suffix == ".tmp") == []
    return json.loads(fpath.read_text())


def test_an_answer_of_duckdb_that_fails_the_official_file_never_becomes_a_reference(tmp_path, monkeypatch):
    (tmp_path / "work" / "ref").mkdir(parents=True)
    for n in (9, 10):
        (tmp_path / "work" / "ref" / f"q{n}.json").write_text('[["an answer that an older version kept"]]')
    forms = _qualify(
        tmp_path, monkeypatch, 5, lambda n: [[n]], backend="duckdb", right=lambda n, full: n == 10 and full is None
    )
    assert forms["q09"]["outcome"] == "wrong" and forms["q10"]["form"] == "f"
    assert [p.name for p in (tmp_path / "work" / "ref").iterdir()] == ["q10.json"]
    assert (tmp_path / "work" / "ref" / "q10.json").read_text() == '[["10"]]'


def test_a_query_that_never_gives_the_interpreter_back_is_ended_from_outside(tmp_path, monkeypatch):
    import ctypes
    import time

    import table_cli

    # the call holds the interpreter for a minute: no thread of that process can run, so only the parent can end it
    libc = ctypes.PyDLL(None)
    monkeypatch.setattr(table_cli.core, "CAP_GRACE_S", 0.3)
    t = time.monotonic()
    forms = _qualify(
        tmp_path, monkeypatch, 0.2, lambda n: libc.sleep(60) and [] if n == 9 else [], want=table_cli.OVER_CAP_EXIT
    )
    assert time.monotonic() - t < 20
    assert forms["q09"]["outcome"] == "over cap" and forms["q09"]["tried"] == [{"form": "f", "status": "over cap"}]
    assert "q10" not in forms  # the next start goes on with it


def test_a_query_that_ended_just_before_the_kill_is_not_written_as_over_the_cap(tmp_path, monkeypatch):
    import types

    import table_cli

    a = types.SimpleNamespace(backend="fake", work=str(tmp_path))
    path = str(tmp_path / "x.cap")
    slot = table_cli.core.CapSlot(path, create=True)  # no deadline stands
    (tmp_path / "x.cap.extra").write_text(json.dumps({"key": "q09", "form": {}, "cname": "c1", "run_vol": "v1"}))
    gone = []
    monkeypatch.setattr(table_cli, "_remove_server_detached", lambda e: gone.append((e.cname, e.run_vol)))
    assert table_cli._record_killed(a, slot, path) == table_cli.OVER_CAP_EXIT
    assert not (tmp_path / "forms_fake.json").exists()
    assert gone == [("c1", "v1")]  # the ended child could not remove its server


def test_a_check_that_dies_of_a_signal_is_a_failure(tmp_path, monkeypatch):
    import os
    import signal

    _qualify(tmp_path, monkeypatch, 5, lambda n: os.kill(os.getpid(), signal.SIGKILL), want=137)


def test_a_query_that_holds_the_interpreter_past_the_cap_is_over_the_cap_and_the_next_query_runs(tmp_path, monkeypatch):
    import ctypes

    import table_cli

    # a timer that never gets to run: the engine holds the interpreter for the whole call (PyDLL keeps the lock), as SurrealDB embedded does
    libc = ctypes.PyDLL(None)
    monkeypatch.setattr(table_cli.CapTimer, "_fire", lambda self: None)
    forms = _qualify(tmp_path, monkeypatch, 0.2, lambda n: libc.usleep(400_000) and [] if n == 9 else [])
    assert forms["q09"]["outcome"] == "over cap" and forms["q09"]["tried"] == [{"form": "f", "status": "over cap"}]
    assert forms["q10"]["outcome"] == "rewrite"


def test_only_one_side_of_the_cap_decides():
    import threading

    import table_cli

    fired = []
    cap = table_cli.CapTimer(30, lambda: fired.append(1))
    assert cap.done() is False
    cap._fire()  # the timer wakes late: the query has the decision
    assert not fired
    late = table_cli.CapTimer(30, lambda: fired.append(1))
    late._fire()  # the timer has the decision: done() must not return
    t = threading.Thread(target=late.done, daemon=True)
    t.start()
    t.join(0.3)
    assert fired == [1] and t.is_alive()


def test_a_cap_that_cannot_write_its_result_ends_the_process_as_a_failure():
    import subprocess

    code = (
        "import sys, time; sys.path.insert(0, sys.argv[1]); import table_cli\n"
        "def on_cap(): raise OSError('disk full')\n"
        "cap = table_cli.CapTimer(0.1, on_cap); time.sleep(0.5); cap.done()"
    )
    r = subprocess.run([sys.executable, "-c", code, TL], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "disk full" in r.stderr


def test_the_server_of_a_query_over_the_cap_is_removed_without_waiting_for_docker(tmp_path, monkeypatch):
    import time
    import types

    import table_cli

    log = tmp_path / "calls"
    docker = tmp_path / "docker"
    docker.write_text(f'#!/usr/bin/env bash\nsleep 1\necho "$@" >> "{log}"\n')
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    t = time.monotonic()
    table_cli._remove_server_detached(types.SimpleNamespace(cname="c1", run_vol="v1"))
    table_cli._remove_server_detached(types.SimpleNamespace())  # an embedded engine has neither
    assert time.monotonic() - t < 0.9
    while time.monotonic() - t < 20 and not (log.exists() and len(log.read_text().splitlines()) == 2):
        time.sleep(0.05)
    assert log.read_text().splitlines() == ["rm -f -v c1", "volume rm -f v1"]


def test_qualify_goes_on_after_a_query_over_the_cap_and_stops_at_any_other_failure(tmp_path):
    for i, (exits, want) in enumerate([([3, 3, 0], (0, 3)), ([3, 1], (1, 2)), ([0], (0, 1)), ([3], (3, 23))]):
        d = tmp_path / str(i)
        d.mkdir()
        assert _run_qualify(d, exits) == want, exits


# ---------------------------------------------------------------- the parallel pass is one shared queue (#378)


class _FakeClock:
    def __init__(self):
        self.now = 1000.0
        self.procs = []

    def time(self):
        return self.now

    def sleep(self, dt):
        self.now += dt


def _fake_children(monkeypatch, clock, durations, row_walls=False):
    class FakeProc:
        def __init__(self, cmd, stdout=None, stderr=None, env=None):
            cell = json.loads(cmd[cmd.index("--cell-json") + 1])
            self.cmd, self.cpus = cmd, cmd[cmd.index("--cpus") + 1]
            self.start, self.end, self.returncode = clock.now, None, None
            self.dur = durations[cell["query"]]
            wall = {"wall_s": self.dur} if row_walls else {}  # the real cell child reports its own wall time
            stdout.write("ROW " + json.dumps(dict(cell, outcome="answered", metrics={"median_ms": 1.0}, **wall)) + "\n")
            stdout.flush()
            clock.procs.append(self)

        def poll(self):
            if self.end is None and clock.now >= self.start + self.dur:
                self.end, self.returncode = self.start + self.dur, 0
            return self.returncode

        def terminate(self):
            if self.end is None:
                self.end, self.returncode = clock.now, -15

        def wait(self, timeout=None):
            return self.returncode

        kill = terminate

    monkeypatch.setattr(driver, "time", clock)
    monkeypatch.setattr(driver.subprocess, "Popen", FakeProc)
    monkeypatch.setattr(driver, "_docker", lambda *a: [])
    monkeypatch.setattr(driver, "_docker_lines", lambda *a: [])
    monkeypatch.setattr(driver, "temp_gate", lambda *a, **k: (True, None))


def _queue_study(tmp_path, n_cells=8):
    def mk(q):
        return {
            "backend": "duckdb",
            "lane": "table_olap",
            "scale": "tpch_small",
            "workload": q,
            "query": q,
            "durability_class": "-",
        }

    cs = [mk(f"q{i:02d}") for i in range(n_cells)]
    st = [
        {"id": core.cell_id(c), "rss": 200.0, "io_rate": float(i), "cores": 1.0, "heat": 1.0, "wall": 0.5}
        for i, c in enumerate(cs)
    ]
    sched = core.build_schedule(st)
    ctx = {
        "work": str(tmp_path),
        "data_root": str(tmp_path),
        "mem_gb": 1,
        "solo_cpus": "0-11",
        "claim_cpus": "0-11",
        "nice": None,
        "run_name": "t",
        "queue": {"budget_gb": 56, "margin_mb": 100},
        "no_cgroup": True,
    }
    os.environ["HUMEM_HOST_CPUS"] = "0-5"  # 3 workers; the _host fixture restores it
    return ctx, sched, cs


def test_parallel_pass_without_the_workers_config_refuses_to_start(tmp_path, monkeypatch):
    ctx, sched, cs = _queue_study(tmp_path)
    ctx["queue"] = {"budget_gb": None, "margin_mb": 100}
    with pytest.raises(SystemExit, match="no default"):
        driver.parallel_pass(ctx, sched, cs, log=lambda *_: None)
    assert not os.path.exists(tmp_path / "rows.jsonl")


def test_parallel_pass_runs_the_shared_queue_on_equal_workers(tmp_path, monkeypatch):
    clock = _FakeClock()
    ctx, sched, cs = _queue_study(tmp_path)
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(cs)})
    driver.parallel_pass(ctx, sched, cs, log=lambda *_: None)
    rows = core.read_rows(str(tmp_path / "rows.jsonl"))
    par = [r for r in rows if r["mode"] == "parallel"]
    q = json.load(open(tmp_path / "queue.json"))
    assert (
        len(q["jobs"]) == 9 * 4
        and (q["config"]["slots"], q["config"]["share"], q["config"]["placement"]) == (3, 2, "0-5")
        and q["problems"] == []
    )
    assert (
        {r["cpus"] for r in par} == {"0-5"}
        and {r["worker"] for r in par} == {0, 1, 2}
        and all(r["role"] == "data" for r in par)
    )
    valid = {}
    for r in par:
        assert {"overlaps", "busy_fraction", "worker", "need_mb", "queue_job", "n_workers"} <= set(r) and r[
            "need_mb"
        ] == 300
        assert r["valid"]  # the load of a run is recorded, never a validity rule (#378)
        valid[core.row_key(r)] = valid.get(core.row_key(r), 0) + 1
    assert all(valid.get(core.cell_id(c), 0) >= 3 for c in cs) and valid.get(sched["aa"]["copy"], 0) >= 3
    # never two runs of one cell at once, and no filler rows any more
    for a in par:
        for b in par:
            if a is not b and core.row_key(a) == core.row_key(b):
                assert a["t1"] <= b["t0"] or b["t1"] <= a["t0"]
    assert not [r for r in rows if r.get("role") == "filler"]
    # no anchors, no drift checks: only queue runs, and the copy of the control cell is among them
    assert (
        {r["mode"] for r in rows} == {"parallel"}
        and any(r.get("aa_copy") for r in par)
        and not any(r.get("aa_copy") for r in par if core.cell_id(r) != sched["aa"]["cell"])
    )


def test_cells_with_only_the_cap_are_calibrated_first_and_then_queued_at_1_2_times_their_peak(tmp_path, monkeypatch):
    clock = _FakeClock()
    ctx, _, cs = _queue_study(tmp_path)
    ids = [core.cell_id(c) for c in cs]
    st = [
        {"id": i, "rss": 0.0 if k % 2 else 200.0, "io_rate": float(k), "cores": 1.0, "heat": 1.0, "wall": 1.0 + k}
        for k, i in enumerate(ids)
    ]
    sched = core.build_schedule(core.plan_stats(st, ids, 24))
    capped = sorted(c for c, v in sched["peak_source"].items() if v == "cap" and not c.endswith(core.AA_SUFFIX))
    assert len(capped) == 4 and all(sched["peaks_mb"][c] == 24 * 1024 for c in capped)
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(cs)})
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 1000.0 + int(row["workload"][1:]))
    ctx = dict(ctx, queue={"budget_gb": 56, "margin_mb": 100})
    res = driver.parallel_pass(ctx, sched, cs, log=lambda *_: None)
    rows = core.read_rows(str(tmp_path / "rows.jsonl"))
    cal = [r for r in rows if r["mode"] == "calibration"]
    assert sorted(core.cell_id(r) for r in cal) == capped and all(
        r["role"] == "calibration" for r in cal
    )  # once each, never data
    peaks = json.load(open(tmp_path / "peaks.json"))
    assert peaks == {c: 1000.0 + int(c.split("/")[-1][1:3]) for c in capped}
    q = json.load(open(tmp_path / "queue.json"))
    assert not [j for j in q["jobs"] if j["job"].startswith("c")] and q["config"]["budget_mb"] == 56 * 1024
    needs = {r["cell"] if "cell" in r else core.row_key(r): r["need_mb"] for r in rows if r["mode"] == "parallel"}
    for c in capped:
        assert needs[c] == math.ceil(1.2 * peaks[c]) + 100 and needs[c] < 24 * 1024
    assert needs[ids[0]] == 200 + 100  # a measured cell keeps its own peak
    assert not res["short"] and not res.get("broken")
    # a restart does not calibrate again
    n = len([r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"])
    assert (
        driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None)
        == peaks
    )
    assert len([r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]) == n


def _cap_children(monkeypatch, clock, real_peak_mb, dur=10.0):
    """Fake children for the two-step calibration (#676): a cell whose real peak is above the cap it was given (its `TABLELANES_MEM_LIMIT_MB`) is
    killed by the kernel (no row, exit -9), as in a cgroup out-of-memory kill; any other cell answers."""

    class FakeProc:
        pid = 0

        def __init__(self, cmd, stdout=None, stderr=None, env=None):
            cell = json.loads(cmd[cmd.index("--cell-json") + 1])
            self.start, self.end, self.returncode = clock.now, None, None
            self.dur, self.killed = dur, real_peak_mb[cell["query"]] > float(env["TABLELANES_MEM_LIMIT_MB"])
            if not self.killed:
                stdout.write("ROW " + json.dumps(dict(cell, outcome="answered", metrics={"median_ms": 1.0})) + "\n")
                stdout.flush()
            self.limit = float(env["TABLELANES_MEM_LIMIT_MB"])
            clock.procs.append(self)

        def poll(self):
            if self.end is None and clock.now >= self.start + self.dur:
                self.end, self.returncode = self.start + self.dur, -9 if self.killed else 0
            return self.returncode

        def terminate(self):
            if self.end is None:
                self.end, self.returncode = clock.now, -15

        def wait(self, timeout=None):
            return self.returncode

        kill = terminate

    monkeypatch.setattr(driver, "time", clock)
    monkeypatch.setattr(driver.subprocess, "Popen", FakeProc)
    monkeypatch.setattr(driver, "_docker", lambda *a: [])
    monkeypatch.setattr(driver, "_docker_lines", lambda *a: [])
    monkeypatch.setattr(driver, "temp_gate", lambda *a, **k: (True, None))
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: real_peak_mb[row["query"]])
    monkeypatch.setattr(
        driver, "client_scoped", lambda ctx: True
    )  # the first cap is used only for runs in a memory scope (#678)
    monkeypatch.setattr(
        driver.memory_peak, "Watch", lambda pid, **kw: SimpleNamespace(peak_mib=None, split_mib={}, poll=lambda: None)
    )


def _max_overlap(rows):
    ev = sorted([(r["t0"], 1) for r in rows] + [(r["t1"], -1) for r in rows], key=lambda e: (e[0], e[1]))
    cur = best = 0
    for _, d in ev:
        cur += d
        best = max(best, cur)
    return best


def _cap_schedule(cs, first_gb):
    ids = [core.cell_id(c) for c in cs]
    st = [{"id": i, "rss": 0.0, "io_rate": 0.0, "cores": 1.0, "heat": 1.0, "wall": 1.0} for i in ids]
    return core.build_schedule(core.plan_stats(st, ids, 24), calibration_first_mb=core.calibration_first_mb(first_gb))


def _cap_ctx(ctx):
    os.environ["HUMEM_HOST_CPUS"] = "0-11"  # 6 workers
    return dict(ctx, queue={"budget_gb": 45, "margin_mb": 1024})


def test_without_a_first_cap_the_calibration_block_runs_one_run_at_a_time_and_the_schedule_has_no_new_key(
    tmp_path, monkeypatch
):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, None)
    assert "calibration_first_mb" not in sched and sched == core.build_schedule(
        core.plan_stats(
            [{"id": core.cell_id(c), "rss": 0.0, "io_rate": 0.0, "cores": 1.0, "heat": 1.0, "wall": 1.0} for c in cs],
            [core.cell_id(c) for c in cs],
            24,
        )
    )
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    driver.calibrate(
        _cap_ctx(ctx), driver.queue_config(_cap_ctx(ctx)), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None
    )
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 6 and {r["peak_mb"] for r in rows} == {24 * 1024.0} and _max_overlap(rows) == 1
    assert not (tmp_path / "queue_calibration_fallback.json").exists()


def test_with_a_first_cap_of_8_gib_and_a_45_gib_budget_five_calibration_runs_fit_at_once(tmp_path, monkeypatch):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    assert sched["calibration_first_mb"] == 8192 and all(sched["peaks_mb"][core.cell_id(c)] == 24 * 1024 for c in cs)
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    ctx = _cap_ctx(ctx)
    peaks = driver.calibrate(
        ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None
    )
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 6 and {r["peak_mb"] for r in rows} == {8192.0} and _max_overlap(rows) == 5
    assert all(r["role"] == "calibration" and r["valid"] for r in rows) and len(peaks) == 6
    # the timed queue still needs ceil(1.2 x the measured peak)
    needs = driver.timed_needs(sched, peaks)
    assert all(needs[core.cell_id(c)] == math.ceil(1.2 * 3000.0) for c in cs)


def test_a_calibration_run_that_goes_over_the_first_cap_is_calibrated_again_at_the_fallback_cap(tmp_path, monkeypatch):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    big = cs[2]["query"]
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: (15000.0 if c["query"] == big else 3000.0) for c in cs})
    ctx = _cap_ctx(ctx)
    cbid = {core.cell_id(c): c for c in cs}
    peaks = driver.calibrate(ctx, driver.queue_config(ctx), sched, cbid, log=lambda *_: None)
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    mine = [r for r in rows if r["query"] == big]
    assert [(r["peak_mb"], r["valid"]) for r in mine] == [
        (8192.0, False),
        (24576.0, True),
    ]  # one run at the first cap, no repeat there
    assert driver.breached_cap(mine[0]) and not driver.breached_cap(mine[1])
    assert len([r for r in rows if r["query"] != big]) == 5 and all(
        r["valid"] and r["peak_mb"] == 8192.0 for r in rows if r["query"] != big
    )
    assert (
        peaks[core.cell_id(cs[2])] == 15000.0
        and len(peaks) == 6
        and (tmp_path / "queue_calibration_fallback.json").exists()
    )
    assert driver.timed_needs(sched, peaks)[core.cell_id(cs[2])] == math.ceil(1.2 * 15000.0)
    # a restart has all peaks: nothing runs again
    n = len(rows)
    assert driver.calibrate(ctx, driver.queue_config(ctx), sched, cbid, log=lambda *_: None) == peaks
    assert len([r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]) == n


def _cap_watch(monkeypatch, need_mb, server_mb=None):
    """The peaks of `_cap_children`, read as the kernel reports them: a run that wants more than its limit (file cache) peaks at the limit and still passes.
    `server_mb` {query: MiB}: the same for the server's container, limited to the run's limit and never above 24 GiB."""
    procs = []
    popen = driver.subprocess.Popen

    class Proc(popen):
        def __init__(self, cmd, **kw):
            cell = json.loads(cmd[cmd.index("--cell-json") + 1])
            limit = float(kw["env"]["TABLELANES_MEM_LIMIT_MB"])
            self.peak = min(need_mb[cell["query"]], limit)
            if server_mb:  # the child writes the server's peak into its row
                cell["server_mem_peak_mib"] = min(server_mb[cell["query"]], limit, 24 * 1024)
                cmd = list(cmd)
                cmd[cmd.index("--cell-json") + 1] = json.dumps(cell)
            super().__init__(cmd, **kw)
            popen.pid += 1
            self.pid = popen.pid
            procs.append(self)

    def watch(pid, **kw):
        p = next(p for p in procs if p.pid == pid)
        return SimpleNamespace(peak_mib=p.peak, split_mib={"anon": 10.0, "file": p.peak - 10.0}, poll=lambda: None)

    monkeypatch.setattr(driver.subprocess, "Popen", Proc)
    monkeypatch.setattr(driver.memory_peak, "Watch", watch)
    monkeypatch.setattr(driver.shutil, "which", lambda x: "/usr/bin/" + x)
    monkeypatch.setattr(driver, "run_peak_mib", real_run_peak_mib)


real_run_peak_mib = driver.run_peak_mib


@pytest.mark.parametrize("side", ["client", "server"])
@pytest.mark.parametrize("need_mb", [15000.0, 90000.0])
def test_a_valid_run_that_fills_the_first_cap_is_measured_again_at_the_lane_cap(tmp_path, monkeypatch, side, need_mb):
    """#858: the peak counts the file cache, so a run can fill its limit and pass. The limit is not its need: it is measured again at the cap, and one that fills the cap too keeps the cap."""
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    big, bid = cs[2]["query"], core.cell_id(cs[2])
    want = {c["query"]: (need_mb if c["query"] == big else 3000.0) for c in cs}
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, dict.fromkeys(want, 100.0))  # nothing is killed: every run is valid
    if side == "client":
        _cap_watch(monkeypatch, want)
    else:
        _cap_watch(monkeypatch, dict.fromkeys(want, 50.0), server_mb=want)
    ctx = dict(_cap_ctx(ctx), no_cgroup=False)
    cbid = {core.cell_id(c): c for c in cs}

    def rows():
        return [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]

    peaks = driver.calibrate(ctx, driver.queue_config(ctx), sched, cbid, log=lambda *_: None)
    mine = [r for r in rows() if r["query"] == big]
    assert [(r["peak_mb"], r["valid"]) for r in mine] == [(8192.0, True), (24576.0, True)]
    assert len(rows()) == 7  # the other five ran once, at the first cap
    assert all(r["cgroup_anon_mib"] == 10.0 and "cgroup_file_mib" in r for r in rows())
    assert len(peaks) == 6 and peaks[bid] >= min(need_mb, 24576)
    need = driver.timed_needs(sched, peaks)[bid]
    assert need == (24576 if need_mb > 24576 else math.ceil(1.2 * peaks[bid]))
    # the peaks an earlier version saved from the first run alone do not count: a restart measures that cell at the cap, and no other
    first_only = [r for r in rows() if not (r["query"] == big and r["peak_mb"] == 24576.0)]
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in first_only))
    (tmp_path / "peaks.json").write_text(json.dumps(dict(peaks, **{bid: 9216.0})))
    assert set(driver.read_peaks(ctx, sched)) == set(cbid) - {bid}
    assert driver.calibrate(ctx, driver.queue_config(ctx), sched, cbid, log=lambda *_: None) == peaks
    assert [(r["query"], r["peak_mb"]) for r in rows()[6:]] == [(big, 24576.0)]


def test_a_run_below_95_percent_of_the_first_cap_or_at_the_lane_cap_is_not_measured_again():
    row = {"valid": True, "peak_mb": 8192.0, "cgroup_limit_mb": 9216, "cgroup_peak_mib": 0.95 * 9216}
    assert driver.filled_smaller_cap(row, 24576)
    assert not driver.filled_smaller_cap(dict(row, cgroup_peak_mib=0.94 * 9216), 24576)
    assert driver.filled_smaller_cap(dict(row, cgroup_peak_mib=50.0, server_mem_peak_mib=9000.0), 24576)
    assert not driver.filled_smaller_cap(dict(row, cgroup_peak_mib=5000.0, server_mem_peak_mib=5000.0), 24576)
    assert not driver.filled_smaller_cap(
        dict(row, peak_mb=24576.0, cgroup_limit_mb=25600, cgroup_peak_mib=25600), 24576
    )
    assert not driver.filled_smaller_cap(dict(row, valid=False), 24576)  # a failed run is `breached_cap`'s


def test_an_error_row_with_a_near_limit_peak_at_the_first_cap_goes_straight_to_the_fallback_block(
    tmp_path, monkeypatch
):
    """The child writes `valid: true` on its own error rows (table_cells); the queue must decide with the verdict, so the breach is seen and the run is not repeated at the small cap (#676)."""
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    big = cs[2]["query"]
    clock = _FakeClock()
    peak_of = {}

    class FakeProc:
        pid = 0

        def __init__(self, cmd, stdout=None, stderr=None, env=None):
            cell = json.loads(cmd[cmd.index("--cell-json") + 1])
            limit = float(env["TABLELANES_MEM_LIMIT_MB"])
            self.start, self.end, self.returncode, self.dur = clock.now, None, None, 10.0
            err = cell["query"] == big and limit < 15000
            row = dict(cell, outcome="error" if err else "answered", metrics={}, valid=True)
            if err:
                row["error"] = "RuntimeError: engine refused an allocation"
            stdout.write("ROW " + json.dumps(row) + "\n")
            stdout.flush()
            FakeProc.pid += 1
            self.pid = FakeProc.pid
            peak_of[self.pid] = 0.99 * limit if err else 3000.0
            clock.procs.append(self)

        def poll(self):
            if self.end is None and clock.now >= self.start + self.dur:
                self.end, self.returncode = self.start + self.dur, 0
            return self.returncode

        def terminate(self):
            if self.end is None:
                self.end, self.returncode = clock.now, -15

        def wait(self, timeout=None):
            return self.returncode

        kill = terminate

    class FakeWatch:
        split_mib = {}

        def __init__(self, pid, **kw):
            self.pid = pid

        @property
        def peak_mib(self):
            return peak_of[self.pid]

        def poll(self):
            pass

    monkeypatch.setattr(driver, "time", clock)
    monkeypatch.setattr(driver.subprocess, "Popen", FakeProc)
    monkeypatch.setattr(driver.memory_peak, "Watch", FakeWatch)
    monkeypatch.setattr(driver.shutil, "which", lambda x: "/usr/bin/" + x)
    monkeypatch.setattr(driver, "_docker", lambda *a: [])
    monkeypatch.setattr(driver, "_docker_lines", lambda *a: [])
    monkeypatch.setattr(driver, "temp_gate", lambda *a, **k: (True, None))
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: row["cgroup_peak_mib"])
    ctx = dict(_cap_ctx(ctx), no_cgroup=False)
    driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None)
    mine = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration" and r["query"] == big]
    assert [(r["peak_mb"], r["valid"]) for r in mine] == [(8192.0, False), (24576.0, True)]
    assert mine[0]["invalid_reason"].startswith("over memory cap") and driver.breached_cap(mine[0])


def test_a_served_engine_reads_the_containers_oom_flag_into_server_oom_killed(monkeypatch):
    from types import SimpleNamespace

    def fake_sh(*args, check=True, **kw):
        fmt = args[args.index("-f") + 1]
        return SimpleNamespace(stdout={"{{.Id}}": "abc\n", "{{.State.OOMKilled}}": answer[0] + "\n"}[fmt])

    answer = ["true"]
    monkeypatch.setattr(engines, "_sh", fake_sh)
    e = engines.PostgresEngine()
    e.cname = "mmdb-x"
    assert e.run_stats()["server_oom_killed"] is True
    answer[0] = "false"
    assert e.run_stats()["server_oom_killed"] is False
    # a client error row with a peak far under the limit is still a breach when the server was killed
    row = {
        "valid": False,
        "invalid_reason": "errored",
        "cgroup_peak_mib": 100.0,
        "cgroup_limit_mb": 9216,
        "server_oom_killed": True,
    }
    assert driver.breached_cap(row) and not driver.breached_cap(dict(row, server_oom_killed=False))


def test_a_served_engine_gets_the_runs_need_as_its_docker_memory_never_above_the_cap():
    import table_engines

    assert table_engines.docker_memory(24, {}) == "24g"
    assert table_engines.docker_memory(24, {"TABLELANES_MEM_LIMIT_MB": "1300"}) == "1300m"
    assert table_engines.docker_memory(24, {"TABLELANES_MEM_LIMIT_MB": "99999"}) == f"{24 * 1024}m"


def test_the_second_registration_links_the_first_and_keeps_its_constants():
    v2 = open(os.path.join(TL, "PREREG-pass-2.md"), encoding="utf-8").read()
    assert "`PREREG-pass-1.md`" in v2 and "evidence-pass-2.md" in v2 and "#280" in v2 and "#281" in v2
    for text in (
        "`W=3`",
        "cap of 300 s",
        "`K_BOUND` 3.2",
        "floor 0.03",
        "limit 0.10",
        "`AA_BAND` 0.03",
        "10000 bootstrap",
        "20261203",
        "two top-ups",
        "348406.05",
        "0.97 to 1.03",
    ):
        assert text in v2, text
    assert (
        core.W_TIMED,
        core.CAP_S,
        core.K_BOUND,
        core.BOUND_MIN,
        core.BOUND_MAX,
        core.AA_BAND,
        core.BOOT,
        core.SEED,
        core.MAX_TOPUP,
    ) == (
        3,
        300,
        3.2,
        0.03,
        0.10,
        0.03,
        10000,
        20261203,
        2,
    )
    assert "—" not in v2
    __import__("table_evidence_pass_2")  # the evidence script parses and imports; it is run by hand on the result rows


def test_import_solo_checks_the_hash_and_copies_each_valid_solo_run_once(tmp_path):
    import argparse
    import table_cli as cli

    src, work = tmp_path / "old.jsonl", tmp_path / "work"
    work.mkdir()
    rows = [
        _row("q01", "solo", 10.0, run_id="a"),
        _row("q01", "solo", 11.0, run_id="b", valid=False),
        _row("q01", "anchor", 12.0, run_id="c"),
        _row("q01", "solo", 10.5, run_id="d", role="filler"),
    ]
    for r in rows:
        core.append_row(str(src), r)
    sha = core.sha256_file(str(src))
    ns = argparse.Namespace(source=str(src), source_sha256=sha, work=str(work))
    assert cli.cmd_import_solo(ns) == 0 and [r["run_id"] for r in core.read_rows(str(work / "rows.jsonl"))] == ["a"]
    assert (
        cli.cmd_import_solo(ns) == 0 and len(core.read_rows(str(work / "rows.jsonl"))) == 1
    )  # a second import adds nothing
    assert cli.cmd_import_solo(argparse.Namespace(source=str(src), source_sha256="0" * 64, work=str(work))) == 2


def test_the_kit_of_the_second_pass_builds_verifies_and_knows_its_claims(tmp_path):
    import subprocess

    kit = os.path.join(TL, "kit-pass-2")
    for f in ("build.sh", "run_ab.sh"):
        assert subprocess.run(["bash", "-n", os.path.join(kit, f)]).returncode == 0
    out = str(tmp_path / "kit")
    r = subprocess.run(["bash", os.path.join(kit, "build.sh"), "HEAD", out, "0" * 64], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=out).returncode == 0
    assert (
        "TL_SOLO_SHA256=" + "0" * 64 in open(os.path.join(out, "config.env")).read()
        and "@" not in open(os.path.join(out, "README.txt")).read().split("Harness commit")[1][:50]
    )
    wrapper = open(os.path.join(out, "run_ab.sh")).read()
    harness = open(os.path.join(out, "repo", "experiments", "table_lanes", "run_ab.sh")).read()
    for ph in ("check", "load", "qualify", "reuse", "plan", "parallel", "analyze"):
        assert f"  {ph})" in harness, ph  # every phase the wrapper hands over exists in the harness
    for claim in (
        "check",
        "load",
        "qualify",
        "reuse",
        "plan",
        "par-r1",
        "par-r2-5",
        "par-r6-10",
        "par-r11-15",
        "par-r16-20",
        "analyze",
    ):
        assert re.search(rf"(^|[|\s]){claim}[|)]", wrapper, re.M), claim
    assert "ROUNDS=16-20" in wrapper and "ONLY=q17" in wrapper
    assert (
        subprocess.run(
            ["bash", os.path.join(out, "run_ab.sh")], capture_output=True, env=dict(os.environ, OUT="nonsense"), cwd=out
        ).returncode
        == 2
    )


# ---------------------------------------------------------------- durability: the class `bounded` and the `strict` check cell (design 3.0 and 6.6, #354)

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
DESIGN_NAME = {
    "humemdb": "HumemDB",
    "sqlite": "SQLite (also under sqlite-vec)",
    "duckdb": "DuckDB",
    "postgresql": "PostgreSQL (all variants)",
    "arcadedb_embedded": "ArcadeDB (embedded and served)",
    "arcadedb_embedded_native": "ArcadeDB (embedded and served)",
    "arcadedb_server_native": "ArcadeDB (embedded and served)",
    "cratedb": "CrateDB",
    "mongodb": "MongoDB",
    "arangodb": "ArangoDB",
    "surrealdb": "SurrealDB served",
    "surrealdb_embedded": "SurrealDB embedded",
    "arcadedb_server": "ArcadeDB (embedded and served)",
}


def _design_rows(header_word):
    """Rows {engine label: [cells]} of the generated table of 6.6 whose header holds `header_word` (the settings table or the loss window table)."""
    block = DESIGN.split("<!-- BEGIN GENERATED: bounded tables -->")[1].split("<!-- END GENERATED: bounded tables -->")[
        0
    ]
    out = {}
    for table in block.strip().split("\n\n"):
        lines = table.splitlines()
        if header_word in lines[0]:
            for ln in lines[2:]:
                cols = [c.strip() for c in ln.strip().strip("|").split("|")]
                out[cols[0]] = cols
    assert out, header_word
    return out


def _fake_engine(cls, **settings):
    """An engine whose read-back is the given dict, for the row fields (no engine runs)."""
    eng = cls()
    eng.settings = lambda: dict(settings)
    return eng


def test_the_default_class_is_bounded_and_strict_is_the_check_class():
    assert bc.CLASSES == ("bounded", "strict") and bc.DEFAULT_CLASS == "bounded"
    for name, cls in engines.ENGINES.items():
        assert cls().durability == "bounded", name
        assert cls(durability="strict").durability == "strict", name
        for bad in ("relaxed", "off", ""):
            with pytest.raises(ValueError, match="bounded"):
                cls(durability=bad)
    assert engines.SQLiteEngine().expected_settings() == {
        "synchronous": "NORMAL"
    } and engines.SQLiteEngine.CLASS_SETTINGS["bounded"] == {
        "journal_mode": "WAL",
        "synchronous": "NORMAL",
    }
    assert engines.SQLiteEngine(durability="strict").expected_settings() == {
        "synchronous": "FULL"
    } and engines.SQLiteEngine.CLASS_SETTINGS["strict"] == {
        "journal_mode": "WAL",
        "synchronous": "FULL",
    }
    pg, pg_strict = engines.PostgresEngine(), engines.PostgresEngine(durability="strict")
    assert {k: pg.expected_settings()[k] for k in ("synchronous_commit", "fsync", "wal_writer_delay")} == {
        "synchronous_commit": "off",
        "fsync": "on",
        "wal_writer_delay": "200ms",
    }
    assert (pg_strict.expected_settings()["synchronous_commit"], pg_strict.expected_settings()["fsync"]) == ("on", "on")
    assert engines.ArcadeEngine().expected_settings() == {"txWalFlush": 0} and engines.ArcadeEngine(
        durability="strict"
    ).expected_settings() == {"txWalFlush": 1}


def test_every_engine_class_takes_its_words_from_its_row_of_6_6_and_the_shared_module_matches_the_page():
    """The words of 6.6 live in `bounded_class` (whose own test parses the page); the engine classes name their row and add only what they read back."""
    settings, windows = _design_rows("setting (timed)"), _design_rows("Loss window")
    for name, cls in engines.ENGINES.items():
        label = DESIGN_NAME[name]
        assert bc.ROWS[cls.DESIGN_ROW]["label"] == label, name
        assert (
            bc.ROWS[cls.DESIGN_ROW]["window"] == windows[label][1]
            and bc.ROWS[cls.DESIGN_ROW]["fits_1s"] == windows[label][2]
        ), name
        assert cls.has_check_cell() == (bc.flag_of(cls.DESIGN_ROW) is None), name
    for token in ("synchronous=NORMAL", "synchronous_commit=off", "txWalFlush=0"):
        assert any(token in row[1] for row in settings.values()), token
    assert {n: c.has_check_cell() for n, c in engines.ENGINES.items()} == {
        "sqlite": True,
        "duckdb": False,
        "postgresql": True,
        "arcadedb_embedded": True,
        "mongodb": True,
        "arangodb": True,
        "surrealdb": True,
        "surrealdb_embedded": True,
        "arcadedb_server": True,
        "arcadedb_embedded_native": True,
        "arcadedb_server_native": True,
        "humemdb": True,
    }


def test_a_write_row_says_the_class_the_setting_as_read_back_the_window_and_the_flag(sqlite_engine):
    eng, store, run = sqlite_engine
    rows = {}
    for klass in ("bounded", "strict"):
        e = engines.SQLiteEngine(durability=klass)
        cell = {
            "backend": "sqlite",
            "lane": cells.LANE_OLTP,
            "scale": "t",
            "workload": "update",
            "durability_class": klass,
        }
        got = []
        cells.execute(cell, e, store, run + klass, {}, None, _ws(), None, None, "0", lambda row, hard: got.append(row))
        rows[klass] = got[0]
    b, st = rows["bounded"], rows["strict"]
    assert (b["durability_class"], b["durability_readback"]) == (
        "bounded",
        {"journal_mode": "WAL", "synchronous": "NORMAL"},
    ) and st["durability_readback"] == {
        "journal_mode": "WAL",
        "synchronous": "FULL",
    }
    assert (
        b["loss_window"].startswith("until the next WAL checkpoint")
        and b["loss_window_fits_1s"] == "no"
        and b["durability_flag"] is None
    )
    assert (
        st["loss_window"].startswith("none")
        and st["loss_window_fits_1s"] == "yes"
        and b["durability_design_row"] == "SQLite (also under sqlite-vec)"
    )
    assert (
        b["durability_setting"] == "WAL, `synchronous=NORMAL`" and st["durability_setting"] == "WAL, `synchronous=FULL`"
    )
    assert b["settings_ok"] and st["settings_ok"] and b["outcome"] == st["outcome"] == "answered"


def test_a_read_row_has_no_class_and_no_durability_fields(sqlite_engine):
    eng, store, run = sqlite_engine
    cell = {
        "backend": "sqlite",
        "lane": cells.LANE_OLTP,
        "scale": "t",
        "workload": "point_read",
        "durability_class": "-",
    }
    got = []
    cells.execute(cell, eng, store, run, {}, None, _ws(), None, None, "0", lambda row, hard: got.append(row))
    assert got[0]["durability_class"] == "-" and "durability_setting" not in got[0] and "loss_window" not in got[0]
    assert got[0]["settings"]["synchronous"] == "NORMAL"  # a read runs in the one class of the study


def test_a_setting_that_did_not_take_makes_the_cell_not_run(sqlite_engine, monkeypatch):
    eng, store, run = sqlite_engine
    e = engines.SQLiteEngine(durability="bounded")
    real = e.settings
    e.settings = lambda: dict(
        real(), synchronous="FULL"
    )  # the PRAGMA did not take: the engine answers the strict setting
    cell = {
        "backend": "sqlite",
        "lane": cells.LANE_OLTP,
        "scale": "t",
        "workload": "update",
        "durability_class": "bounded",
    }
    got = []
    cells.execute(cell, e, store, run, {}, None, _ws(), None, None, "0", lambda row, hard: got.append(row))
    assert got[0]["outcome"] == "not run" and got[0]["settings_ok"] is False and "synchronous" in got[0]["error"]
    assert got[0]["durability_readback"]["synchronous"] == "FULL"  # the row keeps what the engine answered


def test_an_engine_with_no_relaxed_setting_is_flagged_stricter_and_has_one_cell():
    duck = _fake_engine(engines.DuckDBEngine, fsync="at commit")
    f = duck.durability_fields()
    assert (
        f["durability_flag"] == "stricter"
        and f["durability_class"] == "bounded"
        and f["loss_window"] == "none: syncs at every commit"
    )
    assert (
        f["durability_setting"] == "none: no relaxed setting"
        and f["durability_readback"] == {}
        and f["loss_window_fits_1s"] == "not applicable"
    )
    assert not engines.DuckDBEngine.has_check_cell()
    cs = cells.cell_list(["duckdb"], "tpch_small")
    assert {c["durability_class"] for c in cs if c["workload"] == "read_modify_write"} == {"bounded"} and len(
        cs
    ) == 22 + 1 + 6 + 2


def test_a_class_that_cannot_be_reached_is_flagged_and_has_one_cell():
    class Unreachable(engines.Engine):
        name = "unreachable"
        DESIGN_ROW = "lancedb"  # design 6.6: class unreachable

    e = Unreachable()
    e.settings = lambda: {}
    f = e.durability_fields()
    assert (
        f["durability_flag"] == "class unreachable"
        and f["loss_window"].startswith("not verified")
        and not Unreachable.has_check_cell()
    )


def test_the_probe_and_the_sync_count_run_for_the_in_process_engines_and_not_for_a_served_one(tmp_path, monkeypatch):
    """`durability_check`: the read-back from the opened engine at each class (real SQLite), the count against the rule of the class (a fake tracer here)."""
    seen = []

    def fake_count(code, commits, workdir, cpus="14,15"):
        seen.append(("strict" if "durability='strict'" in code or "durability='strict'" in code else "bounded"))
        return {"calls": 0 if seen[-1] == "bounded" else commits, "commits": commits, "tracer": "fake"}

    monkeypatch.setattr(bc, "count_sync_calls", fake_count)
    out = cells.durability_check("sqlite", "0", str(tmp_path), 50, log=lambda *_: None)
    assert list(out) == ["bounded", "strict"] and seen == ["bounded", "strict"]
    assert (
        out["bounded"]["row_fields"]["durability_readback"] == {"journal_mode": "WAL", "synchronous": "NORMAL"}
        and out["strict"]["row_fields"]["durability_readback"]["synchronous"] == "FULL"
    )
    assert (
        out["bounded"]["settings_ok"]
        and out["strict"]["settings_ok"]
        and out["bounded"]["sync_check"]["status"] == out["strict"]["sync_check"]["status"] == "ok"
    )
    # a bounded setting that did not take (one call per commit) fails the check, and a strict one with no calls and no group commit fails too
    monkeypatch.setattr(
        bc,
        "count_sync_calls",
        lambda code, commits, workdir, cpus="14,15": {
            "calls": commits if "'bounded'" in code else 0,
            "commits": commits,
        },
    )
    bad = cells.durability_check("sqlite", "0", str(tmp_path), 50, log=lambda *_: None)
    assert bad["bounded"]["sync_check"]["status"] == "failed" and bad["strict"]["sync_check"]["status"] == "failed"
    assert (
        not engines.ENGINES["duckdb"].has_check_cell()
    )  # stricter: one class, held to the strict rule (the child needs the duckdb package, which CI does not install)
    assert cells.durability_check("postgresql", "0", str(tmp_path), 50, log=lambda *_: None)["status"] == "not run"


def test_the_durability_command_exists_in_both_kits():
    import table_cli

    assert table_cli.parser().parse_args(["durability", "--work", "/w", "--backend", "sqlite"]).cmd == "durability"


def test_the_check_cell_is_read_modify_write_at_strict_for_engines_with_a_relaxed_setting_at_the_small_size_only():
    for b in ("sqlite", "postgresql", "arcadedb_embedded"):
        cs = cells.cell_list([b], "tpch_small")
        assert [c["durability_class"] for c in cs if c["workload"] == "read_modify_write"] == ["bounded", "strict"], b
        assert [c["workload"] for c in cs if c["durability_class"] == "strict"] == ["read_modify_write"], b
        assert core.is_check_cell(core.cell_id([c for c in cs if c["durability_class"] == "strict"][0]))
        assert len({core.cell_id(c) for c in cs}) == len(cs)
    assert [c["durability_class"] for c in cells.cell_list(["sqlite"], "tpch_sf0.01")] == [
        c["durability_class"] for c in cells.cell_list(["sqlite"], "tpch_small")
    ]  # the smoke scale has the cell
    assert not [c for c in cells.cell_list(["sqlite"], "tpch_large") if c["durability_class"] == "strict"]


def _solo_row(cid, i):
    backend, lane, scale, rest = cid.split("/")
    workload, klass = rest.split("@")
    return {
        "backend": backend,
        "lane": lane,
        "scale": scale,
        "workload": workload,
        "durability_class": klass,
        "mode": "solo",
        "role": "data",
        "valid": True,
        "outcome": "answered",
        "metrics": {"median_ms": 10.0 + i, "ops_per_s": 100.0 - i},
        "wall_s": 1.0 + i,
        "maxrss_mib": 10.0 + i,
        "cpu_s": 1.0,
        "io_blocks": 1,
    }


def test_the_check_cell_is_scheduled_in_the_parallel_pass_like_the_others(tmp_path):
    import argparse
    import table_cli

    ids = [f"{e}/table_oltp/tpch_small/w{i:02d}@bounded" for i, e in enumerate(("sqlite", "duckdb") * 8)] + [
        f"{e}/table_olap/tpch_small/q{i:02d}@-" for i, e in enumerate(("sqlite", "duckdb") * 10)
    ]
    ids.append("sqlite/table_oltp/tpch_small/read_modify_write@strict")
    for i, cid in enumerate(ids):
        core.append_row(str(tmp_path / "rows.jsonl"), _solo_row(cid, i))
    assert table_cli.cmd_plan(argparse.Namespace(work=str(tmp_path), allow_problems=True)) in (0, 1)
    sched = json.load(open(tmp_path / "schedule.json"))
    assert len(sched["classes"]) == len(ids) + 1  # every cell and the A/A copy
    assert "sqlite/table_oltp/tpch_small/read_modify_write@strict" in sched["needed"]


def test_the_check_cell_runs_solo_three_times_and_the_other_cells_five(tmp_path, monkeypatch):
    runs = []

    class FakeRun:
        def __init__(self, cell, *a, **k):
            self.cell = cell

        def poll(self):
            return True

        def finish(self, ctx):
            runs.append(core.cell_id(self.cell))
            return dict(self.cell, outcome="answered")

    monkeypatch.setattr(driver, "Run", FakeRun)
    monkeypatch.setattr(driver, "judge", lambda row, ctx: None)
    monkeypatch.setattr(driver, "record", lambda ctx, row, reason: row)
    cs = [
        (c, True) for c in cells.cell_list(["sqlite"], "tpch_small") if c["workload"] in ("read_modify_write", "update")
    ]
    driver.solo_pass({"solo_cpus": "0"}, cs, log=lambda *_: None, check_reps=core.CHECK_RUNS)
    assert {cid: runs.count(cid) for cid in set(runs)} == {
        "sqlite/table_oltp/tpch_small/read_modify_write@strict": core.CHECK_RUNS,
        "sqlite/table_oltp/tpch_small/read_modify_write@bounded": core.N_RUNS,
        "sqlite/table_oltp/tpch_small/update@bounded": core.N_RUNS,
    }
    assert core.CHECK_RUNS == 3
    # the table lanes' own command passes the check count
    assert "check_reps=core.CHECK_RUNS" in open(os.path.join(TL, "table_cli.py")).read()


def test_the_server_flag_of_postgresql_follows_the_class(monkeypatch, tmp_path):
    started = []

    class Cx:
        def close(self):
            pass

    class Psy:
        @staticmethod
        def connect(**kw):
            return Cx()

    class Done:
        returncode = 0
        stdout = ""

    (tmp_path / "store").mkdir()
    (tmp_path / "store" / "store.json").write_text(json.dumps({"volume": "v", "image": engines.PG_IMAGE}))
    monkeypatch.setattr(engines, "_sh", lambda *a, **k: Done())
    monkeypatch.setattr(engines.subprocess, "run", lambda *a, **k: Done())
    for klass, want in (("bounded", "off"), ("strict", "on")):
        e = engines.PostgresEngine(durability=klass)
        e.psycopg = Psy
        e.port = 1
        e._start = lambda vol, data_dir=None, flags=(): started.append(flags) or Cx()
        e.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
        assert started[-1] == ("-c", f"synchronous_commit={want}"), klass


@pytest.mark.parametrize("meta", [{"volume": "v", "image": "postgres@sha256:" + "1" * 64}, {"volume": "v"}])
def test_a_postgres_store_loaded_on_another_image_is_refused_before_it_is_cloned(tmp_path, monkeypatch, meta):
    """A PostgreSQL 18 golden store must not be started on the PostgreSQL 19 pin (humemai/mmdbbench#636): the open says to reload, and touches no docker."""
    (tmp_path / "store").mkdir()
    (tmp_path / "store" / "store.json").write_text(json.dumps(meta))
    calls = []
    monkeypatch.setattr(engines, "_sh", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(engines.subprocess, "run", lambda *a, **k: calls.append(a))
    with pytest.raises(RuntimeError, match="reload the store"):
        engines.PostgresEngine(durability="strict").open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    assert calls == []


def test_a_store_image_is_compared_by_digest_not_by_registry_spelling(tmp_path):
    """The same digest under another registry prefix opens (CodeRabbit on #641); another digest, no digest on one side, or no record is refused."""
    d = "a" * 64
    (tmp_path / "store.json").write_text(json.dumps({"volume": "v", "image": f"docker.io/library/postgres@sha256:{d}"}))
    assert engines.check_store_image(str(tmp_path), f"postgres@sha256:{d}")["volume"] == "v"
    for expected in (f"postgres@sha256:{'b' * 64}", "postgres:19.0"):
        with pytest.raises(RuntimeError, match="reload the store"):
            engines.check_store_image(str(tmp_path), expected)
    (tmp_path / "store.json").write_text(json.dumps({"volume": "v"}))
    with pytest.raises(RuntimeError, match="reload the store"):
        engines.check_store_image(str(tmp_path), f"postgres@sha256:{d}")


def test_the_arcadedb_flag_follows_the_class_and_the_setting_is_read_from_the_opened_database():
    import bench_common

    for klass, flush in (("bounded", 0), ("strict", 1)):
        e = engines.ArcadeEngine(durability=klass)
        e.bc = bench_common
        assert f"-Darcadedb.txWalFlush={flush}" in e._kw()["jvm_kwargs"]["jvm_args"], klass

        class Row:
            def get(self, k):
                return [{"key": "arcadedb.txWalFlush", "value": str(flush)}]

        class Res:
            def first(self):
                return Row()

        class Db:
            def query(self, lang, sql):
                assert "schema:database" in sql
                return Res()

        e.db = Db()
        assert e.tx_wal_flush() == flush and e.settings_ok()[0], klass
    wrong = engines.ArcadeEngine(durability="bounded")
    wrong.bc = bench_common
    wrong.db = Db()  # answers 1 (the strict setting) at the class bounded
    assert wrong.settings_ok() == (False, {"txWalFlush": (1, 0)})
    assert (
        "ALTER DATABASE arcadedb" not in open(os.path.join(TL, "table_engines.py")).read()
    )  # a read-back right after ALTER is not proof (design 6.6)


def test_the_durability_rows_of_the_prereg_are_the_generated_block_of_design_6_6():
    """The rows are never typed: the shared module regenerates them from the design and the PREREG must hold exactly that block."""
    keys = ["arcadedb", "duckdb", "humemdb", "postgresql", "sqlite"]
    assert bc.generated_block(keys) in PREREG and bc.splice(PREREG, keys) == PREREG


def test_the_registration_names_the_bounded_settings_the_check_cell_and_the_flag():
    for token in (
        "`synchronous=NORMAL` (class `bounded`",
        "`synchronous_commit=off` and `fsync=on` (class `bounded`",
        "`txWalFlush=0` (class `bounded`",
        "`read_modify_write` at `strict`",
        "`stricter`",
        "loss window",
    ):
        assert token in PREREG, token
    assert (
        "#354" not in PREREG
        and "still name the `strict` settings" not in PREREG
        and "class `strict`, set explicitly" not in PREREG
    )


def test_an_engine_class_that_declares_no_durability_puts_no_durability_fields_on_a_row(tmp_path):
    """The other kits build on these classes and on `run_envelope`; an engine class that states nothing about its settings must not get the fields of this kit."""

    class Quiet(engines.Engine):
        name = "quiet"

        def open(self, store, run_dir, writable):
            pass

        def version(self):
            return "quiet 1"

    assert (
        not Quiet.declares_durability()
        and engines.SQLiteEngine.declares_durability()
        and engines.DuckDBEngine.declares_durability()
    )
    got = []
    cell = {"backend": "quiet", "lane": "x", "scale": "s", "workload": "w", "durability_class": "strict"}
    cells.run_envelope(
        cell,
        Quiet(durability="strict"),
        str(tmp_path),
        str(tmp_path / "r"),
        "0",
        lambda row, hard: got.append(row),
        True,
        lambda row, on_cap: None,
    )
    assert (
        got[0]["settings_ok"] is True
        and "durability_setting" not in got[0]
        and "durability_flag" not in got[0]
        and got[0]["durability_class"] == "strict"
    )


# ---------------------------------------------------------------- the classes whose engine does not take the lane's SQL (table_native.py, #328)


def test_mongodb_class_is_registered_served_reads_the_class_back_and_has_one_native_form():
    import table_engine_mongodb as tm
    import table_native as nat

    c = engines.ENGINES["mongodb"]
    assert c.klass == "served" and c.has_txn and c.TXN_CHECK and c.has_check_cell() and c.FORM == "mql"
    assert (
        c.CLASS_SETTINGS[engines.CLASS_STRICT]["write_concern_j"] is True
        and c.CLASS_SETTINGS[engines.CLASS_BOUNDED]["write_concern_j"] is False
    )
    e = c(cpus="0-3", mem_gb=3, durability=engines.CLASS_STRICT)
    assert (
        e.forms() == ["mql"]
        and e.expected_settings()["write_concern_j"] is True
        and e.expected_settings()["wiredTigerCacheSizeGB"] == 1.0
    )
    assert e.is_syntax_error(nat.CannotExpress("x")) and not e.is_syntax_error(
        RuntimeError("an error of the server is an error, not a limit")
    )
    # the image is the pin of the document lanes, by digest
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_mongodb.py"), encoding="utf-8").read()
    assert re.search(r'"(mongo@sha256:[0-9a-f]{64})"', doc).group(1) == tm.MONGO_IMAGE


def test_the_parameter_check_reads_the_fractions_of_the_official_kit():
    import pytest
    import table_native as nat

    tokens = ["'1994-01-01'", "0.06 - 0.01", "0.06 + 0.01", "l_quantity < 24"]
    q6 = "select 1 from lineitem where l_shipdate >= date '1994-01-01' and l_discount between {} - 0.01 and {} + 0.01 and l_quantity < 24"
    for lead in (".06", "0.06"):
        nat.check_params(6, [q6.format(lead, lead)], tokens)
    for other in (".05", "1.06", "0.006"):
        with pytest.raises(ValueError):
            nat.check_params(6, [q6.format(other, other)], tokens)


def test_every_tpch_query_has_a_mongodb_pipeline_of_known_stages_over_the_eight_tables():
    import table_mongo_queries as mq

    assert sorted(mq.QUERIES) == list(range(1, 23))
    for n, (coll, pipe, cols, scalar, tokens) in mq.QUERIES.items():
        assert coll in tpch.TABLES and cols and tokens, n
        json.dumps(pipe)

        def walk(stages):
            for st in stages:
                assert len(st) == 1 and next(iter(st)) in mq.STAGES, (n, st)
                if "$lookup" in st:
                    assert st["$lookup"]["from"] in tpch.TABLES, n
                    walk(st["$lookup"].get("pipeline", []))

        walk(pipe)
        last = pipe[-1].get("$project") or {}
        assert scalar == (n in (6, 14, 17, 19)), n
        if "$project" in pipe[-1]:
            assert set(cols) <= set(last), (n, set(cols) - set(last))


def test_a_translation_refuses_a_query_text_with_other_parameters_and_folds_dates_like_the_rule():
    import table_native as nat

    nat.check_params(
        1,
        ["SELECT x FROM t WHERE d <= date '1998-12-01' - interval '90' day (3)"],
        ["'1998-12-01'", "interval '90' day"],
    )
    with pytest.raises(ValueError, match="parameters"):
        nat.check_params(1, ["select 1 where d <= date '1998-12-01' - interval '60' day"], ["interval '90' day"])
    assert (
        nat.date_plus("1993-07-01", months=3) == "1993-10-01"
        and nat.date_plus("1998-12-01", days=-90) == "1998-09-02"
        and nat.date_plus("1995-09-01", months=1) == "1995-10-01"
    )
    assert nat.to_rows([], ["a", "b"], True) == [(None, None)] and nat.to_rows([], ["a"], False) == []


def test_every_statement_of_the_oltp_cells_has_a_native_operation():
    import table_native as nat

    calls = []

    class Fake(nat.NativeMixin, engines.Engine):
        name = "fake"

        def begin(self):
            pass

        def commit(self):
            pass

        def op_insert(self, table, docs):
            calls.append(("insert", table, len(docs)))

        def op_get(self, table, keycol, key, col):
            calls.append(("get", table, keycol, col))
            return [(7,)]

        def op_inc(self, table, col, delta, keycol, key):
            calls.append(("inc", table, col, delta))

        def op_delete(self, table, keycol, key):
            calls.append(("delete", table, keycol))

        def op_count_in(self, table, col, keys):
            calls.append(("count_in", table))
            return 0

        def op_aggregates(self, table, cols):
            calls.append(("agg", table, tuple(cols)))
            return [0] * len(cols)

    order = ("1", "7", "O", "1.0", "1995-01-01", "p", "c", "0", "x")
    line = (
        "1",
        "1",
        "1",
        "1",
        "1",
        "1.0",
        "0.0",
        "0.0",
        "N",
        "O",
        "1995-01-01",
        "1995-01-01",
        "1995-01-01",
        "i",
        "m",
        "c",
    )
    ws = {w: ([], [1, 2]) for w in ("point_read", "update", "delete", "read_modify_write")}
    ws["insert"] = ([], [order])
    ws["tpch_rf1"] = [(order, [line])]
    ws["tpch_rf2"] = [1, 2]
    for w in ("point_read", "insert", "update", "delete", "read_modify_write", "tpch_rf1", "tpch_rf2"):
        cells.run_oltp(Fake(), {"workload": w}, ws, {})
    kinds = {c[0] for c in calls}
    assert kinds == {"insert", "get", "inc", "delete", "count_in", "agg"}, kinds
    with pytest.raises(nat.CannotExpress):
        nat.parse_statement("TRUNCATE orders")


def test_arangodb_class_is_registered_served_reads_the_class_back_and_has_an_aql_text_for_every_query():
    import table_arango_queries as aq
    import table_engine_arangodb as ta
    import table_mongo_queries as mq

    c = engines.ENGINES["arangodb"]
    assert c.klass == "served" and c.has_txn and c.TXN_CHECK and c.has_check_cell() and c.FORM == "aql"
    assert (
        c.CLASS_SETTINGS[engines.CLASS_STRICT]["waitForSync"] is True
        and c.CLASS_SETTINGS[engines.CLASS_BOUNDED]["waitForSync"] is False
    )
    e = c(cpus="0-3", mem_gb=3, durability=engines.CLASS_STRICT)
    assert e.forms() == ["aql"] and e.expected_settings() == {
        "waitForSync": True,
        "rocksdb.sync-interval": 100,
        "collections": 8,
    }
    assert sorted(aq.AQL) == list(range(1, 23))
    for n, text in aq.AQL.items():
        assert text.lstrip().startswith(("FOR", "LET")) and "RETURN [" in text, n
        for coll in re.findall(r"\bIN (\w+)\b", text):
            assert (
                coll in tpch.TABLES
                or coll in ("rows", "q", "cands", "rev", "codes")
                or coll.isupper()
                or coll[0] == "["
            ), (n, coll)
    # the image is the pin of the document lanes, by digest
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_arangodb.py"), encoding="utf-8").read()
    assert re.search(r'"(arangodb@sha256:[0-9a-f]{64})"', doc).group(1) == ta.ARANGO_IMAGE
    assert mq.QUERIES[1][4]  # the parameters the AQL texts rely on are those of the MQL translation


def test_surrealdb_class_is_registered_served_reads_the_class_back_and_has_a_surrealql_text_for_every_query():
    import table_engine_surrealdb as ts
    import table_surreal_queries as sq

    c = engines.ENGINES["surrealdb"]
    assert c.klass == "served" and c.has_txn and c.TXN_CHECK and c.has_check_cell() and c.FORM == "surrealql"
    assert c.CLASS_SETTINGS[engines.CLASS_BOUNDED] == {
        "sync_mode": "background syncing on interval",
        "wal_flush_interval_ms": 1000,
    }
    assert c.CLASS_SETTINGS[engines.CLASS_STRICT] == {"sync_mode": "every transaction commit"}
    e = c(cpus="0-3", mem_gb=3, durability=engines.CLASS_STRICT)
    assert e.forms() == ["surrealql"] and e.expected_settings() == {"sync_mode": "every transaction commit"}
    assert sorted(sq.SURREALQL) == list(range(1, 23))
    for n, text in sq.SURREALQL.items():
        assert text.lstrip().startswith(("SELECT", "RETURN")) and "JOIN" not in text.upper().replace("JOINED", ""), n
        assert text.count("(") == text.count(")") and text.count("{") == text.count("}"), n
    # the record id of a row is its primary key: the value, or the array of both columns
    assert ts.record_key("orders", {"o_orderkey": 7}) == 7 and ts.record_key(
        "lineitem", {"l_orderkey": 7, "l_linenumber": 2}
    ) == [7, 2]
    # the image is the pin of the document lanes, by digest
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_surrealdb.py"), encoding="utf-8").read()
    assert re.search(r'"(surrealdb/surrealdb@sha256:[0-9a-f]{64})"', doc).group(1) == ts.SURREAL_IMAGE


def test_surrealdb_class_sends_the_writes_of_a_transactional_cell_as_one_transaction_block():
    """#547: between `begin` and `commit` the writes are collected and sent as one BEGIN .. COMMIT query with the variables renamed per statement; `rollback` sends nothing."""
    import table_engine_surrealdb as ts

    sent = []

    class Cx:
        def query(self, sql, vars=None):
            sent.append((sql, vars))
            return type("B", (), {"execute": staticmethod(lambda: [[]])})()

        def query_raw(self, sql, vars=None):
            sent.append((sql, vars))
            return {"id": "x", "result": [{"result": None, "status": "OK"}]}

    e = ts.SurrealEngine(cpus="0-3", mem_gb=3)
    e.cx = Cx()
    e.op_inc("orders", "o_totalprice", 1, "o_orderkey", 5)  # outside a transaction: sent at once
    assert len(sent) == 1 and "BEGIN" not in sent[0][0]
    e.begin()
    e.op_inc("orders", "o_totalprice", 1, "o_orderkey", 5)
    e.op_inc("customer", "c_acctbal", -1, "c_custkey", 2)
    e.op_insert("region", [{"r_regionkey": 1, "r_name": "x", "r_comment": "c"}])
    assert len(sent) == 1
    e.commit()
    assert len(sent) == 2
    sql, vars = sent[1]
    assert sql.startswith("BEGIN TRANSACTION;") and sql.endswith("COMMIT TRANSACTION;") and sql.count(";") == 5
    assert "$d0" in sql and "$k0" in sql and "$d1" in sql and "$k1" in sql and "$docs2" in sql
    assert vars["d0"] == 1 and vars["k0"] == 5 and vars["d1"] == -1 and vars["k1"] == 2 and "docs2" in vars
    e.begin()
    e.op_delete("orders", "o_orderkey", 9)
    e.rollback()
    e.commit()
    assert len(sent) == 2 and e._buf is None
    # the read of a cell is part of the block: a LET, and the next write uses its variable
    e.begin()
    r = e.fetch("SELECT o_custkey FROM orders WHERE o_orderkey = ?", (7,))
    e.exec("UPDATE customer SET c_acctbal = c_acctbal - 1 WHERE c_custkey = ?", (e.key_value(r[0][0]),))
    assert len(sent) == 2
    e.commit()
    sql, vars = sent[2]
    assert (
        "LET $r0 = (SELECT VALUE o_custkey FROM type::record('orders', $k0))[0];" in sql
        and "UPDATE type::record('customer', $r0) SET" in sql
        and "$k1" not in sql
    )
    assert vars == {"k0": 7, "d1": -1}


def test_surrealdb_class_checks_every_statement_result_of_a_block():
    """#547 review: `query()` looks at the first statement only; a block the server cancelled must raise, and only the injected THROW counts as proof of a rollback."""
    import table_engine_surrealdb as ts

    ok = {"id": "x", "result": [{"result": None, "status": "OK"}, {"result": [], "status": "OK"}]}
    thrown = {
        "id": "x",
        "result": [
            {"result": None, "status": "OK"},
            {"details": {"kind": "NotExecuted"}, "kind": "Query", "result": "not executed", "status": "ERR"},
            {"kind": "Thrown", "result": "An error occurred: injected failure", "status": "ERR"},
            {"details": {"kind": "NotExecuted"}, "kind": "Query", "result": "Cannot COMMIT", "status": "ERR"},
        ],
    }

    class Cx:
        def __init__(self, resp):
            self.resp = resp

        def query_raw(self, sql, vars=None):
            if isinstance(self.resp, Exception):
                raise self.resp
            return self.resp

        def query(self, sql, vars=None):
            return type("B", (), {"execute": staticmethod(lambda: [[{"o_totalprice": 1}]])})()

    assert ts._block_errors(ok) == [] and ts._block_errors(thrown) == [
        ("Thrown", "An error occurred: injected failure")
    ]
    assert ts._block_errors({"error": {"message": "boom"}}) == [("Error", "boom")] and ts._block_errors(
        {"id": "x", "result": []}
    )
    e = ts.SurrealEngine(cpus="0-3", mem_gb=3)
    e.cx = Cx(thrown)
    e.begin()
    e.op_delete("orders", "o_orderkey", 9)
    with pytest.raises(RuntimeError, match="injected failure"):
        e.commit()
    assert e.server_failure_check(1)["status"] == "ok"
    e.cx = Cx(ok)
    assert e.server_failure_check(1)["status"] == "error"  # the block did not fail: nothing was proven
    e.cx = Cx({"error": {"message": "connection lost"}})
    assert e.server_failure_check(1)["status"] == "error"  # an unrelated failure is not a rollback
    e.cx = Cx(ConnectionError("down"))
    with pytest.raises(ConnectionError):
        e.server_failure_check(1)


def test_a_calibration_peak_is_the_cgroup_peak_plus_the_server_peak_not_maxrss():
    assert driver.run_peak_mib({"cgroup_peak_mib": 900.0, "server_mem_peak_mib": 300.0, "maxrss_mib": 50.0}) == 1200.0
    assert driver.run_peak_mib({"cgroup_peak_mib": 900.0, "maxrss_mib": 50.0}) == 900.0
    assert driver.run_peak_mib({"maxrss_mib": 50.0}) is None  # no scope of its own: no figure, the cell keeps the cap


def test_arcadedb_classes_have_their_own_jobs_and_the_server_class_runs_plain_sql_over_http():
    import table_engine_arcadedb_server as ta

    emb, srv = engines.ENGINES["arcadedb_embedded"], engines.ENGINES["arcadedb_server"]
    assert emb.OWN_JOB and emb.JAVA == "21" and emb.EXTRA_DEPS == ["arcadedb-jvm==26.12.1.post1"]
    assert (
        srv.klass == "served"
        and srv.has_txn
        and srv.TXN_CHECK
        and srv.has_check_cell()
        and srv.IMAGE == ta.IMAGE
        and "@sha256:" in ta.IMAGE
    )
    assert srv.CLASS_SETTINGS == {engines.CLASS_BOUNDED: {"txWalFlush": 0}, engines.CLASS_STRICT: {"txWalFlush": 1}}
    assert srv(cpus="0-3", mem_gb=3).forms() == emb(cpus="0-3", mem_gb=3).forms()
    sql, params = ta.positional_to_named("UPDATE t SET a = ? WHERE b = ?", (1, 2))
    assert sql == "UPDATE t SET a = :p0 WHERE b = :p1" and params == {"p0": 1, "p1": 2}
    assert ta.flush_value([{"key": "x", "value": "1"}, {"key": "arcadedb.txWalFlush", "value": "0"}]) == 0
    e = srv(cpus="0-3", mem_gb=3)
    assert e.is_syntax_error(RuntimeError("HTTP 500: Syntax error: encountered JOIN")) and not e.is_syntax_error(
        RuntimeError("HTTP 401: unauthorized")
    )
    assert srv._row({"@rid": "#1:0", "a": 1, "b": 2}) == (1, 2)


def test_arcadedb_classes_store_the_foreign_keys_as_links_and_have_sql_over_links_for_the_20_queries_the_standard_text_cannot_say():
    import table_arcadedb_links as al
    import table_arcadedb_queries as aq
    import table_mongo_queries as mq
    import table_native as nat

    # the standard SQL text answers Q1 and Q6 (no join); the other 20 are written over links
    assert sorted(aq.QUERIES) == [n for n in range(1, 23) if n not in (1, 6)]
    for n, (language, text) in aq.QUERIES.items():
        assert language == "sql" and text.lstrip().startswith("SELECT"), n
        assert not re.search(r"\bJOIN\b|\bHAVING\b|\bEXISTS\b|\bUNWIND\b", text, re.I), n
        assert text.count("(") == text.count(")") and text.count("[") == text.count("]"), n
        assert "if(" not in text.lower().replace("ifnull(", ""), n  # `if(...)` is a syntax error: CASE WHEN
        # a count sub-select has an alias and is read by it (an unaliased one answers null)
        assert not re.search(r"count\(\*\)\)", text), n
        # every column the select list of the lane names is an alias or a column of the query
        for col in mq.QUERIES[n][2]:
            assert re.search(rf"\b{col}\b", text), (n, col)
    # the links: both ends exist, the parent is loaded first, and every dotted path of a query starts at a link property
    props = {prop for _, prop, _, _ in aq.LINKS}
    order = tpch.LOAD_ORDER
    for child, prop, parent, pairs in aq.LINKS:
        assert order.index(parent) < order.index(child), (child, parent)
        assert parent in aq.PARENT_KEYS and tuple(pc for _, pc in pairs) == aq.PARENT_KEYS[parent]
        assert {c for c, _ in tpch.TABLES[child]}.issuperset(c for c, _ in pairs) and prop not in dict(
            tpch.TABLES[child]
        )
    for n, (_, text) in aq.QUERIES.items():
        for path in re.findall(r"\b([a-z]+_[a-z]+)\.[a-z_]+", text):
            assert path in props or path.startswith(("c_phone", "l_shipdate", "o_orderdate")), (n, path)
    # a correlated sub-select reads an indexed column of the lane's index list (every `EXPLAIN` of one shows FETCH FROM INDEX)
    indexed = {c[0] for _, c, _ in tpch.INDEXES}
    for n, (_, text) in aq.QUERIES.items():
        for col in re.findall(r"WHERE (\w+) = \$parent\.\$current\.", text):
            assert col in indexed, (n, col)
    assert (
        aq.link_ddl("lineitem")
        == [
            "CREATE PROPERTY lineitem.l_order LINK OF orders",
            "CREATE PROPERTY lineitem.l_part LINK OF part",
            "CREATE PROPERTY lineitem.l_supp LINK OF supplier",
            "CREATE PROPERTY lineitem.l_ps LINK OF partsupp",
        ]
        and aq.link_ddl("region") == []
    )
    # a row gets the record id of each parent by its foreign keys
    maps = {"orders": {7: "#7:0"}, "part": {3: "#5:1"}, "supplier": {9: "#4:2"}, "partsupp": {(3, 9): "#6:3"}}
    row = {"l_orderkey": 7, "l_partkey": 3, "l_suppkey": 9}
    assert aq.with_links("lineitem", dict(row), maps) == {
        **row,
        "l_order": "#7:0",
        "l_part": "#5:1",
        "l_supp": "#4:2",
        "l_ps": "#6:3",
    }
    # an inserted row stores its links too, each parent found by its unique key; the parameters are the columns in order
    cols = [c for c, _ in tpch.TABLES["lineitem"]]
    ins = aq.insert_sql("lineitem", cols)
    assert all(f"{c} = :p{i}" in ins for i, c in enumerate(cols)) and "?" not in ins
    k, s = cols.index("l_partkey"), cols.index("l_suppkey")
    assert f"l_ps = (SELECT @rid AS r FROM partsupp WHERE ps_partkey = :p{k} AND ps_suppkey = :p{s})[0].r" in ins
    assert ins.count("SELECT @rid") == 4 and "SELECT" not in aq.insert_sql("region", ["r_regionkey", "r_name"])
    # the record ids of a parent are read in pages by record id
    asked = []
    pages = [[{"p_partkey": 1, "rid": "#5:0"}, {"p_partkey": 2, "rid": "#5:1"}], [{"p_partkey": 3, "rid": "#5:2"}]]

    def select(q):
        asked.append(q)
        return pages[len(asked) - 1]

    assert aq.read_rid_map(select, "part", page=2) == {1: "#5:0", 2: "#5:1", 3: "#5:2"}
    assert "@rid >" not in asked[0] and "WHERE @rid > #5:1 ORDER BY @rid LIMIT 2" in asked[1]
    # all four classes carry the form: the standard forms of the lane first, then `sql-links`; the form gives the marker line and the lane's text
    for name in ("arcadedb_embedded", "arcadedb_embedded_native", "arcadedb_server", "arcadedb_server_native"):
        c = engines.ENGINES[name]
        assert issubclass(c, al.ArcadeLinks), name
        assert c(cpus="0-3", mem_gb=3).forms() == tpch.chain(engines.RULES[name]) + ["sql-links"], name
    assert tpch.apply_form(["select 1"], "sql-links") == [tpch.LINK_MARK, "select 1"]
    assert tpch.apply_form(["select 1"], "suite") == ["select 1"]
    # the form runs the text of the query and has no text for Q1 and Q6: `cannot express`, never a wrong answer
    e = engines.ENGINES["arcadedb_server"](cpus="0-3", mem_gb=3)
    e.link_docs = lambda language, text: [{"revenue": 5}]
    e.query_no = 19
    stmts = [tpch.LINK_MARK, "select 1 where l_discount between 0.05 and 0.07"]
    with pytest.raises(ValueError):  # the parameters of the query text are checked first
        e.script(stmts)
    e.query_no = 1
    assert e.is_syntax_error(nat.CannotExpress("x")) and not e.is_syntax_error(RuntimeError("HTTP 401: unauthorized"))
    assert "record links" in e.link_fields()["layout"] and len(e.link_fields()["links"]) == len(aq.LINKS)


def test_surrealdb_embedded_class_reads_the_environment_back_and_runs_the_served_queries_unchanged():
    import table_engine_surrealdb as ts

    c = engines.ENGINES["surrealdb_embedded"]
    assert c.klass == "in-process" and c.OWN_JOB and c.has_check_cell() and c.DESIGN_ROW == "surrealdb_embedded"
    assert c.CLASS_SETTINGS == {engines.CLASS_BOUNDED: {"sync": "1s"}, engines.CLASS_STRICT: {"sync": "every"}}
    # core 4.0.0 needs none of the three rewrites the 2.3.10 core did (humemai/mmdbbench#501): the statements are the served ones
    assert not hasattr(ts, "CORE2_QUERIES") and not hasattr(c, "LEAD")
    assert c.run_query is ts.SurrealEngine.run_query and c.op_get is ts.SurrealEngine.op_get
    # the transaction block of the served class (#547): same flags, same methods, no statement-by-statement override
    assert (
        c.has_txn
        and c.TXN_CHECK
        and c.begin is ts.SurrealEngine.begin
        and c.commit is ts.SurrealEngine.commit
        and c.rollback is ts.SurrealEngine.rollback
    )


def test_surrealdb_embedded_runs_a_transactional_cell_in_one_transaction_on_the_in_process_core():
    """#547 on the embedded class: a block commits as a unit, a block with a failing statement leaves nothing, and the adapter job's server-side check (THROW inside a block) passes."""
    pytest.importorskip("surrealdb")
    import table_engine_surrealdb as ts
    from surrealdb import Surreal

    e = ts.SurrealEmbeddedEngine(cpus="0-3", mem_gb=3)
    e.cx = e.db = Surreal("mem://")
    e.cx.use("t", "t")
    e.cx.query("CREATE orders:1 SET o_orderkey = 1, o_totalprice = 10").execute()
    e.begin()
    e.op_inc("orders", "o_totalprice", 5, "o_orderkey", 1)
    e.op_inc("orders", "o_totalprice", 5, "o_orderkey", 1)
    assert (
        e.cx.query("SELECT o_totalprice FROM orders").execute()[-1][0]["o_totalprice"] == 10
    )  # nothing is sent before commit
    e.commit()
    assert e.cx.query("SELECT o_totalprice FROM orders").execute()[-1][0]["o_totalprice"] == 20
    e.begin()
    e.op_inc("orders", "o_totalprice", 1, "o_orderkey", 1)
    e.rollback()
    e.commit()
    assert e.cx.query("SELECT o_totalprice FROM orders").execute()[-1][0]["o_totalprice"] == 20
    assert e.server_failure_check(1)["status"] == "ok"
    assert e.cx.query("SELECT o_totalprice FROM orders").execute()[-1][0]["o_totalprice"] == 20


def test_humemdb_transactions_are_real(tmp_path):
    """HumemDB has `transaction()` blocks: the class enters one at `begin`, commits at `commit` and rolls back at `rollback` (so has_txn is True)."""
    pytest.importorskip("humemdb")
    import table_engine_humemdb as h

    c = h.HumemDBEngine.__new__(h.HumemDBEngine)
    c.durability = engines.CLASS_BOUNDED
    c._connect(str(tmp_path / "t.humemdb"))
    assert c.has_txn
    c.exec("CREATE TABLE t (a INTEGER)")
    c.begin()
    c.exec("INSERT INTO t VALUES (1)")
    assert c.cx.in_transaction
    c.commit()
    assert not c.cx.in_transaction
    c.begin()
    c.exec("INSERT INTO t VALUES (2)")
    c.rollback()
    assert c.fetch("SELECT a FROM t") == [(1,)]


@pytest.mark.parametrize("gb", [0, -1, -0.5])
def test_a_first_cap_of_zero_or_less_is_refused_before_the_schedule_is_written(gb):
    """A nonpositive first cap would reserve nothing in the queue and admit every worker (#678)."""
    with pytest.raises(SystemExit, match="above 0 GiB"):
        core.calibration_first_mb(gb)
    assert core.calibration_first_mb(None) is None and core.calibration_first_mb(8) == 8192


def test_a_host_invalid_run_near_its_limit_is_not_a_breach_but_a_memory_signal_still_is():
    near = {"valid": False, "cgroup_peak_mib": 9000.0, "cgroup_limit_mb": 9216, "outcome": "answered"}
    assert driver.breached_cap(dict(near, invalid_reason="errored"))
    for why in ("foreign CPU 0.90 cores", "foreign container", "throttled 4.0 percent of the run"):
        assert not driver.breached_cap(dict(near, invalid_reason=why))
        assert driver.breached_cap(
            dict(near, invalid_reason=why, server_oom_killed=True)
        )  # the container's OOM flag is memory, not the host


def test_the_first_cap_is_used_only_when_client_runs_are_memory_scoped(tmp_path, monkeypatch):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    monkeypatch.setattr(driver, "client_scoped", lambda ctx: False)
    ctx, lines = _cap_ctx(ctx), []
    driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lines.append)
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 6 and {r["peak_mb"] for r in rows} == {24 * 1024.0} and _max_overlap(rows) == 1
    assert len([x for x in lines if "no memory limit" in x and "lane cap" in x]) == 1
    assert driver.client_scoped(dict(ctx, no_cgroup=True)) is False


def test_a_cell_that_goes_straight_to_the_lane_cap_and_cannot_fit_the_budget_is_refused_before_any_run(
    tmp_path, monkeypatch
):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, None)  # no first cap: the lane cap is 24 GiB, so a run needs 25 GiB with the margin
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    ctx = dict(_cap_ctx(ctx), queue={"budget_gb": 20, "margin_mb": 1024})
    os.environ["HUMEM_HOST_CPUS"] = "0-3"  # 2 workers
    with pytest.raises(SystemExit, match="CALIBRATION_BUDGET"):
        driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None)
    assert not os.path.exists(tmp_path / "rows.jsonl") and not clock.procs


def test_a_cell_with_a_first_cap_run_is_not_refused_for_a_fallback_that_does_not_fit_and_may_never_be_needed(
    tmp_path, monkeypatch
):
    ctx, _, cs = _queue_study(tmp_path, 6)
    sched = _cap_schedule(cs, 8)
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    ctx = dict(_cap_ctx(ctx), queue={"budget_gb": 20, "margin_mb": 1024})
    os.environ["HUMEM_HOST_CPUS"] = "0-3"  # 2 workers
    peaks = driver.calibrate(
        ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None
    )
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 6 and {r["peak_mb"] for r in rows} == {8192.0} and len(peaks) == 6


def test_served_cells_at_the_first_cap_pack_two_at_a_time_where_unserved_pack_five(tmp_path, monkeypatch):
    ctx, _, cs = _queue_study(tmp_path, 6)
    cs = [dict(c, backend="postgresql") for c in cs]
    assert driver.queue_weights(dict(ctx, served_backends=["postgresql"]), {core.cell_id(c): c for c in cs}) == {
        core.cell_id(c): 2 for c in cs
    }
    assert driver.queue_weights(ctx, {core.cell_id(c): c for c in cs}) == {}
    sched = _cap_schedule(cs, 8)
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    ctx = dict(_cap_ctx(ctx), served_backends=["postgresql"])
    driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None)
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 6 and _max_overlap(rows) == 2  # 45 GiB budget, 2 x (8 + 1) = 18 GiB each: two at once, not five


def test_a_served_fallback_calibration_at_24_gib_runs_alone_in_a_45_gib_budget(tmp_path, monkeypatch):
    ctx, _, cs = _queue_study(tmp_path, 3)
    cs = [dict(c, backend="postgresql") for c in cs]
    sched = _cap_schedule(cs, None)
    clock = _FakeClock()
    _cap_children(monkeypatch, clock, {c["query"]: 3000.0 for c in cs})
    ctx = dict(_cap_ctx(ctx), served_backends=["postgresql"])
    driver.calibrate(ctx, driver.queue_config(ctx), sched, {core.cell_id(c): c for c in cs}, log=lambda *_: None)
    rows = [r for r in core.read_rows(str(tmp_path / "rows.jsonl")) if r["mode"] == "calibration"]
    assert len(rows) == 3 and {r["peak_mb"] for r in rows} == {24 * 1024.0} and _max_overlap(rows) == 1


def test_a_timed_served_cell_is_charged_once(tmp_path, monkeypatch):
    ctx, sched, cs = _queue_study(tmp_path, 3)
    ctx = dict(ctx, served_backends=["duckdb"])
    seen = {}
    monkeypatch.setattr(driver.sq, "run_queue", lambda *a, **k: seen.update(k) or {})
    cfg = driver.queue_config(ctx)
    cbid = {core.cell_id(c): c for c in cs}
    driver.queue_pass(ctx, cfg, {"needed": {}}, sched, cbid, log=lambda *_: None)
    assert seen["weights"] is None and seen["throttle_voids"] is True  # a data run is voided by heat
    driver.queue_pass(ctx, cfg, {"needed": {}}, sched, cbid, log=lambda *_: None, calibration=True)
    assert (
        seen["weights"] == {c: 2 for c in cbid} and seen["throttle_voids"] is False
    )  # a calibration run only records it


def test_every_volume_clone_helper_container_runs_under_the_runs_memory_limit():
    files = sorted(glob.glob(os.path.join(TL, "table_engine*.py"))) + [
        os.path.join(HERE, "cross_model_lane", "cross_model_engines.py")
    ]
    for f in files:
        src = open(f, encoding="utf-8").read()
        for chunk in src.split("self.clone_checked(r)")[:-1]:  # each call site, with the helper's argv before it
            block = chunk[
                chunk.rindex("copy_volume(") :
            ]  # the call that made `r`: it takes the run's `mem_gb`, and the helper turns it into `--memory`
            assert "self.mem_gb" in block, f


def test_copy_volume_runs_one_capped_cp_container_and_returns_its_result(monkeypatch):
    import table_engines

    seen = []
    done = SimpleNamespace(returncode=0, stderr="")
    monkeypatch.setattr(table_engines.subprocess, "run", lambda argv, **k: seen.append((argv, k)) or done)
    monkeypatch.delenv(table_engines.MEM_LIMIT_ENV, raising=False)
    assert table_engines.copy_volume("src", "dst", "img:1", 6) is done
    argv, kw = seen[0]
    assert argv[:2] == ["docker", "run"] and "--rm" in argv
    assert argv[argv.index("--memory") + 1] == "6g" and "--user" not in argv
    assert argv[argv.index("--entrypoint") + 1] == "cp" and argv[-4:] == ["img:1", "-a", "/from/.", "/to/"]
    assert "src:/from:ro" in argv and "dst:/to" in argv and kw == {"capture_output": True, "text": True}
    table_engines.copy_volume("src", "dst", "img:1", 6, user="root", chown=True)
    argv = seen[1][0]
    assert argv[argv.index("--user") + 1] == "root" and argv[argv.index("--entrypoint") + 1] == "sh"
    assert argv[-1] == "cp -a /from/. /to/ && chown --reference=/from /to"
    monkeypatch.setenv(table_engines.MEM_LIMIT_ENV, "2048")
    table_engines.copy_volume("src", "dst", "img:1", 6)
    argv = seen[2][0]
    assert argv[argv.index("--memory") + 1] == "2048m"  # the queue's limit for this run, never above the cap


def test_a_clone_helper_killed_at_its_memory_limit_reads_as_a_breach_of_the_cap(monkeypatch):
    import table_engines

    monkeypatch.setattr(table_engines, "_sh", lambda *a, **k: SimpleNamespace(stdout=""))
    for code, breach in ((137, True), (1, False)):
        e = table_engines.PostgresEngine()
        with pytest.raises(RuntimeError, match="clone failed"):
            e.clone_failed(SimpleNamespace(returncode=code, stderr="killed"))
        row = dict(e.run_stats(), valid=False, invalid_reason="errored", outcome="error")
        assert driver.breached_cap(row) is breach


def test_a_failed_volume_clone_removes_the_temporary_run_volume(monkeypatch):
    import table_engines

    calls = []
    monkeypatch.setattr(table_engines, "_sh", lambda *a, **k: calls.append(list(a)) or SimpleNamespace(stdout=""))
    e = table_engines.PostgresEngine()
    e.run_vol = "tl_pg_run_abc"
    with pytest.raises(RuntimeError, match="clone failed"):
        e.clone_failed(SimpleNamespace(returncode=137, stderr="killed"))
    assert ["docker", "volume", "rm", "-f", "tl_pg_run_abc"] in calls


def test_every_engine_makes_its_run_volume_before_its_clone_helper_can_fail():
    """#683: `clone_failed` removes `self.run_vol`, so every call site, in every lane, must come after the method made it, and no lane raises its own clone error."""
    import re

    found = 0
    for dirpath, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for fn in files:
            if not fn.endswith(".py") or fn.startswith("test_"):
                continue
            path = os.path.join(dirpath, fn)
            lines = open(path, encoding="utf-8").read().split("\n")
            for n, ln in enumerate(lines):
                if "clone failed: " in ln and not path.endswith("table_engines.py"):
                    raise AssertionError(f"{path}:{n + 1} raises its own clone error; call self.clone_failed(r)")
                if "self.clone_checked(r)" in ln and "def clone_checked" not in ln:
                    start = max(i for i in range(n) if re.match(r"    def ", lines[i]))
                    assert any("self.run_vol = " in x for x in lines[start:n]), f"{path}:{n + 1}"
                    found += 1
    assert found >= 23


def test_remove_container_drops_anonymous_volumes_and_takes_several_names(monkeypatch):
    import table_engines

    seen = []
    monkeypatch.setattr(
        table_engines.subprocess, "run", lambda argv, **k: seen.append((argv, k)) or SimpleNamespace(stdout="")
    )
    table_engines.remove_container("a")
    table_engines.remove_container("b", "c", check=True)
    assert seen[0][0] == ["docker", "rm", "-f", "-v", "a"] and seen[0][1]["check"] is False
    assert seen[1][0] == ["docker", "rm", "-f", "-v", "b", "c"] and seen[1][1]["check"] is True


def test_no_harness_file_removes_a_container_without_its_anonymous_volumes():
    """#684: `docker rm -f` without `-v` leaks one anonymous volume per container. Lane code goes through `table_engines.remove_container`; the files that cannot
    import it (the driver, the runner, the vector lane, the audits) spell `-v` themselves."""
    import re

    root = HERE
    bad = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__") and not d.startswith(".")]
        for fn in files:
            if not fn.endswith(".py") or fn.startswith("test_"):
                continue
            path = os.path.join(dirpath, fn)
            for n, ln in enumerate(open(path, encoding="utf-8"), 1):
                if re.search(
                    r'"rm",\s*"-f"|"docker",\s*"rm"|\b_docker\(("rm"|run, "rm")|\bsh\("rm",\s*"-f"', ln
                ) and not re.search(r'"-f?v"|"volume"', ln):
                    bad.append(f"{os.path.relpath(path, root)}:{n}")
                if "tl.remove_container" not in ln and re.search(r'tl\._sh\("docker",\s*"rm"', ln):
                    bad.append(f"{os.path.relpath(path, root)}:{n}")
    assert not bad, bad


def test_no_tracked_shell_script_removes_a_container_without_its_anonymous_volumes():
    """#684 for the scripts: `docker rm` of a container takes `-v`. A volume, network or `docker ps` line is not a container removal."""
    import re
    import subprocess

    repo = os.path.dirname(HERE)
    tracked = subprocess.run(
        ["git", "-C", repo, "ls-files", "*.sh"], capture_output=True, text=True, check=True
    ).stdout.split()
    assert tracked
    bad = []
    for rel in tracked:
        if rel.startswith("research/"):  # frozen study records, kept exactly as they ran
            continue
        for n, ln in enumerate(open(os.path.join(repo, rel), encoding="utf-8"), 1):
            if re.search(r"\bdocker (container )?rm\b", ln) and not re.search(
                r"\bdocker (container )?rm (-\w*v\b| -?f -v)|docker rm -f -v|docker rm -v", ln
            ):
                bad.append(f"{rel}:{n}")
    assert not bad, bad


def test_the_table_schedule_carries_the_run_rule_and_needed_5_has_none():
    s = core.build_schedule(_stats(10))
    assert set(s["needed"].values()) == {3} and (s["needed_spread"], s["spread_limit"]) == (5, 0.05)
    old = core.build_schedule(_stats(10), needed=5)
    assert set(old["needed"].values()) == {5} and "needed_spread" not in old and core.schedule_check(old) == []
    assert (
        core.run_figure({"metrics": {"median_ms": 4.0}}) == pytest.approx(4.0)
        and core.run_figure({"metrics": {}}) is None
    )


def test_a_table_figure_uses_exactly_the_runs_the_spread_rule_names():
    """#731: 3 runs when the first 3 agree within 5 percent, 5 when they spread more; the extra valid runs stay out of the figure."""
    rows = [r for r in _mixed() if r["workload"] != "q03"]
    q03 = sorted((r for r in _mixed() if r["workload"] == "q03"), key=lambda r: r["t0"])
    assert len(q03) >= 5
    cell = "sqlite/table_olap/tpch_small/q03@-"
    rule = {"needed": {cell: 3}, "needed_spread": 5, "spread_limit": 0.05}

    def with_ms(ms):
        out = []
        for r, m in zip(q03, ms):
            out.append(dict(r, metrics=dict(r["metrics"], median_ms=m)))
        return rows + out

    tight = analyze.verdicts(with_ms([100.0, 101.0, 102.0, 500.0, 500.0]), None, rule)["cells"][cell]
    assert tight["n"] == 3 and tight["n_valid"] == 5 and not tight["short"] and len(tight["runs_used"]) == 3
    loose = analyze.verdicts(with_ms([100.0, 104.0, 108.0, 100.0, 100.0]), None, rule)["cells"][cell]
    assert loose["n"] == 5 and loose["n_valid"] == 5


def test_the_analysis_reads_the_saved_rule_and_an_old_schedule_as_before():
    rows = [r for r in _mixed() if r["workload"] != "q03"]
    q03 = sorted((r for r in _mixed() if r["workload"] == "q03"), key=lambda r: r["t0"])
    four = rows + q03[:4]
    cell = "sqlite/table_olap/tpch_small/q03@-"
    old = {"needed": {cell: 5}}  # planned before #689: 5 for every cell, no spread keys
    new = {"needed": {cell: 3}, "needed_spread": 5, "spread_limit": 10.0}  # a limit no spread reaches: 3 owed
    assert analyze.verdicts(four, None, old)["cells"][cell]["short"]  # 4 of 5
    assert analyze.verdicts(four)["cells"][cell]["short"]  # no schedule given is the old rule too
    assert not analyze.verdicts(four, None, new)["cells"][cell]["short"]  # 4 of 3
    assert not analyze.verdicts(q03[:0] + rows + q03[:5], None, old)["cells"][cell]["short"]


def test_plan_refuses_a_nonpositive_needed_and_a_spread_below_it():
    import argparse as ap

    for kw in ({"needed": 0}, {"needed": 3, "needed_spread": 2}, {"spread_limit": -0.1}):
        with pytest.raises(SystemExit, match="--"):
            core.sq.needed_kwargs(ap.Namespace(**dict({"needed": 3, "needed_spread": 5, "spread_limit": 0.05}, **kw)))
    assert core.sq.needed_kwargs(ap.Namespace(needed=5, needed_spread=5, spread_limit=0.05))["needed"] == 5


def test_child_python_per_backend(tmp_path):
    """#794: `MMDB_CHILD_PYTHON` gives a cell its own interpreter, so the two embedded ArcadeDB wheels each have an environment in one mixed pass."""
    import json
    import sys

    import table_driver as td

    fake = tmp_path / "python"
    fake.write_text("")
    env = {td.CHILD_PYTHON_ENV: json.dumps({"arcadedb_embedded_native": str(fake)})}
    assert td.child_python({"backend": "arcadedb_embedded_native"}, env) == str(fake)
    assert td.child_python({"backend": "sqlite"}, env) == sys.executable
    assert td.child_python({"backend": "sqlite"}, {}) == sys.executable
    gone = {td.CHILD_PYTHON_ENV: json.dumps({"x": str(tmp_path / "none")})}
    try:
        td.child_python({"backend": "x"}, gone)
        raise AssertionError("a missing interpreter must refuse")
    except RuntimeError:
        pass


@pytest.mark.parametrize(
    "name", ["arcadedb_server", "arcadedb_server_native", "arcadedb_embedded", "arcadedb_embedded_native"]
)
def test_a_select_star_row_of_arcadedb_is_in_column_order_whatever_order_the_record_has(monkeypatch, name):
    """The server's JSON answer and the native embedded build's record do not keep the column order, and the lane compares a row by position: `point_read` was `wrong`."""

    doc = {"o_orderstatus": "O", "o_clerk": "c", "o_cust": "#4:2", "o_orderdate": "1996-01-02", "o_shippriority": 0, "o_custkey": 370,
           "o_totalprice": 172799.49, "o_orderkey": 1, "o_comment": "x", "o_orderpriority": "5-LOW", "@rid": "#7:0", "@type": "orders"}  # fmt: skip
    want = (1, 370, "O", 172799.49, "1996-01-02", "5-LOW", "c", 0, "x")
    eng = engines.ENGINES[name](cpus="0-3", mem_gb=3)
    if "server" in name:
        monkeypatch.setattr(eng, "run", lambda sql, params=None, language="sql": [doc])
    else:
        eng.db = SimpleNamespace(query=lambda language, sql, *params: SimpleNamespace(to_list=lambda: [doc]))
    (got,) = eng.fetch("SELECT * FROM orders WHERE o_orderkey = ?", (1,))
    assert got == want + ("#4:2",)  # the link property after the columns
    assert cells._same_row(got, want)
    assert eng.fetch("SELECT o_clerk FROM orders")[0][:2] == ("O", "c")  # any other statement is left as it comes
