"""A stand-in for the official TPC-H `dbgen` and `qgen`, built from DuckDB's own `tpch` extension (humemai/mmdbbench#328).

The official tools are only given out through the registration form at tpc.org, and their EULA says not to re-host them, so a CI runner cannot fetch them
and the table lanes' smoke could not run there. This module produces what `table_cli.py smoke-data` produces from them, at SF 0.01, from DuckDB:

  data/<table>.tbl        the eight tables in the dbgen format (`|` separated, a `|` at the end of every line)
  updates/                the refresh sets: orders.tbl.u1 and u2, lineitem.tbl.u1 and u2, delete.1 and delete.2 (see `refresh_sets`)
  queries-validation/qN.sql   the 22 queries in the TEXT FORM OF `qgen -d`, not in DuckDB's form (see `qgen_text`)
  inputs.json             the manifest (SHA-256 of every file), dataset `tpch-standin-duckdb`

and checks the bridge before it returns: DuckDB runs each query text the way the lane runs it (the lane's own `load_queries` and `apply_form`) on the
generated data, and its answer must equal the expected answer that DuckDB ships for SF 0.01 (`tpch_answers()`), in two forms: the form the DuckDB class
tries first, and the form that folds the date arithmetic (`fold-date-arith`, the rule that the SQLite and ArcadeDB classes use). The second one is what proves
that the dates `qgen_text` writes as `date '1998-12-01' - interval '90' day (3)` fold back to the dates of DuckDB's own text.

What it is not: the rows are DuckDB's generator's, not `dbgen`'s (same schema, same scale rules, other random streams), the refresh sets are copies of
existing orders under new keys, and the query text is DuckDB's, reshaped. A smoke on this data says that an adapter loads, answers the 22 queries and runs the
write cells. It never says anything about the engines' speed, and no row made from it is published. The study runs on the official tool's data.
"""

import datetime
import json
import os
import re

import table_core as core
import table_tpch as tpch

SF = "0.01"
DATASET = "tpch-standin-duckdb"


# ---------------------------------------------------------------- the query text

_DATE = r"(?:date\s+'(\d{4}-\d{2}-\d{2})'|CAST\('(\d{4}-\d{2}-\d{2})' AS date\))"
_RANGE = re.compile(r"(\w+)\s*>=\s*" + _DATE + r"\s+AND\s+(\w+)\s*<\s*" + _DATE, re.I)
_ONE = re.compile(_DATE, re.I)
_LIMIT = re.compile(r"\n\s*LIMIT\s+(\d+)\s*;\s*$", re.I)


