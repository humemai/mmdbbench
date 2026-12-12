"""The stand-in for dbgen and qgen (experiments/table_lanes/table_standin.py): the text and file-format parts. The DuckDB run that checks the bridge is the adapter smoke's job."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import table_standin as st  # noqa: E402
import table_tpch as tpch  # noqa: E402

Q4 = """SELECT
    o_orderpriority,
    count(*) AS order_count
FROM
    orders
WHERE
    o_orderdate >= CAST('1993-07-01' AS date)
    AND o_orderdate < CAST('1993-10-01' AS date)
GROUP BY
    o_orderpriority
LIMIT 100;
"""


def test_span_is_whole_years_or_months():
    assert st._span("1994-01-01", "1995-01-01") == (1, "year")
    assert st._span("1993-07-01", "1993-10-01") == (3, "month")
    assert st._span("1995-09-01", "1995-10-01") == (1, "month")


def test_qgen_text_writes_the_interval_and_the_row_limit_as_qgen_does_and_the_rules_fold_it_back():
    t = st.qgen_text(4, Q4)
    assert (
        "o_orderdate >= date '1993-07-01'" in t
        and "date '1993-07-01' + interval '3' month" in t
        and "where rownum <= 100;" in t
    )
    q = tpch.apply_form([x for x in t.split(";") if x.strip()][:1], "interval-precision+fold-date-arith")[0]
    assert "'1993-07-01'" in q and "'1993-10-01'" in q and "interval" not in q


def test_q1_and_q6_use_the_specification_forms_and_q15_is_a_view_script():
    q1 = st.qgen_text(1, "SELECT 1 FROM lineitem WHERE l_shipdate <= CAST('1998-09-02' AS date)")
    assert "date '1998-12-01' - interval '90' day (3)" in q1
    folded = tpch.apply_form([q1.rstrip(";")], "interval-precision+fold-date-arith")[0]
    assert folded.endswith("'1998-09-02'")
    q6 = st.qgen_text(6, "SELECT 1 WHERE l_discount BETWEEN 0.05\n    AND 0.07")
    assert "0.06 - 0.01" in q6 and "0.06 + 0.01" in q6
    stmts = [s.strip() for s in st.qgen_text(15, "").split(";") if s.strip()]
    assert [s.split()[0] for s in stmts] == ["create", "select", "drop"]


def test_the_limit_line_is_read_by_the_lane_loader(tmp_path):
    for n in range(1, 23):
        (tmp_path / f"q{n}.sql").write_text("select 1;\n")
    (tmp_path / "q2.sql").write_text(st.qgen_text(2, "SELECT a FROM t ORDER BY a\nLIMIT 100;"))
    q = tpch.load_queries(str(tmp_path))
    assert q[2]["limit"] == 100 and q[2]["stmts"][-1].endswith("limit 100")


def test_tbl_lines_end_with_the_delimiter_and_null_answers_stay_null(tmp_path):
    p = tmp_path / "x.tbl"
    st.write_tbl(str(p), [(1, "a", None), (2, "b c", 3)])
    assert p.read_text() == "1|a||\n2|b c|3|\n"
    assert st._answer_rows("avg_yearly\n\n") == [[None]]
    assert st._answer_rows("a|b\n1|2\n3|\n") == [["1", "2"], ["3", None]]
