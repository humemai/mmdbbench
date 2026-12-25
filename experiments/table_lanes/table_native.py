"""The shared part of the table-lane classes whose engine does not take the lane's SQL text (MongoDB, ArangoDB, SurrealDB; humemai/mmdbbench#328).

The lane's statements are SQL: the 22 TPC-H queries (`queries-validation/qN.sql`) and a fixed list of OLTP statements (`table_cells.run_oltp`). An engine with another query language gets
its own translation of each, written in the engine's own module and run through the same qualification as every other class (the answer must equal the oracle's). This module holds what
those classes share:

  CannotExpress   raised by a translation that has no form in the engine's language. The reason has to come from the vendor documentation of the pinned version; the class says
                  so in its own text and the outcome is `cannot express` (any other error of the engine is an `error`, so a mistake of the translation is never reported as a limit of the engine).
  check_params    the translations hard-code the parameters of the validation queries (the values of `qgen -d`); each lists the literals it relies on, and the check fails (an `error`, not a
                  wrong answer) if the query text the lane gave does not hold them.
  NativeMixin     `forms()` is one form per engine (`mql`, `aql`, `surrealql`), `script()` runs the translation of the query the qualification or the cell has set (`query_no`), and the SQL
                  statements of the OLTP cells are parsed into seven operations that the class carries out natively (insert, insert many, get, increment, delete, count, aggregates).
  to_rows         documents to row tuples in the order of the query's select list.
"""

import datetime
import re

import table_tpch as tpch


class CannotExpress(Exception):
    """The engine's documented language has no form for this query. The message is the reason with the vendor page it comes from."""


def norm(stmts):
    return " ".join(" ".join(stmts).lower().split())


def check_params(n, stmts, tokens):
    """The translation of query `n` relies on these literals of the validation text (lower case); a text without one of them is another query or another parameter set.
    The official kit writes a fraction without its zero (`.06 - 0.01` in Q6), so the text is read with it (`0.06 - 0.01`)."""
    text = re.sub(r"(?<![\w.])\.(?=\d)", "0.", norm(stmts))
    missing = [t for t in tokens if t.lower() not in text]
    if missing:
        raise ValueError(f"q{n}: the query text does not hold the parameters the translation is written for: {missing}")


def date_plus(iso, days=0, months=0):
    """An ISO date plus days or months (the folded `date '...' + interval '...'` of the validation text, as the registered rule `fold-date-arith` folds it)."""
    d = datetime.date.fromisoformat(iso)
    if months:
        y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
        d = datetime.date(y, m + 1, d.day)
    return (d + datetime.timedelta(days=days)).isoformat()


def plain(v):
    """A stored date as the driver gives it (a `date`, a `datetime` at midnight, or SurrealDB's `PlainDate`) as the ISO text the lane's answers and
    update files hold. A time stamp with a time of day stays as it is, and SurrealDB's `Null` is `None`. For the answer checks only, after the clock: an
    engine returns what its driver gives."""
    import surreal_common  # here, as in the engines: this module imports without `experiments/` on the path

    v = surreal_common.unnull(v)
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time() else v
    if isinstance(v, datetime.date):
        return v.isoformat()
    return v.to_date().isoformat() if type(v).__name__ == "PlainDate" else v


def plain_rows(rows):
    """An answer's rows with `plain` values, the same for every engine. Never inside a timed section: it is the harness's work, not the database's."""
    return [tuple(plain(v) for v in r) for r in rows]


def to_rows(docs, cols, scalar=False):
    """Row tuples in the order of `cols`. A query with no GROUP BY (`scalar`) returns one row of NULLs when nothing matched, as SQL does."""
    rows = [tuple(d.get(c) for c in cols) for d in docs]
    if scalar and not rows:
        return [tuple(None for _ in cols)]
    return rows


