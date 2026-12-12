"""The OpenAlex works flattener: one declarative mapping, the flattener, the rebuild and the equivalence check (docs/next-design.md 3.1).

Everything here is the standard library only. The mapping is data (`WORKS`); the flattener, the rebuild, the generated mapping document
and every engine's schema read that one description, so they cannot drift apart.

Rules of the mapping (also printed in MAPPING.md):
  * one row of `works` per work; every array of the work becomes a child table keyed by the work id and the element position, every
    nested array inside a child row a grandchild table keyed by the parent's key and the element position;
  * a nested object of fixed shape is inlined as columns named `<object>_<field>`; a map (the `ids` object, the abstract inverted index)
    becomes a table of (key, value) rows;
  * values are kept as published: a JSON null is a SQL NULL, strings are not trimmed, dates stay text, numbers are not rounded;
  * a key the mapping does not know raises (no field is ever dropped), and so does a value of another type than the column's;
  * what a NULL column cannot say is written in the `shape_exceptions` column of the row it belongs to (NULL on almost every row): a key
    that is absent from the published object, an object or array that is null where the default is the object or the empty array;
  * the derived tables `institutions` and `topics` are dimension tables built from the first published copy of each id, in the order of
    (work id, position); they are not needed to rebuild the JSON, and the check verifies them against their rule.
"""

import gzip
import hashlib
import json
import os

KINDS = ("text", "int", "float", "bool", "json")
SHAPE = "shape_exceptions"


class MappingError(Exception):
    """The published record does not fit the mapping: an unknown key or a value of the wrong type. The build fails on it."""


# ---------------------------------------------------------------- the mapping nodes


class Scalar:
    def __init__(self, kind, col=None):
        assert kind in KINDS
        self.kind, self.col = kind, col


class Obj:
    """A nested object of fixed shape, inlined as columns of the enclosing row (nullable: a null is recorded in shape_exceptions)."""

    def __init__(self, **fields):
        self.fields = fields


class Rows:
    """An array of objects: one child table. `pos_prefix` names the position column grandchildren carry (`<pos_prefix>_pos`)."""

    def __init__(self, table, pos_prefix, **fields):
        self.table, self.pos_prefix, self.fields = table, pos_prefix, fields


class Row1:
    """A single object that becomes one row (position 0) of a table that other nodes share, told apart by `kind` (a null makes no row)."""

    def __init__(self, table, kind, pos_prefix=None, **fields):
        self.table, self.kind, self.pos_prefix, self.fields = table, kind, pos_prefix, fields


class RowsKind(Rows):
    """An array of objects whose rows share a table with a Row1 node, told apart by `kind`."""

    def __init__(self, table, kind, pos_prefix, **fields):
        super().__init__(table, pos_prefix, **fields)
        self.kind = kind


class Lst:
    """An array of scalars: a child table of (parent key, position, value)."""

    def __init__(self, table, col, kind="text"):
        self.table, self.col, self.kind = table, col, kind


class Map:
    """An object used as a map: a child table of (parent key, key, value)."""

    def __init__(self, table, keycol, valcol, kind="text"):
        self.table, self.keycol, self.valcol, self.kind = table, keycol, valcol, kind


def _topic():
    return dict(
        id=Scalar("text"),
        display_name=Scalar("text"),
        score=Scalar("float"),
        subfield=Obj(id=Scalar("text"), display_name=Scalar("text")),
        field=Obj(id=Scalar("text"), display_name=Scalar("text")),
        domain=Obj(id=Scalar("text"), display_name=Scalar("text")),
    )


def _location():
    return dict(
        id=Scalar("text"),
        doi=Scalar("text"),
        source=Obj(
            id=Scalar("text"),
            display_name=Scalar("text"),
            issn_l=Scalar("text"),
            issn=Lst("work_location_source_issn", "issn"),
            is_oa=Scalar("bool"),
            is_in_doaj=Scalar("bool"),
            is_core=Scalar("bool"),
            listed_in=Lst("work_location_source_listed_in", "listed_in"),
            host_organization=Scalar("text"),
            host_organization_name=Scalar("text"),
            host_organization_lineage=Lst("work_location_source_host_lineage", "lineage_id"),
            host_organization_lineage_names=Lst("work_location_source_host_lineage_names", "lineage_name"),
            type=Scalar("text"),
        ),
        is_oa=Scalar("bool"),
        is_published=Scalar("bool"),
        landing_page_url=Scalar("text"),
        pdf_url=Scalar("text"),
        raw_source_name=Scalar("text"),
        raw_type=Scalar("text"),
        provenance=Scalar("text"),
        license=Scalar("text"),
        license_id=Scalar("text"),
        version=Scalar("text"),
        is_accepted=Scalar("bool"),
    )


