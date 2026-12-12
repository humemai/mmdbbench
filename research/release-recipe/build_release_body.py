#!/usr/bin/env python3
"""Assemble release-body.md and release-body-changes.md.

Staged text: HANDOFF.md section "Staged for the 26.10.1 BINDINGS release notes" (lines 16 to 74), edited only where
a claim became untrue or points at something readers cannot open; every edit is recorded in release-body-changes.md.
"""

R = "$BUILD_SCRATCH/release-rehearsal-26101"
staged = open(f"{R}/artifacts/staged-notes.raw.md", encoding="utf-8").read().strip("\n")
changes = []


def edit(old, new, why):
    global staged
    if staged.count(old) != 1:
        raise SystemExit(f"staged text: {old[:60]!r} found {staged.count(old)} times")
    staged = staged.replace(old, new)
    changes.append((old, new, why))


PRIV = "private filing number (BUGS.md is in the private notes, readers cannot open it)"
edit(
    " A result set read to its end still reads as empty (BUGS F157).",
    " A result set read to its end still reads as empty.",
    PRIV,
)
edit(
    " (Lands with the first sync that carries the engine fix; the bindings test and the graphs/graph_batch docs change with it.)",
    "",
    "became untrue: the sync that carries the engine fix has landed; the bindings test and docs changed with it (tests/test_graph_batch.py::test_graph_batch_refuses_one_way_edges_in_a_two_way_type passes on the official wheel)",
)
edit(
    "**(Only if PR #59 merges before the cut.) `Decimal`, `date`, and `datetime` SQL parameters.**",
    "**`Decimal`, `date`, and `datetime` SQL parameters.**",
    "condition met: PR #59 merged 2026-10-02 (596d5a66b9); tests/test_parameter_binding.py passes on the official wheel",
)
edit(
    "**(Only if upstream PR #8894 is in the release.) Rebuild every `BY ITEM` index on a typed list after upgrading.**",
    "**Rebuild every `BY ITEM` index on a typed list after upgrading.**",
    "condition met: upstream PR #8894 (merge 5db916d822) is an ancestor of the release commit f8cd5c03647c; see probe by_item_contains_8890",
)
edit(
    "(ArcadeData/arcadedb#8890; measured with `repros/list-index-matrix/run-upgrade.sh`: 10 of 44 lookups wrong before the rebuild, 0 after)",
    "(ArcadeData/arcadedb#8890; measured: 10 of 44 lookups wrong before the rebuild, 0 after)",
    "private path (repros/ lives in the private notes); the measurement itself is kept",
)
edit(" (BUGS F137, 2026-09-27).", ".", PRIV)
edit(" (BUGS F140).", ".", PRIV)
edit(" (BUGS F139).", ".", PRIV)
edit(" (BUGS F153).", ".", PRIV)
edit("(BUGS F154, ArcadeData/arcadedb#8594)", "(ArcadeData/arcadedb#8594)", PRIV + "; the upstream issue is kept")
edit(" asks you to match (BUGS F156).", " asks you to match.", PRIV)
edit(
    ' where it used to fall through to a generic "Database export failed" (BUGS F156).',
    ' where it used to fall through to a generic "Database export failed".',
    PRIV,
)
edit(" no longer cached (BUGS F157).", " no longer cached.", PRIV)

# ---------------------------------------------------------------------------------------------------------------
# Additions proposed by the rehearsal: user-visible bindings changes merged after the notes were staged (2026-09-23
# staged; later items are from git log). Each is marked in release-body-changes.md and can be struck.
ADDED_CHANGED = """- **`GraphBatch` refuses to run inside a transaction you opened** (engine 26.10.1, ArcadeData/arcadedb#9242). `create_vertices()`, `flush()`, `close()`, and a `new_edge()` that fills the buffer raise `ArcadeDBError` and leave your transaction open with your writes in it; on 26.9.1 they committed it. A refused `close()` leaves the batch open with its edges pending: end your transaction and call `close()` again.

- **A result or record raises once its database is closed.** `ResultSet`, `Result`, and the record wrappers now keep the `Database` that produced them, which keeps it open while any of them is alive, and a read after `Database.close()` raises `ArcadeDBError("Database is closed")`. Before, a record came back as `{}` and a property as `None`.

- **Ctrl-C raises `KeyboardInterrupt` once the JVM is started.** `start_jvm()` now passes JPype `interrupt=False` unless you pass `interrupt=True`, so `finally` blocks, `atexit` hooks, and the rollback of a `with db.transaction():` block run, where JPype's default ended the process with status 130. A Java call in progress, such as a slow query, is not interrupted; the exception arrives when it returns.
"""
ADDED_FIXES = """- **Columnar readers keep every column.** `to_columns()`, `to_dataframe()`, and `to_arrow()` took their columns from the first row, so a property the first row lacked was dropped. They now take the union over all rows (a batch that lacks a column gets nulls), an Arrow column's type no longer follows the batch size, and a `DECIMAL` column keeps every digit as `Decimal` objects or a decimal Arrow column. `to_columns()` and `to_arrow()` take an optional `columns=` to read exactly those columns, which skips the extra pass over the names.

- **`insert_many()` stores a list property as a plain list**, and `to_json_list()` writes a `DATE` as midnight UTC, as `Result.to_json()` does; it wrote midnight in the JVM's zone, so a `DATE` decoded as the previous day east of UTC.

- **A value the JSON text would change stays off the bulk path.** `insert_many()`, `GraphBatch.create_vertices()`, and `GraphBatch.new_edges()` send their rows as one JSON string; an integer beyond 64 bits kept its low 64 bits, and NaN, the infinities, non-string dict keys, and lone surrogates were changed. Rows holding such a value now take the per-row path.

- **A failed `GraphBatch.create_vertices()` rolls back its transaction.** A duplicate key (or a `KeyboardInterrupt`) left it active, so a later write outside any transaction was accepted and lost at close. A transaction you already had open is left alone.

- **A lone positional `None` binds as null.** `db.command("sql", q, None)` raised "Ambiguous overloads"; so did `[None]` and `(None, 1)`. Java errors while reading a result set (`iteration`, `to_list()`, `to_json_list()`, `to_columns()`, `to_arrow()`) now raise `ArcadeDBError` with the Java exception as the cause.

- **Smaller conversions.** A NumPy `bool` is stored as a `bool` (it was the Double 1.0 or 0.0); `to_java_int_array()` raises `OverflowError` for an array element beyond 32 bits, as the same list does; `lookup_by_key()` converts a `datetime` or `date` key like every other parameter; `append_samples(primitive=True)` raises `ValueError` for a column whose length differs from the timestamps; `Instant`, `ZonedDateTime`, and `OffsetDateTime` convert with integer arithmetic (a float of epoch seconds lost the microseconds after 2262).

- **A failed `ArcadeDBServer.start()` stops the Java server**, so the process can exit instead of hanging on the live Java threads.
"""
ADDED_DOCS = """- Engine practices from the maintainers' answers in the last week of the cycle: an id that is only read, updated, and deleted by equality gets a `UNIQUE_HASH` index (ArcadeData/arcadedb#9169; examples 04, 21, and 26 use it), and `COMPACTION_INTERVAL` on a time-series type whose queries all use one bucket size (#9166; example 17); the memory-planning page states the page-cache share and the new default index page size (#9168, #9175).
"""


