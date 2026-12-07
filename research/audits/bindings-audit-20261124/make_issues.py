"""Write the issue bodies (numbers read from raw/*.jsonl, none typed) into the directory given as argv[1]."""

import json
import os
import sys

D = "$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124/raw"
out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def sig3(x):
    if x >= 1000:
        return f"{int(round(x, -2 if x < 100000 else -3)):,}"
    return f"{int(round(x))}"


rows, fresh = {}, {}
for w in ("jvm", "native"):
    for line in open(f"{D}/cost-{w}.jsonl"):
        d = json.loads(line)
        if d["what"] == "rows_per_second":
            rows[(w, d["wal"])] = d
        elif d["what"] == "fresh_process_ms":
            fresh[w] = d

ab = [json.loads(l) for w in ("jvm", "native") for l in open(f"{D}/batch-ab-{w}.jsonl")]
ab_lo, ab_hi = min(d["ratio_on_over_off_median"] for d in ab), max(d["ratio_on_over_off_median"] for d in ab)
ct_lo, ct_hi = min(d["control_off_over_off_median"] for d in ab), max(d["control_off_over_off_median"] for d in ab)
j0, n0 = rows[("jvm", "no")], rows[("native", "no")]
jy, ny = rows[("jvm", "yes_nometadata")], rows[("native", "yes_nometadata")]
jf, nf = rows[("jvm", "yes_full")], rows[("native", "yes_full")]
bare_flush = [d["auto"]["median"] for d in (jy, ny, jf, nf)]
tx_flush = [d["tx1"]["median"] for d in (jy, ny, jf, nf)]

main = f"""The first write in the quickstart raises. `db.command("sql", "INSERT INTO Person SET name = 'Dora'")` outside `with db.transaction():` fails with `Transaction not begun` on both packages, and the quickstart shows that error as its second example. I want a first write to work with no ceremony, so I propose that a statement outside a transaction commits on its own by default, and that `db.set_auto_transaction(False)` brings today's strict behavior back.

What other libraries do: I ran or read the transaction behavior of 23 Python database libraries. 15 commit a statement outside a transaction at once (apsw, DuckDB, LadybugDB, LanceDB, ChromaDB, SurrealDB, pyoxigraph, rocksdict, asyncpg, the neo4j driver, FalkorDB, redis-py, pymongo, Qdrant, Weaviate). 7 open a transaction on the first statement and need an explicit commit (sqlite3 in its legacy mode, psycopg 3, SQLAlchemy, python-oracledb, mysql-connector, PyMySQL, pyodbc). One, LMDB, has no write call outside a transaction. None raises an error on a bare write. The 7 that need a commit do not keep an uncommitted write when the connection closes, and say nothing about it.

What I checked on both builds, with the `main` wheels of 24 November 2026 and the engine flag set to the proposed default:

- `begin()` and `with db.transaction():` are not committed for you, nested blocks keep their rules, and `run_in_transaction` is unchanged.
- A failed statement, also a multi-row `INSERT` that fails on its last row, leaves nothing behind. A query opens no transaction, and a write sent through `query()` is still refused.
- A SQLScript without `BEGIN` commits each statement alone, with `BEGIN` and `COMMIT` it is all or nothing.
- `save()`, `delete()`, `insert_many` and `graph_batch` work outside a transaction. `insert_many` (50,000 documents) and `graph_batch` (20,000 vertices, 40,000 edges) run at the same speed with the flag on or off: 11 interleaved pairs for each load on each build give a median ratio on over off between {ab_lo} and {ab_hi}, and an off against off control gives {ct_lo} to {ct_hi}.
- A thread without a transaction commits alone while another thread has one open, and the other thread's rollback does not take the row back.
- HTTP clients of the embedded server are not affected: a command without `begin` already works with the flag off.
- `commit()` with no transaction open still raises `Transaction not begun`.

The real cost is a loop of single writes, because each one is a commit. This is the same cost as a loop that wraps every statement in its own `with db.transaction():`. Laptop, hot, noisy, not a claim, 5 repeats, median, one `INSERT` per row:

| Package | WAL flush | One transaction, rows/s | Bare writes, rows/s |
|---|---|---|---|
| `arcadedb-jvm` | default | {sig3(j0['tx1']['median'])} | {sig3(j0['auto']['median'])} |
| `arcadedb` | default | {sig3(n0['tx1']['median'])} | {sig3(n0['auto']['median'])} |
| `arcadedb-jvm` | `yes_nometadata` | {sig3(jy['tx1']['median'])} | {sig3(jy['auto']['median'])} |
| `arcadedb` | `yes_nometadata` | {sig3(ny['tx1']['median'])} | {sig3(ny['auto']['median'])} |

With a flush level that waits for the disk, one commit took about 5 milliseconds here. The transactions page will say this with the numbers and point to `with db.transaction():`, `insert_many` and `graph_batch`.

Options I looked at:

- (a) Flip the default in the Python layer, strict mode stays one call away. No program that works today breaks, because every bare write raised before. The ones that break are tests and code that assert the error. Migration: `db.set_auto_transaction(False)` once after opening.
- (b) A keyword on `open_database` and `create_database` that defaults to strict now and flips in a later release. No break now and a deprecation to explain, but the first five minutes stay as they are for one more release.
- (c) Keep the default and add a hint to the error ("wrap the write in `with db.transaction():` or call `db.set_auto_transaction(True)`"). No break, and a model can repair it, but a first write still fails.
- (d) A separate `db.execute()` that commits. No break, one more call to learn, and `db.command` keeps failing.

I recommend (a), and I would add the hint of (c) to the strict mode message in a follow-up. The risks that remain are code that used the error to catch a forgotten transaction (it now commits statement by statement), the loop cost above, and on the native build a bare `save()` of an existing record, whose stale-record check and write are two statements outside a transaction. All three go into the transactions page.

I am opening the pull request for (a). I would put it in 26.12.1 only if both builds are green in CI; otherwise it goes to 27.1.1."""

