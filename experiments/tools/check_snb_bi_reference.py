#!/usr/bin/env python3
"""Check the SNB BI reference of the graph lane (`graph_lanes/graph_snb_bi.py`) against the official SQL of `ldbc_snb_bi` itself.

The official Umbra schema, views, precomputations, and query texts run on DuckDB, loaded from the raw data files (not from the lane's data root), on every binding of the
data root; each answer must equal the one of the lane's SQLite reference. The only changes to the official texts are what DuckDB does not parse (`storage = paged`,
`FORCEORDER`) and `::float`, which is 4 bytes in DuckDB and 8 in Umbra. Not an LDBC Benchmark, and nothing here is timed.

uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 python -I experiments/tools/check_snb_bi_reference.py \\
    --repo <ldbc_snb_bi> --snapshot <initial_snapshot> --data-root <SNB BI data root> --work <empty folder>
"""

import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in ("graph_lanes", "table_lanes", ""):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), p_))

import graph_cli  # noqa: E402

snb_bi = graph_cli.snb_bi


def statements(path):
    with open(path, encoding="utf-8") as fh:
        text = re.sub(r"--[^\n]*", "", fh.read())
    text = re.sub(r"\)\s*WITH \(storage = paged\)", ")", text, flags=re.I)
    text = re.sub(r"\bwith \(storage = paged\)", "", text, flags=re.I)
    text = re.sub(r"FORCEORDER\(([^()]*)\)", r"\1", text)
    return [s for s in text.split(";") if s.strip()]


def load(cx, repo, snapshot):
    """What `umbra/load.py` does, in DuckDB."""
    cx.execute("SET TimeZone = 'UTC'")
    for s in statements(os.path.join(repo, "umbra/ddl/schema-composite-merged-fk.sql")):
        cx.execute(s)

    def files(folder, name):
        return sorted(glob.glob(os.path.join(snapshot, folder, name, "part-*.csv*")))

    def copy(table, paths, select="*"):
        for path in paths:
            cx.execute(
                f"INSERT INTO {table} SELECT {select} FROM read_csv(?, delim='|', header=true, quote='', escape='', nullstr='', all_varchar=true)",
                [path],
            )

    for name in ("Organisation", "Place", "Tag", "TagClass"):
        copy(name, files("static", name))
    for name in (
        "Comment",
        "Forum",
        "Forum_hasMember_Person",
        "Forum_hasTag_Tag",
        "Person",
        "Person_hasInterest_Tag",
        "Person_knows_Person",
        "Person_studyAt_University",
        "Person_workAt_Company",
    ):
        copy(name, files("dynamic", name))
    copy("Person_knows_Person", files("dynamic", "Person_knows_Person"), "creationDate, Person2Id, Person1Id")
    for name in ("Comment_hasTag_Tag", "Post_hasTag_Tag"):
        copy("Message_hasTag_Tag", files("dynamic", name))
    for name in ("Person_likes_Comment", "Person_likes_Post"):
        copy("Person_likes_Message", files("dynamic", name))
    copy(
        "Message",
        files("dynamic", "Post"),
        "creationDate, id, id, language, content, imageFile, locationIP, browserUsed, length, CreatorPersonId, ContainerForumId, LocationCountryId, NULL",
    )
    for s in statements(os.path.join(repo, "umbra/dml/create-static-materialized-views.sql")):
        cx.execute(s)
    for s in statements(os.path.join(repo, "umbra/dml/maintain-views.sql")):
        cx.execute(s)
    for path in sorted(glob.glob(os.path.join(repo, "umbra/dml/precomp/bi-*.sql"))):
        for s in statements(path):
            if "PRIMARY KEY" not in s or "CREATE" in s:
                cx.execute(s)


def literal(name, value):
    """A parameter as `umbra/queries.py` writes it into the text."""
    if name in snb_bi.TEMPORAL_PARAMS:
        text = snb_bi.instant(value).strftime("%Y-%m-%d %H:%M:%S.%f")
        return f"'{text}'::timestamp"
    if isinstance(value, list):
        return "(" + ", ".join("'" + v.replace("'", "''") + "'" for v in value) + ")"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return f"{value}::bigint" if name.endswith("Id") else str(value)


def query(cx, repo, q, params):
    with open(os.path.join(repo, "umbra/queries", f"bi-{q[2:]}.sql"), encoding="utf-8") as fh:
        text = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
    text = re.sub(r"--[^\n]*", "", text)
    for name in sorted(params, key=len, reverse=True):
        text = re.sub(rf"(?<!:):{name}\b", lambda _: literal(name, params[name]), text)
    text = text.replace("::float", "::double")  # `float` is 8 bytes in PostgreSQL and Umbra, 4 in DuckDB
    return cx.execute(text).fetchall()


def main():
    ap = argparse.ArgumentParser()
    for flag in ("repo", "snapshot", "data-root", "work"):
        ap.add_argument(f"--{flag}", required=True)
    ap.add_argument("--only", default=",".join(snb_bi.IDS))
    a = ap.parse_args()

    import duckdb

    os.makedirs(a.work, exist_ok=True)
    cx = duckdb.connect(os.path.join(a.work, "official.duckdb"))
    if not cx.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'PathQ20'").fetchone()[0]:
        load(cx, a.repo, a.snapshot)
    cx.execute("SET TimeZone = 'UTC'")
    eng = snb_bi.ENGINES["sqlite"](cpus="0-1", mem_gb=4)
    eng.load(a.data_root, a.work)
    eng.open(a.work, os.path.join(a.work, "run"), False)
    bad = 0
    bindings = snb_bi.bindings(a.data_root)
    for q in a.only.split(","):
        rows_n, wrong = [], []
        for p in bindings[q]:
            want = eng.sql(q, p)
            try:
                got = snb_bi.canonical(q, query(cx, a.repo, q, p))
            except Exception as e:  # noqa: BLE001
                wrong.append(f"{type(e).__name__}: {str(e)[:300]}")
                break
            rows_n.append(len(want))
            if got != want:
                i = next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
                wrong.append(
                    f"{json.dumps(p)}: official {len(got)} rows {got[i : i + 2]}, reference {len(want)} rows {want[i : i + 2]}"
                )
        bad += bool(wrong)
        print(
            q,
            "DIFFERS" if wrong else "equal",
            f"on {len(rows_n)} bindings, rows {rows_n}",
            *wrong[:2],
            sep="  ",
            flush=True,
        )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