# Where the additions go: Changed, Fixes, Documentation (staged order kept; additions appended to each group)
def append_to_group(text, group_header, next_header, block):
    i = text.index(group_header)
    j = text.index(next_header, i) if next_header else len(text)
    head = text[:j].rstrip("\n")
    return (
        head + "\n\n" + block.rstrip("\n") + "\n\n" + text[j:].lstrip("\n")
        if next_header
        else head + "\n\n" + block.rstrip("\n") + "\n"
    )


staged = append_to_group(staged, "**Changed**", "**Fixes**", ADDED_CHANGED)
staged = append_to_group(staged, "**Fixes**", "**New**", ADDED_FIXES)
staged = append_to_group(staged, "**Documentation**", None, ADDED_DOCS)
changes.append(
    (
        "(end of Changed)",
        ADDED_CHANGED,
        "ADDED by the rehearsal: user-visible bindings change merged after the notes were staged; strike if unwanted",
    )
)
changes.append(
    (
        "(end of Fixes)",
        ADDED_FIXES,
        "ADDED by the rehearsal: fixes merged after the notes were staged (#110 to #127, #173, #98, #102 of this repository); strike if unwanted",
    )
)
changes.append(
    (
        "(end of Documentation)",
        ADDED_DOCS,
        "ADDED by the rehearsal: documentation merged after the notes were staged; strike if unwanted",
    )
)

parts = dict(
    SQL=open(f"{R}/body-sql.md").read().strip("\n"),
    CYPHER=open(f"{R}/body-cypher.md").read().strip("\n"),
    BINDINGS_ENGINE=open(f"{R}/body-bindings-engine.md").read().strip("\n"),
    SECURITY=open(f"{R}/body-security.md").read().strip("\n"),
    ENGINE=open(f"{R}/body-engine.md").read().strip("\n"),
    KNOWN=open(f"{R}/body-known.md").read().strip("\n"),
    STAGED=staged,
)
tpl = open(f"{R}/release-body.draft.md").read()
for k, v in parts.items():
    tpl = tpl.replace(f"@@{k}@@", v)
assert "@@" not in tpl, "unfilled placeholder"
open(f"{R}/release-body.md", "w", encoding="utf-8").write(tpl)

with open(f"{R}/release-body-changes.md", "w", encoding="utf-8") as f:
    f.write("# Changes made to the staged release notes (HANDOFF.md lines 16 to 74)\n\n")
    f.write(
        'Source: `.notes/bench/HANDOFF.md`, section "Staged for the 26.10.1 BINDINGS release notes (decided 2026-09-23)", sha256 starting 5dc58bdac934 when read.\n\n'
    )
    f.write("## Edits to your wording (each one, in order)\n\n")
    n = 0
    for old, new, why in changes:
        if old.startswith("(end of"):
            continue
        n += 1
        f.write(
            f"{n}. Removed or replaced `{old[:110]}`" + (f" with `{new[:110]}`" if new else "") + f". Reason: {why}.\n"
        )
    f.write(
        "\nLeft as you wrote it: the two double hyphens in the `java/` folder bullet (they are not em or en dashes, but they read as one; replace them with commas if you prefer), and every performance number.\n"
    )
    f.write("\n## Additions proposed by the rehearsal (not your wording; strike what you do not want)\n\n")
    for old, new, why in changes:
        if old.startswith("(end of"):
            f.write(f"### {old}\n\n{why}.\n\n{new}\n")
print("wrote release-body.md and release-body-changes.md")
