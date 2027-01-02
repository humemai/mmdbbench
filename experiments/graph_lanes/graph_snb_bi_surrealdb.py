"""SurrealDB in the SNB BI cells of the graph OLAP lane (humemai/mmdbbench#993): the whole SNB schema in SurrealDB's own graph model and the 20 queries in SurrealQL
(`snb_bi_queries/surrealdb/`). Both arms, embedded and served, share this class in front of the lane's class of the arm.

Model: one table per node label, its record id the LDBC id; one `TYPE RELATION` table per relationship type, so every hop is a graph arrow; `knows` is stored once per DIRECTION,
as the lane's SurrealDB class does. Instants and birthdays are `datetime`, a missing value is an absent field. Indexes after the load: the names the queries look up and the
creation dates they filter on. The weights of BI19 and BI20 are relation tables built after the load by SurrealQL, as the official run precomputes them.

`register` is not called here: `graph_snb_bi` does it.
"""

import os
import re

import graph_engine_surrealdb as surreal
import graph_snb as snb
import graph_snb_bi as bi
import snb_data as sd
import memory_peak  # noqa: E402

# relation table -> ([IN tables], [OUT tables]), from the schema
RELATIONS = {}
for _name, _type, _src, _dst, _prop in sd.EDGES:
    _ends = RELATIONS.setdefault(_type.lower(), ([], []))
    for _end, _label in zip(_ends, (_src, _dst)):
        if _label.lower() not in _end:
            _end.append(_label.lower())

INDEXES = [
    ("ix_tag_name", "tag", "name"),
    ("ix_tagclass_name", "tagclass", "name"),
    ("ix_country_name", "country", "name"),
    ("ix_company_name", "company", "name"),
    ("ix_post_created", "post", "creationDate"),
    ("ix_comment_created", "comment", "creationDate"),
    ("ix_forum_created", "forum", "creationDate"),
    ("ix_person_first_name", "person", "firstName"),
    ("ix_knows_created", "knows", "creationDate"),
]
INSTANTS = ("creationDate", "joinDate", "birthday")
PRECOMPUTED = ("bi-19-create-graph", "bi-20-create-graph")


def surql_file(name):
    with open(os.path.join(bi.QUERIES, "surrealdb", name + ".surql"), encoding="utf-8") as fh:
        return fh.read()


class BiSurreal(bi.Bi, surreal.SurrealGraphMixin):
    PORT = "surrealdb"
    QUERY_FORM = "surql"

    def index_plan(self):
        return [
            "every node table: the record id is the key",
            *[f"{table}({field})" for _, table, field in INDEXES],
            "the graph pointers of the RELATION tables (automatic)",
            "the weights of BI19 and BI20 as relation tables",
            "created after the load, inside the clock of the load",
        ]

    def _insert(self, text, records):
        for chunk in sd.batched(records, surreal.BATCH):
            self._retry(text, {"rows": chunk})

    def _load_data(self, data_dir):
        rid = surreal._rid
        for label in sd.NODES:
            self._retry(f"DEFINE TABLE {label.lower()} SCHEMALESS")
        for table, (ins, outs) in RELATIONS.items():
            self._retry(f"DEFINE TABLE {table} TYPE RELATION IN {'|'.join(ins)} OUT {'|'.join(outs)} SCHEMALESS")
        for label in sd.NODES:
            names = [c for c, _ in sd.columns(label)]
            table = label.lower()
            self._insert(
                f"INSERT INTO {table} $rows RETURN NONE",
                (
                    {
                        c: rid(table, v) if c == "id" else bi.instant(v) if c in INSTANTS else v
                        for c, v in zip(names, r)
                        if v is not None
                    }
                    for r in sd.rows(data_dir, label)
                ),
            )
        for name, etype, src, dst, prop in sd.EDGES:
            table, a, b = etype.lower(), src.lower(), dst.lower()

            def edges(name=name, table=table, a=a, b=b, prop=prop):
                for r in sd.rows(data_dir, name):
                    extra = {prop: bi.instant(r[2]) if prop in INSTANTS else r[2]} if prop else {}
                    yield {"in": rid(a, r[0]), "out": rid(b, r[1]), **extra}
                    if table == "knows":
                        yield {"in": rid(b, r[1]), "out": rid(a, r[0]), **extra}

            self._insert(f"INSERT RELATION INTO {table} $rows RETURN NONE", edges())
        memory_peak.stage("index")
        for name, table, field in INDEXES:
            self._define_index(name, table, field)
        memory_peak.stage("finish")
        for name in PRECOMPUTED:
            with surreal.surreal_common.verify_timeout(self.cx):  # part of the load, not a measured query
                self._retry(surql_file(name))
        counts = memory_peak.aside("check", self.snb_counts)
        snb.check_counts(f"{self.name} load", counts, snb.manifest_counts(data_dir))
        return counts

    def snb_counts(self):
        def one(table):
            with surreal.surreal_common.verify_timeout(self.cx):
                r = self._last(f"SELECT count() AS n FROM {table} GROUP ALL")
            return int(r[0]["n"]) if r else 0

        out = {label: one(label.lower()) for label in sd.NODES}
        out.update({t: one(t.lower()) for t in sd.TYPES})
        out["KNOWS"] //= 2  # one record per direction
        return out

    def params_of(self, params):
        return {k: bi.instant(v) if k in bi.TEMPORAL_PARAMS else v for k, v in params.items()}

    def rewrite_of(self, q):
        return re.search(r"^-- rewrite: (.*)$", surql_file(f"bi-{q[2:]}"), re.M).group(1)

    def bi_rows(self, q, params):
        return self._last(surql_file(f"bi-{q[2:]}"), self.params_of(params))

    def surql(self, q, params):
        return self.answer(q, params)