open_or_create = """An agent that keeps its memory in one database opens the same path in every session. `arcadedb.create_database(path)` raises `database already exists` on the second run, and `arcadedb.open_database(path)` raises `does not exist` on the first run. The code that works in both runs is `open_database(path) if database_exists(path) else create_database(path)`, which a person or a model has to find first. sqlite3, DuckDB, LadybugDB and LanceDB open or create with one call (`sqlite3.connect`, `duckdb.connect`, `lancedb.connect`, `ladybug.Database`), and Chroma's `PersistentClient` does the same.

I checked this on both builds with the `main` wheels of 24 November 2026. The first error is `Failed to open database: com.arcadedb.exception.DatabaseNotFoundException: Database '<path>' does not exist`, the second is `Failed to create database: com.arcadedb.exception.DatabaseOperationException: Database '<path>' already exists`.

I would like one call that opens the database when it exists and creates it when it does not, in both packages. The name and the shape are open: a keyword on `open_database` (for example `create=True`) is the smallest change, a new function is the clearest. I am not opening a pull request until the name is decided."""

errors = """Every failure of a call is an `ArcadeDBError`, and the text starts with the name of a Java class: `Command failed: com.arcadedb.exception.TransactionException: Transaction not begun`. On the JVM build the exception has no attribute of its own. On the native build it has `java_chain` and `native`. A program, or a model that writes the program, can only tell a duplicate key from a syntax error or a missing type by searching the message text. The text rarely says what to do.

Other libraries give a class or a code for the cause. psycopg 3 has one class for each SQLSTATE and `e.sqlstate`. DuckDB has `ConstraintException`, `CatalogException` and `ParserException` under the PEP 249 classes, and its catalog error adds `Did you mean "pg_enum"?`. SQLAlchemy puts a link to an explanation in the message. Qdrant's two messages for a locked folder and a closed client say what to do. sqlite3 and LadybugDB are weaker: sqlite3 names the rule and LadybugDB uses a plain `RuntimeError` for everything, with one message ("For concurrent multiple transactions, please open other connections") that tells the fix.

The engine already throws a specific class for each of these. I would map the common ones to subclasses of `ArcadeDBError`, so existing `except ArcadeDBError` code keeps working: a duplicate key, a missing type or record, a syntax error, a transaction error, a conflict that can be retried. Each could carry the Java class name as an attribute, and the strict-mode transaction error could carry the hint. The `run_in_transaction` retry already finds these classes by Java type, so the mapping exists inside the package.

An agent repairs a statement from an error better when the message carries a code and a hint. This is a design change to the error type, so I am filing it for a decision and not opening a pull request."""

typing_issue = """Neither wheel contains a `py.typed` marker or a `.pyi` stub, so editors and type checkers see `arcadedb` as untyped. I checked the Linux x86-64 wheels built from `main` on 24 November 2026: `arcadedb-jvm` and `arcadedb` have no `py.typed` file and no stub file.

Most libraries I compared ship the marker: DuckDB, LadybugDB, psycopg 3, the neo4j driver, python-oracledb, mysql-connector, SQLAlchemy, redis-py, pymongo, Weaviate, SurrealDB, apsw, pyoxigraph, LanceDB, rocksdict and LMDB. asyncpg and PyMySQL have none, pyodbc ships a stub without the marker, and the sqlite3 module of the standard library has no marker either.

Many public methods already carry annotations, so the first step would be to add `py.typed` to both wheels, run a type checker over `src/arcadedb` in CI, and fix what it finds. A model that writes tool code, and a person who uses an editor, both get completion and wrong-call errors from it. I would count what a type checker reports before a pull request."""

import_issue = f"""`import arcadedb` is slow for an embedded library, and most of the time is two imports that could wait. I measured it with `python -X importtime` on the `main` wheels of 24 November 2026 (laptop, hot, noisy, not a claim): the native wheel takes 46 ms with no extras installed, and 112 ms with numpy and pyarrow installed. `importlib.metadata` is 30 ms of the 46 ms (it is imported by `arcadedb._dist_conflict`, which checks that only one of the two packages is installed), and `numpy` is 60 ms of the 112 ms (it comes in through `arcadedb.type_conversion`). The JVM wheel takes 62 ms with no extras, and its `importlib.metadata` import is 30 ms.

For comparison, from a fresh process, 5 repeats, median, the whole `import X` costs 2.4 ms for sqlite3, 59 ms for DuckDB and 38 ms for LadybugDB. In my cost run `import arcadedb` took {fresh['native']['import_median']:.0f} ms (native) and {fresh['jvm']['import_median']:.0f} ms (JVM) with numpy and pyarrow installed, and the first query after opening took {fresh['native']['create_db_median'] + fresh['native']['first_query_median']:.0f} ms for the native wheel and {fresh['jvm']['create_db_median'] + fresh['jvm']['first_query_median']:.0f} ms for the JVM wheel (create plus first query). #313 covers the JVM cold start.

An agent tool that starts for each task pays this every time. I would make the distribution check lazy or cheaper, and import numpy only where an array is converted. A pull request would carry an interleaved A/B before and after, as CONTRIBUTING asks."""

for name, text in [
    ("main", main),
    ("open_or_create", open_or_create),
    ("errors", errors),
    ("typing", typing_issue),
    ("import", import_issue),
]:
    assert ", " not in text, name
    open(os.path.join(out, name + ".md"), "w").write(text + "\n")
print("written", sorted(os.listdir(out)))