# The published field order of a work in the 2026-10-14 release; the order of the fields here is the column order of the tables.
WORKS = dict(
    id=Scalar("text"),
    doi=Scalar("text"),
    title=Scalar("text"),
    display_name=Scalar("text"),
    ids=Map("work_ids", "id_type", "id_value"),
    indexed_in=Lst("work_indexed_in", "indexed_in"),
    publication_date=Scalar("text"),
    publication_year=Scalar("int"),
    language=Scalar("text"),
    type=Scalar("text"),
    authorships=Rows(
        "work_authorships",
        "authorship",
        author=Obj(
            id=Scalar("text"),
            display_name=Scalar("text"),
            orcid=Scalar("text"),
            observed_orcids=Lst("work_authorship_observed_orcids", "orcid"),
        ),
        author_position=Scalar("text"),
        affiliations=Rows(
            "work_authorship_affiliations",
            "affiliation",
            raw_affiliation_string=Scalar("text"),
            institution_ids=Lst("work_authorship_affiliation_institutions", "institution_id"),
        ),
        countries=Lst("work_authorship_countries", "country_code"),
        raw_author_name=Scalar("text"),
        raw_orcid=Scalar("text"),
        is_corresponding=Scalar("bool"),
        raw_affiliation_strings=Lst("work_authorship_raw_affiliations", "raw_affiliation_string"),
        institutions=Rows(
            "work_authorship_institutions",
            "institution",
            id=Scalar("text", col="institution_id"),
            display_name=Scalar("text"),
            ror=Scalar("text"),
            country_code=Scalar("text"),
            type=Scalar("text"),
            lineage=Lst("work_authorship_institution_lineage", "lineage_id"),
        ),
    ),
    authors_count=Scalar("int"),
    corresponding_author_ids=Lst("work_corresponding_authors", "author_id"),
    corresponding_institution_ids=Lst("work_corresponding_institutions", "institution_id"),
    primary_topic=Obj(**_topic()),
    topics=Rows("work_topics", "topic", **_topic()),
    keywords=Rows("work_keywords", "keyword", id=Scalar("text"), display_name=Scalar("text"), score=Scalar("float")),
    concepts=Rows(
        "work_concepts",
        "concept",
        id=Scalar("text"),
        wikidata=Scalar("text"),
        display_name=Scalar("text"),
        level=Scalar("int"),
        score=Scalar("float"),
    ),
    locations=RowsKind("work_locations", "locations", "location", **_location()),
    locations_count=Scalar("int"),
    primary_location=Row1("work_locations", "primary_location", "location", **_location()),
    best_oa_location=Row1("work_locations", "best_oa_location", "location", **_location()),
    sustainable_development_goals=Rows(
        "work_sdgs", "sdg", id=Scalar("text"), display_name=Scalar("text"), score=Scalar("float")
    ),
    study_designs=Rows("work_study_designs", "study_design", id=Scalar("text"), display_name=Scalar("text")),
    awards=Rows(
        "work_awards",
        "award",
        id=Scalar("text"),
        display_name=Scalar("text"),
        funder_award_id=Scalar("text"),
        funder_id=Scalar("text"),
        funder_display_name=Scalar("text"),
        doi=Scalar("text"),
    ),
    funders=Rows("work_funders", "funder", id=Scalar("text"), display_name=Scalar("text"), ror=Scalar("text")),
    # The shape of the elements of this array is not in the pool (it is empty in every record seen): each element is kept as JSON text.
    institutions=Lst("work_institutions_json", "element_json", "json"),
    countries_distinct_count=Scalar("int"),
    institutions_distinct_count=Scalar("int"),
    open_access=Obj(
        is_oa=Scalar("bool"),
        oa_status=Scalar("text"),
        any_repository_has_fulltext=Scalar("bool"),
        oa_url=Scalar("text"),
    ),
    is_paratext=Scalar("bool"),
    is_retracted=Scalar("bool"),
    is_xpac=Scalar("bool"),
    biblio=Obj(volume=Scalar("text"), issue=Scalar("text"), first_page=Scalar("text"), last_page=Scalar("text")),
    volume=Obj(id=Scalar("text"), display_name=Scalar("text")),
    referenced_works=Lst("work_referenced_works", "referenced_work_id"),
    referenced_works_count=Scalar("int"),
    related_works=Lst("work_related_works", "related_work_id"),
    abstract_inverted_index=Map("work_abstract_terms", "term", "positions", "json"),
    cited_by_count=Scalar("int"),
    counts_by_year=Rows("work_counts_by_year", "year", year=Scalar("int"), cited_by_count=Scalar("int")),
    apc_list=Obj(value=Scalar("float"), currency=Scalar("text"), value_usd=Scalar("float"), provenance=Scalar("text")),
    apc_paid=Obj(value=Scalar("float"), currency=Scalar("text"), value_usd=Scalar("float"), provenance=Scalar("text")),
    fwci=Scalar("float"),
    citation_normalized_percentile=Obj(
        value=Scalar("float"), is_in_top_1_percent=Scalar("bool"), is_in_top_10_percent=Scalar("bool")
    ),
    cited_by_percentile_year=Obj(min=Scalar("int"), max=Scalar("int")),
    mesh=Rows(
        "work_mesh",
        "mesh",
        descriptor_ui=Scalar("text"),
        descriptor_name=Scalar("text"),
        qualifier_ui=Scalar("text"),
        qualifier_name=Scalar("text"),
        is_major_topic=Scalar("bool"),
    ),
    has_content=Obj(pdf=Scalar("bool"), grobid_xml=Scalar("bool")),
    has_fulltext=Scalar("bool"),
    created_date=Scalar("text"),
    updated_date=Scalar("text"),
)

