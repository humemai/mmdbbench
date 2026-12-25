"""TPC-H as the table lanes use it: the schema, the .tbl reader, the query texts and their named rewrites, the update sets and the seeded key draws.

This module is the extension point for a second dataset: a module with the same names (`TABLES`, `read_table`, `load_queries`, `answers`,
`workset`) can stand in for it (the OpenAlex tables, when they are ready).
"""

import datetime
import decimal
import glob
import os
import random
import re

from table_core import OPS, SEED, WARM_SHARE, parse_answer_file

# kind: int, dec, text, date
TABLES = {
    "region": [("r_regionkey", "int"), ("r_name", "text"), ("r_comment", "text")],
    "nation": [("n_nationkey", "int"), ("n_name", "text"), ("n_regionkey", "int"), ("n_comment", "text")],
    "supplier": [
        ("s_suppkey", "int"),
        ("s_name", "text"),
        ("s_address", "text"),
        ("s_nationkey", "int"),
        ("s_phone", "text"),
        ("s_acctbal", "dec"),
        ("s_comment", "text"),
    ],
    "customer": [
        ("c_custkey", "int"),
        ("c_name", "text"),
        ("c_address", "text"),
        ("c_nationkey", "int"),
        ("c_phone", "text"),
        ("c_acctbal", "dec"),
        ("c_mktsegment", "text"),
        ("c_comment", "text"),
    ],
    "part": [
        ("p_partkey", "int"),
        ("p_name", "text"),
        ("p_mfgr", "text"),
        ("p_brand", "text"),
        ("p_type", "text"),
        ("p_size", "int"),
        ("p_container", "text"),
        ("p_retailprice", "dec"),
        ("p_comment", "text"),
    ],
    "partsupp": [
        ("ps_partkey", "int"),
        ("ps_suppkey", "int"),
        ("ps_availqty", "int"),
        ("ps_supplycost", "dec"),
        ("ps_comment", "text"),
    ],
    "orders": [
        ("o_orderkey", "int"),
        ("o_custkey", "int"),
        ("o_orderstatus", "text"),
        ("o_totalprice", "dec"),
        ("o_orderdate", "date"),
        ("o_orderpriority", "text"),
        ("o_clerk", "text"),
        ("o_shippriority", "int"),
        ("o_comment", "text"),
    ],
    "lineitem": [
        ("l_orderkey", "int"),
        ("l_partkey", "int"),
        ("l_suppkey", "int"),
        ("l_linenumber", "int"),
        ("l_quantity", "dec"),
        ("l_extendedprice", "dec"),
        ("l_discount", "dec"),
        ("l_tax", "dec"),
        ("l_returnflag", "text"),
        ("l_linestatus", "text"),
        ("l_shipdate", "date"),
        ("l_commitdate", "date"),
        ("l_receiptdate", "date"),
        ("l_shipinstruct", "text"),
        ("l_shipmode", "text"),
        ("l_comment", "text"),
    ],
}
LOAD_ORDER = ["region", "nation", "supplier", "customer", "part", "partsupp", "orders", "lineitem"]

# One index list for every engine, after the load: primary keys, foreign keys and date columns (the rule of the TPC-H specification as the
# draft states it; to verify against the specification before freeze). (table, columns, unique)
INDEXES = [
    ("region", ("r_regionkey",), True),
    ("nation", ("n_nationkey",), True),
    ("supplier", ("s_suppkey",), True),
    ("customer", ("c_custkey",), True),
    ("part", ("p_partkey",), True),
    ("partsupp", ("ps_partkey", "ps_suppkey"), True),
    ("orders", ("o_orderkey",), True),
    ("lineitem", ("l_orderkey", "l_linenumber"), True),
    ("nation", ("n_regionkey",), False),
    ("supplier", ("s_nationkey",), False),
    ("customer", ("c_nationkey",), False),
    ("partsupp", ("ps_suppkey",), False),
    ("orders", ("o_custkey",), False),
    ("lineitem", ("l_partkey",), False),
    ("lineitem", ("l_suppkey",), False),
    ("lineitem", ("l_partkey", "l_suppkey"), False),
    ("orders", ("o_orderdate",), False),
    ("lineitem", ("l_shipdate",), False),
    ("lineitem", ("l_commitdate",), False),
    ("lineitem", ("l_receiptdate",), False),
]


