"""What the four ArcadeDB table-lane classes share (`ArcadeEngine` in `table_engines.py`, `ArcadeServerEngine` in `table_engine_arcadedb_server.py`, and their native builds; humemai/mmdbbench#851):
the form `sql-links` and the load of the record links. The queries are in `table_arcadedb_queries.py` (pure text).

  forms     the standard SQL forms of the lane first (they answer Q1 and Q6; ArcadeDB's SQL has no ad hoc `JOIN`, `HAVING` or `EXISTS`), then `sql-links`: the ArcadeDB SQL of the
            same query over the record links that the load stores. A query keeps the first form whose answer equals the oracle's, so a wrong answer is never accepted.
  script    `table_tpch.apply_form` gives the form `sql-links` as the marker line `LINK_MARK` followed by the lane's text of the query (the parameters it must hold are checked against it,
            `table_native.check_params`); the class then runs its own text of query `query_no`.
  load      parents first (`table_tpch.LOAD_ORDER`): after a parent table is stored its unique key and record id are read back in pages (`table_arcadedb_queries.read_rid_map`), and each
            child row carries the record id of its parents in its link properties. A record id is the address of a stored record, so no row is looked up again by key at load.
  insert    the OLTP cells that insert (`insert`, `tpch_rf1`) store the links of the row as well, so the cost of keeping them is in the write figures of the same layout.
"""

import re

import table_arcadedb_queries as aq
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch


# money and rates `DECIMAL`, a date `DATE`, a time stamp `DATETIME` (https://docs.arcadedb.com/arcadedb/reference/datatypes.html)
TYPES = {"int": "LONG", "dec": "DECIMAL", "text": "STRING", "date": "DATE", "rate": "DECIMAL", "stamp": "DATETIME"}


def bind(cols, row):
    """A row of `read_table(..., as_decimal=True)` as {column: value}, the dates and time stamps as the text ArcadeDB reads into `DATE` and `DATETIME`."""
    doc = {}
    for (c, k), v in zip(cols, row):
        if v is not None and k == "date":
            v = v.date().isoformat()
        elif v is not None and k == "stamp":
            v = v.strftime("%Y-%m-%d %H:%M:%S")
        doc[c] = v
    return doc


SELECT_STAR = re.compile(r"\s*SELECT \* FROM (\w+)", re.IGNORECASE)


def row_of(doc):
    """A record of an answer as a row; the embedded engine gives a `DATE` as a `date`."""
    return tuple(nat.plain(v) for v in doc.values())


def star_rows(sql, docs):
    """The documents of a `SELECT *` over a table of the lane as tuples in the table's column order, with whatever else a document holds (the lane's link properties)
    after it; None for every other statement. A whole record has no column order over HTTP (a JSON object) or in the native embedded build's answer, and the lane
    compares a row by position. A named select list keeps its order in all four builds."""
    m = SELECT_STAR.match(sql)
    if not m or m[1] not in tpch.TABLES:
        return None
    cols = [c for c, _ in tpch.TABLES[m[1]]]
    return [
        tuple(nat.plain(d.get(c)) for c in cols)
        + tuple(v for k, v in d.items() if k not in cols and not k.startswith("@"))
        for d in docs
    ]


class ArcadeLinks:
    """Put before `table_engines.Engine` in the bases. The class defines `link_docs(language, text)`, the records of one statement."""

    LINK_LAYOUT = aq.LAYOUT

    def forms(self):
        return super().forms() + [aq.LINK_FORM]

    def script(self, stmts):
        if stmts and stmts[0] == tpch.LINK_MARK:
            return self.run_links(self.query_no, stmts[1:])
        return super().script(stmts)

    def run_links(self, n, stmts):
        nat.check_params(n, stmts, mq.QUERIES[n][4])
        if n not in aq.QUERIES:
            raise nat.CannotExpress(f"q{n}: no ArcadeDB SQL over links is written for this query")
        language, text = aq.QUERIES[n]
        _, _, cols, scalar, _ = mq.QUERIES[n]
        return nat.to_rows(self.link_docs(language, text), cols, scalar)

    def is_syntax_error(self, exc):
        return isinstance(exc, nat.CannotExpress) or super().is_syntax_error(exc)

    def insert_sql(self, table):
        return aq.insert_sql(table, [c for c, _ in tpch.TABLES[table]])

    def link_fields(self):
        """What the row says about the layout of the load."""
        if self.schema is not tpch:  # TPC-C: no links
            return {}
        return {"layout": self.LINK_LAYOUT, "links": [f"{c}.{p} -> {par}" for c, p, par, _ in aq.LINKS]}
