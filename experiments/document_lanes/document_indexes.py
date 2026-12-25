"""The one list of indexes of the document lane (humemai/mmdbbench#880), written down once and read by every engine class.

The rule: the filter columns of a query, then its sort column, then `id`, wherever the engine can use that column in the index. Equality filters come first, then the sort, then the range
(the order the MongoDB manual gives for compound indexes, and the order every B-tree engine can use). Each engine class builds its own spelling of these entries (an expression index, a
property, a persistent index, a `DEFINE INDEX`) from `LIST`, and where it cannot build an entry, or cannot use a column, it names the entry in its `index_limits()` with the reason, so the
reader of the page sees it. `EXPLAIN` of the predicate on every engine is in `docs`/the pull request of #880 (the plan table); the engine's own plan tool says whether the index is used.

  name       fields (in order)                                        queries
  ix_ty      type, publication_year, cited_by_count, id               D08 (two equalities, the ranked column, then id), D07a (two equalities, then a range on cited_by_count)
  ix_cbc     cited_by_count, id                                       D09 (range; the sort by id follows the range)
  ix_oa      open_access.oa_status, id, publication_year              D10 (equality, the sort column id, then the range on publication_year)
  ix_doi     ids.doi, id                                              D13 (an anchored prefix, a range of the first column)
  ix_topics  topics[*].id, id                                         D11 (one entry per element of the array of topics)
  ix_year    publication_year                                         D16 (equality)
  ix_date    publication_date                                         D18 (range)
  ix_authors authorships[*].countries, .is_corresponding, id          D15 (two conditions on one element of the array)

`id` alone (the primary key) is not in the list: every engine has it as the key of the work.

Direction. D08 sorts by `cited_by_count` DESC and then `id` ascending. An engine whose indexes have a direction per column (SQLite, PostgreSQL, MongoDB) declares `cited_by_count` of `ix_ty`
descending (`DESC`), because an ascending column and an ascending `id` cannot answer a mixed order from the index (MongoDB: the manual's sort rule). An engine whose indexes are ascending only
(ArcadeDB, ArangoDB, SurrealDB) builds the entry ascending and its plan says what it does with the sort.
"""

# name, fields, the queries it serves
LIST = [
    ("ix_ty", ("type", "publication_year", "cited_by_count", "id"), "D08, D07a"),
    ("ix_cbc", ("cited_by_count", "id"), "D09"),
    ("ix_oa", ("open_access.oa_status", "id", "publication_year"), "D10"),
    ("ix_doi", ("ids.doi", "id"), "D13"),
    ("ix_topics", ("topics[*].id", "id"), "D11"),
    ("ix_year", ("publication_year",), "D16"),
    ("ix_date", ("publication_date",), "D18"),
    ("ix_authors", ("authorships[*].countries", "authorships[*].is_corresponding", "id"), "D15"),
]
BY_NAME = {n: f for n, f, _ in LIST}
DESC = {
    "ix_ty": {"cited_by_count"}
}  # per entry, the fields that an engine with directional indexes declares descending


ARRAYS = (
    "ix_topics",
    "ix_authors",
)  # the entries over an array of objects: a B-tree on an expression cannot build them


def fields(name):
    return BY_NAME[name]


def describe(fmt=lambda f: ", ".join(f)):
    """`name(fields): queries` lines, one per entry, for the load record of an engine."""
    return [f"{n}({fmt(f)}): {q}" for n, f, q in LIST]