def index_name(table, cols, unique):
    return ("ux_" if unique else "ix_") + table + "_" + "_".join(c.split("_", 1)[1] for c in cols)


def utc(text):
    """An ISO date as the `datetime` of its midnight in UTC, for a database whose driver takes dates that way."""
    return datetime.datetime.fromisoformat(text).replace(tzinfo=datetime.timezone.utc)


# text field -> value: for a database with exact decimals and its own date type, and for one without (humemai/mmdbbench#1001)
EXACT = {"int": int, "dec": decimal.Decimal, "text": str, "date": utc}
PLAIN = {"int": int, "dec": float, "text": str, "date": str}


def read_table(path, table, as_decimal=True):
    """Yield one tuple per line of a dbgen file. dbgen ends every line with `|`; it is dropped. With `as_decimal`, money is an exact decimal and a
    date a `datetime` (`EXACT`); without it a float and ISO text (`PLAIN`)."""
    conv = [(EXACT if as_decimal else PLAIN)[k] for _, k in TABLES[table]]
    with open(path, encoding="utf-8", errors="strict") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("|")
            if parts and parts[-1] == "":
                parts.pop()
            if len(parts) != len(conv):
                raise ValueError(f"{path}: {len(parts)} fields, expected {len(conv)}")
            yield tuple(f(p) for f, p in zip(conv, parts))


def read_text_rows(path, table):
    """Same as read_table but every value stays text (for COPY-style loaders that cast in the engine)."""
    n = len(TABLES[table])
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("|")
            if parts and parts[-1] == "":
                parts.pop()
            if len(parts) != n:
                raise ValueError(f"{path}: {len(parts)} fields, expected {n}")
            yield tuple(parts)


# ---------------------------------------------------------------- query texts and rewrites


def load_queries(qdir):
    """{n: {"stmts": [sql, ...], "limit": N or None}} from `qgen` files. Dialect step `limit`: the Oracle `where rownum <= N;` line becomes LIMIT N."""
    out = {}
    for n in range(1, 23):
        text = open(os.path.join(qdir, f"q{n}.sql"), encoding="utf-8").read()
        text = "\n".join(x for x in text.splitlines() if not x.strip().startswith("--"))
        limit = None
        m = re.search(r"^\s*where\s+rownum\s*<=\s*(-?\d+)\s*;\s*$", text, re.M | re.I)
        if m:
            limit = int(m.group(1))
            text = text[: m.start()] + text[m.end() :]
        stmts = [s.strip() for s in text.split(";") if s.strip()]
        if limit and limit > 0:
            stmts[-1] = stmts[-1] + f"\nlimit {limit}"
        out[n] = {"stmts": stmts, "limit": limit if limit and limit > 0 else None}
    return out


def _add_interval(d, n, unit, sign):
    n = n * sign
    if unit == "day":
        return d + datetime.timedelta(days=n)
    months = n * (12 if unit == "year" else 1)
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    return datetime.date(y, m + 1, d.day)


_DATE_ARITH = re.compile(
    r"date\s+'(\d{4}-\d{2}-\d{2})'\s*([+-])\s*interval\s+'(\d+)'\s+(day|month|year)(?:\s*\(\d+\))?", re.I
)
_DATE_LIT = re.compile(r"date\s+'(\d{4}-\d{2}-\d{2})'", re.I)
_PRECISION = re.compile(r"(interval\s+'\d+'\s+(?:day|month|year))\s*\(\d+\)", re.I)
_EXTRACT = re.compile(r"extract\s*\(\s*year\s+from\s+([\w.]+)\s*\)", re.I)
_SUBSTR = re.compile(r"substring\s*\(\s*([\w.]+)\s+from\s+(\d+)\s+for\s+(\d+)\s*\)", re.I)
_LITARITH = re.compile(r"(?<![\w.])(\d*\.\d+)\s*([+-])\s*(\d*\.\d+)(?![\w.])")


