"""The build settings of every vector index the benchmark creates, in the vector tests and in every other test with a vector index (humemai/mmdbbench#1315).

32-bit vectors and no codes, at most 32 links a vector on the bottom layer, build effort 100. Every value is passed explicitly. pgvector, Qdrant, SurrealDB, Neo4j, Elasticsearch,
MongoDB, and LadybugDB take the bottom layer as twice their link setting (LadybugDB names both layers), so M = 16; ArcadeDB and HumemDB do not double. Standard library only: every test
reads this module, in whatever container it runs.
"""

import re

M, DEGREE, BUILD_EFFORT = 16, 32, 100

# a saved store or choice of search effort belongs to the index settings it was made under
TAG = f"32bit-d{DEGREE}-b{BUILD_EFFORT}"

ARCADE_METADATA = f'"maxConnections": {DEGREE}, "beamWidth": {BUILD_EFFORT}, "quantization": "NONE"'
SURREAL_HNSW = f"TYPE F32 EFC {BUILD_EFFORT} M {M}"
PGVECTOR_WITH = f"WITH (m = {M}, ef_construction = {BUILD_EFFORT})"
HUMEMDB_OPTIONS = (
    f"`vector.quantization.bits`: 32, `vector.max_degree`: {DEGREE}, `vector.build_list_size`: {BUILD_EFFORT}"
)
NEO4J_OPTIONS = (
    f"`vector.quantization.type`: 'NONE', `vector.hnsw.m`: {M}, `vector.hnsw.ef_construction`: {BUILD_EFFORT}"
)
LADYBUG_OPTIONS = f"mu := {M}, ml := {DEGREE}, efc := {BUILD_EFFORT}"
QDRANT_HNSW = {"m": M, "ef_construct": BUILD_EFFORT, "indexing_effort": "medium"}
ELASTIC_INDEX_OPTIONS = {"type": "hnsw", "m": M, "ef_construction": BUILD_EFFORT}
MONGODB_VECTOR_FIELD = {"quantization": "none", "hnswOptions": {"maxEdges": M, "numEdgeCandidates": BUILD_EFFORT}}


def humemdb_index_settings(cx, index):
    """What HumemDB's index reports of itself (its own settings table; it leaves `max_degree` out when it is the default of 32)."""
    return dict(
        cx.execute(
            f"SELECT k, v FROM humemdb_vector_{index}_meta WHERE k IN ('bits', 'max_degree', 'build_list_size')"
        ).fetchall()
    )


def arcadedb_index_settings(rows, name):
    """What ArcadeDB's catalog (the rows of `SELECT FROM schema:indexes`) reports of the index `name`; raises when it is not the benchmark's."""
    meta = next((r["metadata"] for r in rows if r.get("name") == name and r.get("metadata")), None)
    if meta is None:
        raise RuntimeError(f"ArcadeDB's catalog has no settings of the vector index {name}")
    got = {k: str(meta.get(k)) for k in ("maxConnections", "beamWidth", "quantization", "encoding")}
    want = dict(maxConnections=str(DEGREE), beamWidth=str(BUILD_EFFORT), quantization="NONE", encoding="FLOAT32")
    if got != want:
        raise RuntimeError(f"the vector index {name} was read back as {got}, not {want}")
    return got


def ladybug_index_settings(cx, table, index):
    """What LadybugDB's catalog reports: `mu`, `ml`, and `efc` from the definition `SHOW_INDEXES` keeps, and the column's type from `TABLE_INFO` (its vector index
    has no quantization option and reports none); raises when it is not the benchmark's."""

    def rows(statement):
        res = cx.execute(statement)
        while res.has_next():
            yield res.get_next()

    found = [
        r
        for r in rows("CALL SHOW_INDEXES() RETURN table_name, index_name, property_names, index_definition")
        if r[:2] == [table, index]
    ]
    if len(found) != 1:
        raise RuntimeError(f"LadybugDB lists {len(found)} indexes named {index} on {table}")
    _, _, (column,), definition = found[0]
    got = {k: int(v) for k, v in re.findall(r"\b(mu|ml|efc) := (\d+)", definition)}
    column_type = next(r[0] for r in rows(f"CALL TABLE_INFO('{table}') RETURN type, name") if r[1] == column)
    if got != {"mu": M, "ml": DEGREE, "efc": BUILD_EFFORT} or not column_type.startswith("FLOAT["):
        raise RuntimeError(
            f"the vector index {index} was read back as {definition!r} on a {column_type} column, not the benchmark's settings"
        )
    return {**got, "column_type": column_type, "index_definition": definition}


class HumemDBSearchList:
    """HumemDB takes its search effort as `search_list_size`, a setting of the handle (of the server's start for `humemdb serve`): a new value opens the handle again."""

    search_list_size = None  # the engine's default until a test chooses one

    def set_search_list(self, value):
        value = int(value)
        if value == self.search_list_size:
            return
        if self.cx is not None:
            self.cx.close()
            self.cx = None
        self._before_new_search_list()
        self.search_list_size = value
        self._connect(self.path)

    def _before_new_search_list(self):
        """A server takes the value at its start, so it stops here; a file handle needs nothing."""