# The derived dimension tables (columns and kinds). Built by `Derived`, not by the walk.
DERIVED = {
    "institutions": [
        ("institution_id", "text"),
        ("display_name", "text"),
        ("ror", "text"),
        ("country_code", "text"),
        ("type", "text"),
    ],
    "topics": [
        ("topic_id", "text"),
        ("display_name", "text"),
        ("subfield_id", "text"),
        ("subfield_display_name", "text"),
        ("field_id", "text"),
        ("field_display_name", "text"),
        ("domain_id", "text"),
        ("domain_display_name", "text"),
    ],
}
DERIVED_KEY = {"institutions": "institution_id", "topics": "topic_id"}

# Indexes every SQL engine builds (the keys come with the primary keys); the query set needs these predicates and joins.
INDEXES = [
    ("works", ("publication_year", "type")),
    ("works", ("primary_topic_id",)),
    ("work_authorships", ("author_id",)),
    ("work_authorship_institutions", ("institution_id",)),
    ("work_topics", ("id",)),
]


# ---------------------------------------------------------------- compile: tables, columns, keys


class Table:
    def __init__(self, name, parent, key, pos_prefix=None, kinded=False):
        self.name, self.parent, self.key = name, parent, key  # key: list of (column, kind), the primary key
        self.pos_prefix, self.kinded = pos_prefix, kinded
        self.cols = []  # (column, kind, path) : the scalar columns, in order
        self.nodes = []  # (path, node, kindlabel): children, in order
        self.fields = None
        self.children = []
        self.abspaths = []  # where the rows come from in the published work (for the mapping document)

    @property
    def columns(self):
        return [(c, k) for c, k in self.key] + [(c, k) for c, k, _ in self.cols] + [(SHAPE, "text")]

    @property
    def keynames(self):
        return [c for c, _ in self.key]


def _child_key(parent, own):
    out = []
    for c, k in parent.key:
        if c == "id" and parent.name == "works":
            c = "work_id"
        elif c == "pos":
            c = f"{parent.pos_prefix}_pos"
        out.append((c, k))
    return out + own


def _abs(table, p, suffix):
    return [(b + "." if b else "") + ".".join(p) + suffix for b in (table.abspaths or [""])]