def _r_interval_precision(s):
    return _PRECISION.sub(r"\1", s)


def _r_fold_date_arith(s):
    def arith(m):
        d = datetime.date.fromisoformat(m.group(1))
        return (
            "'"
            + _add_interval(d, int(m.group(3)), m.group(4).lower(), 1 if m.group(2) == "+" else -1).isoformat()
            + "'"
        )

    s = _DATE_ARITH.sub(arith, s)
    return _DATE_LIT.sub(lambda m: "'" + m.group(1) + "'", s)


def _r_extract_substring(s):
    s = _EXTRACT.sub(r"cast(strftime('%Y', \1) as integer)", s)
    return _SUBSTR.sub(r"substr(\1, \2, \3)", s)


def _r_fold_literal_arith(s):
    def fold(m):
        a, b = decimal.Decimal(m.group(1)), decimal.Decimal(m.group(3))
        v = a + b if m.group(2) == "+" else a - b
        return format(v.normalize(), "f")

    return _LITARITH.sub(fold, s)


_DERIVED_COLS = re.compile(r"\)\s*as\s+(\w+)\s*\(\s*(\w+(?:\s*,\s*\w+)*)\s*\)", re.I)


def _split_top(text):
    """Split `text` at commas outside parentheses and quotes."""
    parts, depth, cur, quote = [], 0, [], False
    for ch in text:
        if ch == "'":
            quote = not quote
        elif not quote and ch == "(":
            depth += 1
        elif not quote and ch == ")":
            depth -= 1
        if ch == "," and depth == 0 and not quote:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def _r_derived_column_names(s):
    """`(select a, count(b) from ...) as t (x, y)` becomes `(select a as x, count(b) as y from ...) as t`: the names move inside the derived table
    as column aliases, for engines with no column list after a derived table's alias (SQLite). A select item that already has an `as` alias is kept as is
    and the new name replaces it. Only a column list directly after `) as <alias>` is touched."""
    while True:
        m = _DERIVED_COLS.search(s)
        if m is None:
            return s
        depth, i = 0, m.start()
        while i >= 0:  # walk back to the parenthesis that opens the derived table
            if s[i] == ")":
                depth += 1
            elif s[i] == "(":
                depth -= 1
                if depth == 0:
                    break
            i -= 1
        if i < 0:
            return s
        inner = s[i + 1 : m.start()]
        sel = re.match(r"(\s*select\s+(?:distinct\s+)?)", inner, re.I)
        # the select list ends at the first `from` outside parentheses
        d, cut = 0, None
        for k in range(len(inner)):
            c = inner[k]
            if c == "(":
                d += 1
            elif c == ")":
                d -= 1
            elif (
                d == 0
                and re.match(r"\bfrom\b", inner[k:], re.I)
                and (k == 0 or not inner[k - 1].isalnum() and inner[k - 1] != "_")
            ):
                cut = k
                break
        names = [n.strip() for n in m.group(2).split(",")]
        if sel is None or cut is None:
            return s
        items = _split_top(inner[sel.end() : cut])
        if len(items) != len(names):
            return s
        items = [re.sub(r"\s+as\s+\w+\s*$", "", it.rstrip(), flags=re.I) + f" as {n}" for it, n in zip(items, names)]
        new_inner = sel.group(1) + ", ".join(x.strip() for x in items) + " " + inner[cut:]
        s = s[: i + 1] + new_inner + ") as " + m.group(1) + s[m.end() :]