def _span(d1, d2):
    """(n, unit) such that d1 + interval 'n' unit == d2, whole years or whole months."""
    a, b = datetime.date.fromisoformat(d1), datetime.date.fromisoformat(d2)
    months = (b.year - a.year) * 12 + b.month - a.month
    if a.day != b.day or months <= 0:
        raise ValueError(f"no whole-month span from {d1} to {d2}")
    return (months // 12, "year") if months % 12 == 0 else (months, "month")


def qgen_text(n, duck):
    """DuckDB's text of query `n` as `qgen -d` writes it: `date '...'` literals, `date '...' + interval 'k' unit` where the specification has an interval, the
    discount bounds of Q6 as `0.06 - 0.01` and `0.06 + 0.01`, the Oracle `where rownum <= N;` line for the row limit, and Q15 as create view, select, drop view.
    Everything else (extract, substring, the joins) is the same text in both."""
    if n == 15:
        return _Q15
    t = duck.strip()
    m = _LIMIT.search(t)
    if m:
        t = t[: m.start()] + f"\nwhere rownum <= {m.group(1)};"

    def span(m):
        d1, d2 = m.group(2) or m.group(3), m.group(5) or m.group(6)
        k, unit = _span(d1, d2)
        return f"{m.group(1)} >= date '{d1}'\n    AND {m.group(4)} < date '{d1}' + interval '{k}' {unit}"

    t = _RANGE.sub(span, t)
    t = _ONE.sub(lambda m: f"date '{m.group(1) or m.group(2)}'", t)
    if n == 1:
        t = t.replace("date '1998-09-02'", "date '1998-12-01' - interval '90' day (3)")
    if n == 6:
        t = re.sub(r"BETWEEN\s+0\.05\s+AND\s+0\.07", "BETWEEN 0.06 - 0.01\n    AND 0.06 + 0.01", t)
    return t if t.rstrip().endswith(";") else t.rstrip() + ";"


_Q15 = """create view revenue0 (supplier_no, total_revenue) as
    select
        l_suppkey,
        sum(l_extendedprice * (1 - l_discount))
    from
        lineitem
    where
        l_shipdate >= date '1996-01-01'
        and l_shipdate < date '1996-01-01' + interval '3' month
    group by
        l_suppkey;

select
    s_suppkey,
    s_name,
    s_address,
    s_phone,
    total_revenue
from
    supplier,
    revenue0
where
    s_suppkey = supplier_no
    and total_revenue = (
        select
            max(total_revenue)
        from
            revenue0
    )
order by
    s_suppkey;

drop view revenue0;
"""


# ---------------------------------------------------------------- data files


def _fmt(v):
    return "" if v is None else str(v)


def write_tbl(path, rows):
    """The dbgen line format: fields joined by `|`, one `|` after the last."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write("|".join(_fmt(v) for v in r) + "|\n")


def refresh_sets(cx, n_new=15):
    """dbgen's `-U 2` writes, for each of two update sets, `SF * 1500` new orders with their line items (`orders.tbl.uN`, `lineitem.tbl.uN`) and as many order
    keys to delete (`delete.N`). The stand-in copies existing orders under unused keys, so every foreign key is valid, and takes the keys to delete from existing
    orders. The two sets share no key, and none of the new keys exists in the base tables. Returns {file name: rows}."""
    top = cx.execute("select max(o_orderkey) from orders").fetchone()[0]
    ords = cx.execute("select * from orders order by o_orderkey").fetchall()
    lines = {}
    for r in cx.execute("select * from lineitem order by l_orderkey, l_linenumber").fetchall():
        lines.setdefault(r[0], []).append(r)
    out = {}
    step = max(1, len(ords) // (4 * n_new))
    for u in (1, 2):
        new_o, new_l = [], []
        for i in range(n_new):
            src = ords[(2 * i + (u - 1)) * step]
            key = top + 32 * (n_new * (u - 1) + i + 1)
            new_o.append((key,) + tuple(src[1:]))
            for li in lines[src[0]]:
                new_l.append((key,) + tuple(li[1:]))
        out[f"orders.tbl.u{u}"], out[f"lineitem.tbl.u{u}"] = new_o, new_l
        out[f"delete.{u}"] = [(ords[(2 * i + 1 - (u - 1)) * step + 1][0],) for i in range(n_new)]
    return out


def build(data_root, sf=SF, log=print):
    """Write the stand-in data root and its manifest, check the bridge, return the manifest. Raises when DuckDB's answers differ from its own expected ones."""
    import duckdb

    cx = duckdb.connect()
    cx.execute("INSTALL tpch")
    cx.execute("LOAD tpch")
    cx.execute(f"CALL dbgen(sf={sf})")
    for sub in ("data", "updates", "queries-validation"):
        os.makedirs(os.path.join(data_root, sub), exist_ok=True)
    for t in tpch.LOAD_ORDER:
        cols = ", ".join(c for c, _ in tpch.TABLES[t])
        write_tbl(os.path.join(data_root, "data", f"{t}.tbl"), cx.execute(f"select {cols} from {t}").fetchall())
    for name, rows in refresh_sets(cx).items():
        write_tbl(os.path.join(data_root, "updates", name), rows)
    duck = {n: q for n, q in cx.execute("select query_nr, query from tpch_queries()").fetchall()}
    for n in range(1, 23):
        with open(os.path.join(data_root, "queries-validation", f"q{n}.sql"), "w", encoding="utf-8") as fh:
            fh.write(qgen_text(n, duck[n]) + "\n")
    problems = check_bridge(cx, os.path.join(data_root, "queries-validation"), float(sf))
    if problems:
        raise SystemExit("the stand-in disagrees with DuckDB's expected answers:\n  " + "\n  ".join(problems))
    log(f"bridge checked: 22 queries, two forms each, equal to the expected answers of DuckDB at SF {sf}")
    rels = [f"data/{t}.tbl" for t in tpch.LOAD_ORDER] + [
        f"updates/{f}" for f in sorted(os.listdir(os.path.join(data_root, "updates")))
    ]
    rels += [f"queries-validation/q{n}.sql" for n in range(1, 23)]
    man = core.make_manifest(data_root, rels)
    man.update({"dataset": DATASET, "scale": f"tpch_sf{sf}"})
    with open(os.path.join(data_root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1)
    return man


def _answer_rows(text):
    """The rows of one `tpch_answers()` text: a header line, then `a|b|c`. An empty field is NULL (Q17 at SF 0.01 is one NULL row: no part of Brand#23 in a
    MED BOX has line items at this scale), which the kit's `parse_answer_file` would drop as a blank line."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [[x if x != "" else None for x in ln.split("|")] for ln in lines[1:]]


def check_bridge(cx, qdir, sf):
    """Problems (empty is fine): for every query, the lane's own reading of the file (`load_queries`, `apply_form`) answers like `tpch_answers()` in the DuckDB
    class's first form and in the date-folding form."""
    want = {
        n: _answer_rows(a)
        for n, a in cx.execute("select query_nr, answer from tpch_answers() where scale_factor = ?", [sf]).fetchall()
    }
    qs = tpch.load_queries(qdir)
    out = []
    for n in range(1, 23):
        for form in ("interval-precision", "interval-precision+fold-date-arith"):
            stmts = tpch.apply_form(qs[n]["stmts"], form)
            try:
                rows = None
                for s in stmts:
                    got = (
                        cx.execute(s).fetchall() if s.lstrip().lower().startswith(("select", "with")) else cx.execute(s)
                    )
                    rows = got if isinstance(got, list) else rows
            except Exception as e:
                out.append(f"q{n} [{form}]: {type(e).__name__}: {str(e)[:200]}")
                continue
            ok, note = core.rows_equal([[str(v) if v is not None else None for v in r] for r in rows], want[n])
            if not ok:
                out.append(f"q{n} [{form}]: {note}")
    return out
