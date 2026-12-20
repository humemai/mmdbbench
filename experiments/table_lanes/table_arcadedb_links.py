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

import table_arcadedb_queries as aq
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch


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
        return {"layout": self.LINK_LAYOUT, "links": [f"{c}.{p} -> {par}" for c, p, par, _ in aq.LINKS]}