RULES = {
    "interval-precision": _r_interval_precision,
    "fold-date-arith": _r_fold_date_arith,
    "extract-substring": _r_extract_substring,
    "fold-literal-arith": _r_fold_literal_arith,
    "derived-column-names": _r_derived_column_names,
}


LINK_MARK = "-- form: sql-links"  # the first line that `apply_form` gives for the form `sql-links` of the ArcadeDB classes (table_arcadedb_links.py)


def apply_form(stmts, form):
    """`form` is "suite" or rule names joined by `+`, applied in the registered order of RULES. The form `sql-links` is the marker line `LINK_MARK` and the lane's statements unchanged."""
    if form == "suite":
        return list(stmts)
    if form == "sql-links":
        return [LINK_MARK] + list(stmts)
    names = form.split("+")
    out = []
    for s in stmts:
        for r in RULES:
            if r in names:
                s = RULES[r](s)
        out.append(s)
    return out


def chain(rules):
    """Cumulative forms: ["suite", "a", "a+b", ...] for the engine's ordered rule list."""
    forms = ["suite"]
    for i in range(len(rules)):
        forms.append("+".join(rules[: i + 1]))
    return forms


# ---------------------------------------------------------------- answers and worksets

# The kit's `answers/q17.out` prints 348406.02. The TPC-H specification 3.0.1 (clause 2.4.17.5, validation values BRAND = Brand#23 and
# CONTAINER = MED BOX, the values of the kit's own `qgen` text) prints 348406.05, and the exact result on the generated SF1 data is
# 2438842.38 / 7 = 348406.0542857..., which rounds to .05 (#281). SQLite, DuckDB and PostgreSQL all return that value. So the kit file is the
# one that is off in the last digit, and the specification's value replaces it. The override applies only while the kit file still holds
# the known wrong value, so a corrected kit is never silently replaced and an unknown change stops the run.
# The primary key of each table. A native class that addresses a row by its own key (SurrealDB's record id, ArangoDB's `_key`) does it where the key is one column and that column is
# the one the statement filters on (`whole_key`); a part of a composite key (`l_orderkey` of lineitem) stays a filter on the indexed column (humemai/mmdbbench#880).
PRIMARY_KEYS = {
    "region": ("r_regionkey",),
    "nation": ("n_nationkey",),
    "supplier": ("s_suppkey",),
    "customer": ("c_custkey",),
    "part": ("p_partkey",),
    "partsupp": ("ps_partkey", "ps_suppkey"),
    "orders": ("o_orderkey",),
    "lineitem": ("l_orderkey", "l_linenumber"),
}


def whole_key(table, keycol):
    """True when `keycol` is the whole primary key of `table`."""
    return PRIMARY_KEYS[table] == (keycol,)


# Positions (in the result row) of the ORDER BY columns of each query, and of its ratio and average columns, read from the query texts of `queries-validation/` (`order by` of the
# outermost select; Q6, Q14, Q17 and Q19 return one row). `table_core.rows_equal` accepts a different order only as a tie of these columns, and compares the ratio columns within a
# relative bound against the full-precision reference (humemai/mmdbbench#880).
ORDER_COLUMNS = {
    1: (0, 1),
    2: (0, 2, 1, 3),
    3: (1, 2),
    4: (0,),
    5: (1,),
    7: (0, 1, 2),
    8: (0,),
    9: (0, 1),
    10: (2,),
    11: (1,),
    12: (0,),
    13: (1, 0),
    15: (0,),
    16: (3, 0, 1, 2),
    18: (4, 3),
    20: (0,),
    21: (1, 0),
    22: (0,),
}
RATIO_COLUMNS = {
    1: (6, 7, 8),
    8: (1,),
    14: (0,),
    17: (0,),
}  # avg_qty, avg_price, avg_disc; mkt_share; promo_revenue; avg_yearly
SPEC_ANSWERS = {17: {"kit": [["348406.02"]], "spec": [["348406.05"]]}}