# the OLTP statements of table_cells.run_oltp, parsed (the lane writes them with the placeholder `?`)
_OPS = [
    (re.compile(r"^INSERT INTO (\w+) VALUES"), lambda m: ("insert", m[1])),
    (
        re.compile(r"^SELECT count\(\*\), sum\((\w+)\), sum\((\w+)\) FROM (\w+)$"),
        lambda m: ("aggregates", m[3], ["*", m[1], m[2]]),
    ),
    (re.compile(r"^SELECT sum\((\w+)\) FROM (\w+)$"), lambda m: ("aggregates", m[2], [m[1]])),
    (re.compile(r"^SELECT count\(\*\) FROM (\w+)$"), lambda m: ("aggregates", m[1], ["*"])),
    (
        re.compile(r"^SELECT count\(\*\) FROM (\w+) WHERE (\w+) IN \(([\d, ]+)\)$"),
        lambda m: ("count_in", m[1], m[2], [int(x) for x in m[3].split(",")]),
    ),
    (re.compile(r"^SELECT \* FROM (\w+) WHERE (\w+) = \?$"), lambda m: ("get", m[1], m[2], None)),
    (re.compile(r"^SELECT (\w+) FROM (\w+) WHERE (\w+) = \?$"), lambda m: ("get", m[2], m[3], m[1])),
    (
        re.compile(r"^UPDATE (\w+) SET (\w+) = \2 ([+-]) (\d+) WHERE (\w+) = \?$"),
        lambda m: ("inc", m[1], m[2], (1 if m[3] == "+" else -1) * int(m[4]), m[5]),
    ),
    (re.compile(r"^DELETE FROM (\w+) WHERE (\w+) = \?$"), lambda m: ("delete", m[1], m[2])),
]


def parse_statement(sql):
    s = " ".join(sql.split())
    for rx, make in _OPS:
        m = rx.match(s)
        if m:
            return make(m)
    raise CannotExpress(f"no native form is written for the statement {s[:80]!r}")


class NativeMixin:
    """Put before `table_engines.Engine` in the bases. The class defines FORM and `query_pipeline(n, stmts)` (returns the rows of query n), and the seven `op_*` methods."""

    FORM = ""
    NATIVE = True
    query_no = None
    ph = "?"

    def forms(self):
        return [self.FORM]

    def script(self, stmts):
        if self.query_no is None:
            raise RuntimeError("the query number is not set")
        return self.run_query(self.query_no, stmts)

    def run_query(self, n, stmts):
        raise NotImplementedError

    def is_syntax_error(self, exc):
        return isinstance(exc, CannotExpress)

    def insert_sql(self, table):
        return f"INSERT INTO {table} VALUES"

    def _row_doc(self, table, params):
        return {c: v for (c, _), v in zip(tpch.TABLES[table], params)}

    def exec(self, sql, params=()):
        op = parse_statement(sql)
        if op[0] == "insert":
            return self.op_insert(op[1], [self._row_doc(op[1], params)])
        if op[0] == "inc":
            return self.op_inc(op[1], op[2], op[3], op[4], params[0])
        if op[0] == "delete":
            return self.op_delete(op[1], op[2], params[0])
        raise CannotExpress(f"{sql[:60]!r} is not a write")

    def many(self, sql, rows):
        op = parse_statement(sql)
        if op[0] != "insert":
            raise CannotExpress(f"{sql[:60]!r} is not an insert")
        self.op_insert(op[1], [self._row_doc(op[1], r) for r in rows])

    def fetch(self, sql, params=()):
        op = parse_statement(sql)
        if op[0] == "get":
            return self.op_get(op[1], op[2], params[0], op[3])
        if op[0] == "aggregates":
            return [tuple(self.op_aggregates(op[1], op[2]))]
        if op[0] == "count_in":
            return [(self.op_count_in(op[1], op[2], op[3]),)]
        raise CannotExpress(f"{sql[:60]!r} is not a read")

    # the seven operations of an engine class
    def op_insert(self, table, docs):
        raise NotImplementedError

    def op_get(self, table, keycol, key, col):
        raise NotImplementedError

    def op_inc(self, table, col, delta, keycol, key):
        raise NotImplementedError

    def op_delete(self, table, keycol, key):
        raise NotImplementedError

    def op_count_in(self, table, col, keys):
        raise NotImplementedError

    def op_aggregates(self, table, cols):
        """`*` is count(*), a column is sum(column); the values in the order asked."""
        raise NotImplementedError