def _fill(table, fields, path, prefix, tables, prefix_top=True):
    """Collect the scalar columns and the child tables of one row's fields; recurse into inline objects."""
    for key, node in fields.items():
        p = path + (key,)
        if isinstance(node, Scalar):
            col = node.col if (node.col and not prefix) else (prefix + key)
            table.cols.append((col, node.kind, p))
        elif isinstance(node, Obj):
            _fill(table, node.fields, p, prefix + key + "_", tables)
        elif isinstance(node, (Rows, Row1)):
            kind = getattr(node, "kind", None)
            t = tables.get(node.table)
            if t is None:
                own = ([("loc_kind", "text")] if kind else []) + [("pos", "int")]
                t = Table(node.table, table, _child_key(table, own), node.pos_prefix, kinded=bool(kind))
                t.fields = node.fields
                tables[node.table] = t
                table.children.append(t)
                _fill(t, node.fields, (), "", tables)
            else:
                assert t.fields is node.fields or list(t.fields) == list(node.fields), node.table
            t.abspaths += _abs(table, p, "[]" if isinstance(node, Rows) else "")
            table.nodes.append((p, node, kind))
        elif isinstance(node, Lst):
            t = Table(node.table, table, _child_key(table, [("pos", "int")]))
            t.cols.append((node.col, node.kind, ()))
            tables[node.table] = t
            table.children.append(t)
            t.abspaths += _abs(table, p, "[]")
            table.nodes.append((p, node, None))
        elif isinstance(node, Map):
            t = Table(node.table, table, _child_key(table, [(node.keycol, "text")]))
            t.cols.append((node.valcol, node.kind, ()))
            tables[node.table] = t
            table.children.append(t)
            t.abspaths += _abs(table, p, ".<key>")
            table.nodes.append((p, node, None))
        else:
            raise AssertionError(key)


def compile_mapping():
    tables = {}
    works = Table("works", None, [("id", "text")])
    works.fields = WORKS
    tables["works"] = works
    works.cols = []
    # `id` is the key of works: it is not repeated as a column
    _fill(works, {k: v for k, v in WORKS.items() if k != "id"}, (), "", tables)
    return tables


TABLES = compile_mapping()
WORKS_ID_FIELD = "id"


def ordered_tables():
    """Parents before children, the load order."""
    out = []

    def visit(t):
        out.append(t)
        for c in t.children:
            visit(c)

    visit(TABLES["works"])
    return out


def all_columns(name):
    if name in DERIVED:
        return list(DERIVED[name])
    return TABLES[name].columns


def table_names():
    return [t.name for t in ordered_tables()] + list(DERIVED)


# ---------------------------------------------------------------- the type check


def _check(kind, v, path):
    if v is None:
        return None
    ok = (
        (kind == "text" and isinstance(v, str))
        or (kind == "bool" and isinstance(v, bool))
        or (kind == "int" and isinstance(v, int) and not isinstance(v, bool))
        or (kind == "float" and isinstance(v, (int, float)) and not isinstance(v, bool))
        or kind == "json"
    )
    if not ok:
        raise MappingError(f"{'.'.join(path)}: expected {kind}, got {type(v).__name__} {str(v)[:40]!r}")
    if kind == "float":
        return float(v)
    if kind == "json":
        return canon_dumps(v)
    return v


# ---------------------------------------------------------------- canonical JSON


def canon(v):
    """Canonical form: an integral float is the same number as the integer (the design page's equality rule), keys sorted at dump."""
    if isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v) and abs(v) < 2**63:
        return int(v)
    if isinstance(v, dict):
        return {k: canon(x) for k, x in v.items()}
    if isinstance(v, list):
        return [canon(x) for x in v]
    return v