def answer(adir, n):
    """The reference of query `n` from the kit's `adir/qN.out`, with the specification's value where the kit file is known to be off."""
    got = parse_answer_file(open(os.path.join(adir, f"q{n}.out"), encoding="utf-8").read())
    v = SPEC_ANSWERS.get(n)
    if v is None:
        return got
    if got == v["kit"]:
        return v["spec"]
    if got != v["spec"]:
        raise ValueError(
            f"q{n}: the kit answer file holds {got}, neither the known kit value {v['kit']} nor the specification's {v['spec']}"
        )
    return got


def answers(adir):
    return {n: answer(adir, n) for n in range(1, 23)}


def _first_col(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            yield int(line.split("|", 1)[0])


def workset(data_dir, update_dir, seed=SEED):
    """The seeded draws every engine uses. Deterministic in (files, seed). Keys that exist come from the loaded tables' own files."""
    rng = random.Random(seed)
    okeys = list(_first_col(os.path.join(data_dir, "orders.tbl")))
    ckeys = list(_first_col(os.path.join(data_dir, "customer.tbl")))

    def sets(prefix):
        return sorted(glob.glob(os.path.join(update_dir, prefix)), key=lambda p: int(p.rsplit(".", 1)[1].lstrip("u")))

    def split(items, want):
        """(warm-up items, timed items): 10 percent of the ops run untimed on disjoint keys; short lists keep the same proportion."""
        total = min(len(items), want + max(1, int(round(want * WARM_SHARE))))
        warm = max(1, int(round(total * WARM_SHARE / (1 + WARM_SHARE)))) if total >= 2 else 0
        return items[:warm], items[warm:total]

    def take(seq, cell):
        return split(rng.sample(seq, min(len(seq), OPS[cell] + int(round(OPS[cell] * WARM_SHARE)))), OPS[cell])

    ws = {"seed": seed, "n_orders": len(okeys), "n_customers": len(ckeys)}
    ws["point_read"] = take(okeys, "point_read")
    # the row of `orders.tbl` of every key drawn for the point read (text values), so the cell compares the row it read with the file and not only the number of rows
    want = {str(k) for part in ws["point_read"] for k in part}
    ws["point_read_rows"] = {}
    with open(os.path.join(data_dir, "orders.tbl"), encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("|")
            if parts[0] in want:
                ws["point_read_rows"][parts[0]] = parts[:-1] if parts[-1] == "" else parts
    ws["update"] = take(ckeys, "update")
    ws["read_modify_write"] = take(okeys, "read_modify_write")
    ord_sets = sets("orders.tbl.u*")
    del_sets = sorted(glob.glob(os.path.join(update_dir, "delete.*")), key=lambda p: int(p.rsplit(".", 1)[1]))
    if ord_sets:
        rows = [tuple(x.rstrip("\n").split("|")[:-1]) for x in open(ord_sets[0], encoding="utf-8")]
        ws["insert"] = split(rows, OPS["insert"])
    if del_sets:
        keys = [int(x.split("|")[0]) for x in open(del_sets[0], encoding="utf-8") if x.strip()]
        ws["delete"] = split(keys, OPS["delete"])
    if len(ord_sets) > 1 and len(sets("lineitem.tbl.u*")) > 1:
        orders = [tuple(x.rstrip("\n").split("|")[:-1]) for x in open(ord_sets[1], encoding="utf-8")]
        lines = {}
        for x in open(sets("lineitem.tbl.u*")[1], encoding="utf-8"):
            t = tuple(x.rstrip("\n").split("|")[:-1])
            lines.setdefault(int(t[0]), []).append(t)
        ws["tpch_rf1"] = [(o, lines.get(int(o[0]), [])) for o in orders]
    if len(del_sets) > 1:
        ws["tpch_rf2"] = [int(x.split("|")[0]) for x in open(del_sets[1], encoding="utf-8") if x.strip()]
    return ws