def canon_dumps(v):
    return json.dumps(canon(v), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(rec):
    return int.from_bytes(hashlib.sha256(canon_dumps(rec).encode("utf-8")).digest(), "big")


MOD = 1 << 256


class SetHash:
    """An order-independent hash of a set of items: the sum of their SHA-256 digests modulo 2**256, with the count."""

    def __init__(self):
        self.n, self.acc = 0, 0

    def add(self, b):
        self.n += 1
        self.acc = (self.acc + int.from_bytes(hashlib.sha256(b).digest(), "big")) % MOD

    def hexdigest(self):
        return f"{self.n}:{self.acc:064x}"


# ---------------------------------------------------------------- flatten


def _walk_node(table, key, node, v, p, rowkey, out, shape, ctx):
    """One mapped field of one row: `v` is the published value, `rowkey` the key of the row it belongs to."""
    path = ".".join(p)
    if isinstance(node, Lst):
        if v is None:
            shape["null"].append(path)
            return
        if not isinstance(v, list):
            raise MappingError(f"{ctx}{path}: expected an array, got {type(v).__name__}")
        for i, e in enumerate(v):
            out.append((node.table, tuple(rowkey) + (i, _check(node.kind, e, p), None)))
    elif isinstance(node, Map):
        if v is None:
            shape["null"].append(path)
            return
        if not isinstance(v, dict):
            raise MappingError(f"{ctx}{path}: expected an object, got {type(v).__name__}")
        for k in sorted(v):
            out.append((node.table, tuple(rowkey) + (k, _check(node.kind, v[k], p + (k,)), None)))
    elif isinstance(node, Rows):
        if v is None:
            shape["null"].append(path)
            return
        if not isinstance(v, list):
            raise MappingError(f"{ctx}{path}: expected an array, got {type(v).__name__}")
        t = TABLES[node.table]
        for i, e in enumerate(v):
            if not isinstance(e, dict):
                raise MappingError(f"{ctx}{path}[{i}]: expected an object, got {type(e).__name__}")
            kk = tuple(rowkey) + ((node.kind,) if getattr(node, "kind", None) else ()) + (i,)
            _emit(t, kk, e, out, f"{ctx}{path}[{i}].")
    elif isinstance(node, Row1):
        if v is None:
            return
        if not isinstance(v, dict):
            raise MappingError(f"{ctx}{path}: expected an object, got {type(v).__name__}")
        _emit(TABLES[node.table], tuple(rowkey) + (node.kind, 0), v, out, f"{ctx}{path}.")


def _inline(table, fields, obj, path, vals, shape, out, rowkey, ctx):
    """The scalar columns of one object (and of the inline objects inside it) into `vals`, children into `out`."""
    for k in obj:
        if k not in fields:
            raise MappingError(
                f"{ctx}{'.'.join(path + (k,))}: unmapped field (the mapping must be extended; no field is dropped)"
            )
    for k, node in fields.items():
        p = path + (k,)
        if isinstance(node, Scalar):
            if k not in obj:
                shape["absent"].append(".".join(p))
                continue
            vals[p] = _check(node.kind, obj[k], p)
        elif isinstance(node, Obj):
            if k not in obj:
                shape["absent"].append(".".join(p))
                continue
            if obj[k] is None:
                shape["null"].append(".".join(p))
                continue
            if not isinstance(obj[k], dict):
                raise MappingError(f"{ctx}{'.'.join(p)}: expected an object, got {type(obj[k]).__name__}")
            _inline(table, node.fields, obj[k], p, vals, shape, out, rowkey, ctx)
        else:
            if k not in obj:
                shape["absent"].append(".".join(p))
                continue
            _walk_node(table, k, node, obj[k], p, rowkey, out, shape, ctx)


def _emit(table, key, obj, out, ctx):
    vals, shape = {}, {"absent": [], "null": []}
    children = []
    _inline(table, table.fields, obj, (), vals, shape, children, key, ctx)
    exc = {k: sorted(v) for k, v in shape.items() if v}
    row = (
        tuple(key)
        + tuple(vals.get(p) for _, _, p in table.cols)
        + (json.dumps(exc, sort_keys=True, separators=(",", ":")) if exc else None,)
    )
    out.append((table.name, row))
    out.extend(children)


def flatten_work(rec):
    """One published work to its rows: a list of (table, row tuple) in the order of `all_columns`."""
    if not isinstance(rec, dict) or not isinstance(rec.get("id"), str):
        raise MappingError("a record without a string id")
    for k in rec:
        if k not in WORKS:
            raise MappingError(f"{rec['id']}: {k}: unmapped field (the mapping must be extended; no field is dropped)")
    out = []
    works = TABLES["works"]
    vals, shape, children = {}, {"absent": [], "null": []}, []
    _inline(works, WORKS, rec, (), vals, shape, children, (rec["id"],), rec["id"] + ": ")
    exc = {k: sorted(v) for k, v in shape.items() if v}
    out.append(
        (
            "works",
            (rec["id"],)
            + tuple(vals.get(p) for _, _, p in works.cols)
            + (json.dumps(exc, sort_keys=True, separators=(",", ":")) if exc else None,),
        )
    )
    out.extend(children)
    return out


class Derived:
    """The dimension tables: the first published copy of each institution and topic, in the order of (work id, position)."""

    def __init__(self):
        self.best = {"institutions": {}, "topics": {}}
        self.conflicts = {"institutions": 0, "topics": 0}
        self.seen = {"institutions": 0, "topics": 0}

    def offer(self, table, rows):
        for name, row in rows:
            if name == "work_authorship_institutions":
                wid, apos, ipos = row[0], row[1], row[2]
                tab = TABLES[name]
                names = [c for c, _ in tab.columns]
                d = dict(zip(names, row))
                self._take(
                    "institutions",
                    d["institution_id"],
                    (wid, 0, apos, ipos),
                    (d["institution_id"], d["display_name"], d["ror"], d["country_code"], d["type"]),
                )
            elif name == "work_topics":
                names = [c for c, _ in TABLES[name].columns]
                d = dict(zip(names, row))
                self._take("topics", d["id"], (row[0], 1, row[1], 0), self._topic_row(d, "id", ""))
            elif name == "works":
                names = [c for c, _ in TABLES[name].columns]
                d = dict(zip(names, row))
                if d.get("primary_topic_id") is not None:
                    self._take(
                        "topics",
                        d["primary_topic_id"],
                        (row[0], 0, 0, 0),
                        self._topic_row(d, "primary_topic_id", "primary_topic_"),
                    )

    @staticmethod
    def _topic_row(d, idcol, p):
        def g(c):
            return d[(p + c) if p else c]

        return (
            d[idcol],
            g("display_name"),
            g("subfield_id"),
            g("subfield_display_name"),
            g("field_id"),
            g("field_display_name"),
            g("domain_id"),
            g("domain_display_name"),
        )

    def _take(self, table, ident, order, row):
        if ident is None:
            return
        self.seen[table] += 1
        cur = self.best[table].get(ident)
        if cur is None:
            self.best[table][ident] = (order, row)
        else:
            if cur[1] != row:
                self.conflicts[table] += 1
            if order < cur[0]:
                self.best[table][ident] = (order, row)

    def rows(self, table):
        return [v[1] for _, v in sorted(self.best[table].items())]


# ---------------------------------------------------------------- reading the published subset


def read_works(paths):
    """The works of gzipped JSON Lines files, in file-name order and line order (the order of the published subset)."""
    for p in sorted(paths):
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt", encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if ln:
                    yield json.loads(ln)


def subset_files(root):
    out = []
    for dp, _, fs in os.walk(root):
        out += [os.path.join(dp, f) for f in fs if f.endswith((".jsonl.gz", ".jsonl"))]
    return sorted(out)


def flatten_all(works):
    """Every row of every table of a stream of works, as (table, row); the derived tables are returned by the second value."""
    der = Derived()

    def gen():
        for rec in works:
            rows = flatten_work(rec)
            der.offer(None, rows)
            yield from rows

    return gen(), der


def write_tables(works, outdir):
    """The flattened subset as one deterministic `<table>.jsonl.gz` per table (a JSON array per row), with the SHA-256 of each file."""
    os.makedirs(outdir, exist_ok=True)
    names = [t.name for t in ordered_tables()]
    counts = dict.fromkeys(names + list(DERIVED), 0)
    fhs = {}
    for n in names + list(DERIVED):
        raw = open(os.path.join(outdir, n + ".jsonl.gz"), "wb")
        fhs[n] = (raw, gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0, filename=""))

    def put(n, row):
        fhs[n][1].write(
            (json.dumps(list(row), ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        )
        counts[n] += 1

    gen, der = flatten_all(works)
    for name, row in gen:
        put(name, row)
    for n in DERIVED:
        for r in der.rows(n):
            put(n, r)
    files = {}
    for n in names + list(DERIVED):
        fhs[n][1].close()
        fhs[n][0].close()
        h = hashlib.sha256()
        with open(os.path.join(outdir, n + ".jsonl.gz"), "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        files[n] = {"file": n + ".jsonl.gz", "rows": counts[n], "sha256": h.hexdigest()}
    return {"mapping_sha256": mapping_hash(), "tables": files, "derived_conflicts": dict(der.conflicts)}


def read_tables(outdir):
    """Rows of every table of a directory written by `write_tables`: {table: iterator of row lists}."""

    def it(n):
        with gzip.open(os.path.join(outdir, n + ".jsonl.gz"), "rt", encoding="utf-8") as fh:
            for ln in fh:
                yield json.loads(ln)

    return {n: it(n) for n in table_names()}


def mapping_hash():
    """SHA-256 of the mapping as the documents and the schemas read it: every table, column and kind in order."""
    spec = {n: all_columns(n) for n in table_names()}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------- rebuild


def _unkind(kind, v):
    if v is None:
        return None
    if kind == "json":
        return json.loads(v)
    if kind == "bool":
        return bool(v)
    if kind == "float":
        return float(v)
    return v


def _build(table, row, index):
    """The published object of one row: scalar columns, inline objects, child rows (`index`: (table, row key) -> {child table: rows})."""
    d = dict(zip([c for c, _ in table.columns], row))
    exc = json.loads(d[SHAPE]) if d.get(SHAPE) else {}
    absent, null = set(exc.get("absent", [])), set(exc.get("null", []))
    kids = index.get((table.name, tuple(row[: len(table.key)])), {})
    nk = len(table.key)
    colof = {p: c for c, _, p in table.cols}

    def fill(fields, path, o):
        for k, node in fields.items():
            p = path + (k,)
            dotted = ".".join(p)
            if dotted in absent:
                continue
            if isinstance(node, Scalar):
                o[k] = _unkind(node.kind, d[colof[p]])
            elif isinstance(node, Obj):
                if dotted in null:
                    o[k] = None
                else:
                    o[k] = {}
                    fill(node.fields, p, o[k])
            elif dotted in null:
                o[k] = None
            elif isinstance(node, Lst):
                o[k] = [_unkind(node.kind, r[nk + 1]) for r in sorted(kids.get(node.table, ()), key=lambda r: r[nk])]
            elif isinstance(node, Map):
                o[k] = {r[nk]: _unkind(node.kind, r[nk + 1]) for r in kids.get(node.table, ())}
            elif isinstance(node, Rows):
                kind = getattr(node, "kind", None)
                rows = [r for r in kids.get(node.table, ()) if kind is None or r[nk] == kind]
                o[k] = [
                    _build(TABLES[node.table], r, index) for r in sorted(rows, key=lambda r: r[nk + (1 if kind else 0)])
                ]
            elif isinstance(node, Row1):
                rows = [r for r in kids.get(node.table, ()) if r[nk] == node.kind]
                o[k] = _build(TABLES[node.table], rows[0], index) if rows else None

    fill(table.fields if table.name != "works" else {k: v for k, v in WORKS.items() if k != "id"}, (), o := {})
    return o


def rebuild_work(rows_by_table):
    """The published work from its rows: {table: [row, ...]} of ONE work, children included."""
    index = {}
    for t in ordered_tables():
        if t.parent is not None:
            for r in rows_by_table.get(t.name, ()):
                index.setdefault((t.parent.name, tuple(r[: len(t.parent.key)])), {}).setdefault(t.name, []).append(r)
    row = rows_by_table["works"][0]
    obj = _build(TABLES["works"], row, index)
    obj["id"] = row[0]
    return obj


def _group_by_work(table_iters):
    """Merge the table streams (each ordered by work id in binary order) into the rows of one work at a time, in work id order."""
    its = {n: iter(it) for n, it in table_iters.items()}
    heads = {n: next(it, None) for n, it in its.items()}
    while heads["works"] is not None:
        wid = heads["works"][0]
        got = {}
        for n, it in its.items():
            lst = []
            while heads[n] is not None and heads[n][0] == wid:
                lst.append(heads[n])
                heads[n] = next(it, None)
            got[n] = lst
        yield got
    for n, h in heads.items():
        if h is not None:
            raise MappingError(f"{n}: rows of work {h[0]!r} without a works row, or out of order")


def rebuild_stream(table_iters):
    """The published works, rebuilt from the rows of the tables (no derived table needed). Every iterator is ordered by work id."""
    for got in _group_by_work({t.name: table_iters[t.name] for t in ordered_tables()}):
        yield rebuild_work(got)


# ---------------------------------------------------------------- the equivalence check


class Fingerprint:
    """What one side of the check holds: the order-independent hash of the canonical works, the element counts, the sum of cited_by_count,
    and the hash of (work id, authorship position, author id)."""

    def __init__(self):
        self.works = SetHash()
        self.counts = dict.fromkeys([t.name for t in ordered_tables()], 0)
        self.cited = 0
        self.auth = SetHash()

    def add_work(self, rec):
        """From a published work: the counts are the number of array elements of the document."""
        self.works.add(canon_dumps(rec).encode("utf-8"))
        self.counts["works"] += 1
        self._count(WORKS_NO_ID, rec)
        self.cited += rec.get("cited_by_count") or 0
        for i, a in enumerate(rec.get("authorships") or []):
            self.auth.add(json.dumps([rec["id"], i, (a.get("author") or {}).get("id")]).encode())

    def _count(self, fields, obj):
        for k, node in fields.items():
            v = obj.get(k)
            if v is None:
                continue
            if isinstance(node, Obj):
                self._count(node.fields, v)
            elif isinstance(node, (Lst, Map)):
                self.counts[node.table] += len(v)
            elif isinstance(node, Rows):
                self.counts[node.table] += len(v)
                for e in v:
                    self._count(node.fields, e)
            elif isinstance(node, Row1):
                self.counts[node.table] += 1
                self._count(node.fields, v)

    def summary(self):
        return {
            "works": self.works.n,
            "canonical_hash": self.works.hexdigest(),
            "rows": dict(self.counts),
            "sum_cited_by_count": self.cited,
            "authorship_hash": self.auth.hexdigest(),
        }


WORKS_NO_ID = {k: v for k, v in WORKS.items() if k != "id"}


def source_fingerprint(works):
    fp = Fingerprint()
    for rec in works:
        fp.add_work(rec)
    return fp


class EquivalenceError(Exception):
    pass


def compare(src, tab, label="tables"):
    """Raise EquivalenceError naming every difference between the JSON side and the table side; else return the JSON side's summary."""
    problems = []
    if src.works.hexdigest() != tab.works.hexdigest():
        problems.append(
            f"canonical hash of the works: json {src.works.hexdigest()[:20]} != {label} {tab.works.hexdigest()[:20]}"
        )
    for t, c in src.counts.items():
        if tab.counts.get(t) != c:
            problems.append(f"row count of {t}: {c} array elements in the json != {tab.counts.get(t)} rows in {label}")
    if src.cited != tab.cited:
        problems.append(f"sum of cited_by_count: json {src.cited} != {label} {tab.cited}")
    if src.auth.hexdigest() != tab.auth.hexdigest():
        problems.append(
            f"hash of (work id, authorship position, author id): json {src.auth.hexdigest()[:20]} != {label} {tab.auth.hexdigest()[:20]}"
        )
    if problems:
        raise EquivalenceError("; ".join(problems))
    return src.summary()


def table_fingerprint(table_iters, counts, cited, author_rows):
    """The table side: the rebuilt works; `counts` {table: rows}, `cited` the sum, `author_rows` an iterator of (work_id, pos, author_id)."""
    fp = Fingerprint()
    for rec in rebuild_stream(table_iters):
        fp.works.add(canon_dumps(rec).encode("utf-8"))
    fp.counts, fp.cited = dict(counts), cited
    for w, p, a in author_rows:
        fp.auth.add(json.dumps([w, p, a]).encode())
    return fp


def verify_derived(source_rows, derived_rows):
    """The derived tables equal their rule applied to the rows of the tables they come from: returns the names that differ."""
    d = Derived()
    for name in ("works", "work_authorship_institutions", "work_topics"):
        d.offer(None, ((name, tuple(r)) for r in source_rows[name]))
    return [n for n in DERIVED if sorted(tuple(r) for r in derived_rows[n]) != sorted(d.rows(n))]


def diagnose(source_works, table_iters):
    """The first work whose rebuilt canonical form differs from the published one, and the top-level keys that differ."""
    src = {w["id"]: canon_dumps(w) for w in source_works}
    for rec in rebuild_stream(table_iters):
        if src.get(rec["id"]) != canon_dumps(rec):
            a, b = json.loads(src.get(rec["id"], "null")) or {}, json.loads(canon_dumps(rec))
            return rec["id"], sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return None
